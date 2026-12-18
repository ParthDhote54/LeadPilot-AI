import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
import hmac
import json
import logging
from pathlib import Path
from time import monotonic

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware
from pydantic import Field
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.application.runtime import Runtime
from backend.app.application.workflow import IngressLimit, receipt_view
from backend.app.core.config import Settings
from backend.app.core.faults import Faults
from backend.app.core.telemetry import estimate_usd
from backend.app.domain.events import InstagramPayload, LeadEvent, Qualification, StrictModel, WebsitePayload, redact
from backend.app.domain.policy import score, transition
from backend.app.infrastructure.db import Action, Audit, Conversation, DeliveryRecord, Identity, Lead, Receipt, Review, uid
from backend.app.repositories.sql import SqlAudit, cancel_actions, lock_workflow

logger = logging.getLogger("leadpilot")
ROOT = Path(__file__).resolve().parents[3]


def error(code, message, status, headers=None):
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status, headers=headers)


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") not in {"POST", "PATCH"}:
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > 32768:
                return await error("payload_too_large", "Payload exceeds 32 KiB", 413)(scope, receive, send)
            if not message.get("more_body"):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        return await self.app(scope, replay, send)


class PublicRequestLimit:
    """Bound aggregate demo traffic on the single hosted API process."""

    def __init__(self, app):
        self.app = app
        self.started = monotonic()
        self.count = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] != "/api/health":
            now = monotonic()
            if now - self.started >= 60:
                self.started, self.count = now, 0
            if self.count >= 900:
                response = error("rate_limited", "The public demo is busy. Try again shortly.", 429,
                                 {"Retry-After": str(max(1, int(60 - (now - self.started))))})
                return await response(scope, receive, send)
            self.count += 1
        return await self.app(scope, receive, send)


class FaultRequest(StrictModel):
    name: str
    count: int = Field(1, ge=1, le=10)


class ClockRequest(StrictModel):
    hours: int = Field(1, ge=1, le=240)


class ReviewEdit(StrictModel):
    owner: str | None = Field(None, max_length=80, pattern=r"^[\w .-]+$")
    accepted: bool = False
    note: str | None = Field(None, max_length=1000)
    classification: str | None = Field(None, pattern=r"^(Hot|Warm|Cold)$")
    correction: Qualification | None = None


def objects(row, *fields):
    return {key: getattr(row, key) for key in fields}


def lead_view(lead):
    return objects(lead, "id", "status", "owner", "contacts", "qualification", "scoring", "certainty",
                   "route", "opted_out", "created_at", "updated_at")


def create_app(config=None, runtime=None):
    config = config or Settings()
    runtime = runtime or Runtime(config)
    stop = asyncio.Event()

    async def work():
        while not stop.is_set():
            try:
                worked = await asyncio.to_thread(runtime.tick)
            except Exception as exc:
                logger.warning("worker_retry error_type=%s", type(exc).__name__)
                worked = False
            if not worked:
                try:
                    await asyncio.wait_for(stop.wait(), timeout=config.worker_idle_seconds)
                except TimeoutError:
                    pass

    @asynccontextmanager
    async def lifespan(app):
        stop.clear()
        worker = asyncio.create_task(work()) if config.worker_enabled else None
        try:
            yield
        finally:
            stop.set()
            if worker:
                await worker
            runtime.engine.dispose()

    app = FastAPI(title="LeadPilot AI", version="1.0.0", lifespan=lifespan,
                  docs_url=None if config.environment == "production" else "/api/docs",
                  openapi_url=None if config.environment == "production" else "/api/openapi.json",
                  redoc_url=None)
    app.add_middleware(BodyLimit)
    if config.public_demo:
        app.add_middleware(PublicRequestLimit)
    if config.allowed_origin:
        app.add_middleware(CORSMiddleware, allow_origins=[config.allowed_origin],
                           allow_methods=["GET", "POST", "PATCH"],
                           allow_headers=["Content-Type", "X-Operator-Key"])
    app.state.runtime = runtime

    def check(supplied, expected):
        secret = expected.get_secret_value()
        if secret and (not supplied or not hmac.compare_digest(supplied.encode(), secret.encode())):
            raise HTTPException(401, "Valid authentication is required")

    def operator(x_operator_key: str | None = Header(default=None)):
        check(x_operator_key, config.operator_key)

    def viewer(x_operator_key: str | None = Header(default=None)):
        if not config.public_demo:
            check(x_operator_key, config.operator_key)

    @app.get("/api/operator/session", dependencies=[Depends(operator)])
    def operator_session():
        return {"authorized": True}

    def ingress_auth(x_webhook_key: str | None = Header(default=None)):
        check(x_webhook_key, config.ingress_key)

    @app.exception_handler(RequestValidationError)
    async def validation(_: Request, exc: RequestValidationError):
        return error("invalid_request", "Payload or query failed validation", 422)

    @app.exception_handler(SQLAlchemyError)
    async def database(_: Request, exc: SQLAlchemyError):
        logger.warning("database_unavailable error_type=%s", type(exc).__name__)
        return error("storage_unavailable", "Retry the same event ID after storage recovers", 503, {"Retry-After": "10"})

    @app.exception_handler(HTTPException)
    async def http(_: Request, exc: HTTPException):
        return error({401: "unauthorized", 404: "not_found", 409: "conflict"}.get(exc.status_code, "request_error"),
                     str(exc.detail), exc.status_code, exc.headers)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, exc: Exception):
        logger.warning("request_failed error_type=%s", type(exc).__name__)
        return error("internal_error", "Request failed", 500)

    def capture(event):
        try:
            result, replay = runtime.workflow.ingress(event)
        except IngressLimit:
            return error("rate_limited", "Too many events for this sender", 429, {"Retry-After": "60"})
        return JSONResponse({**result, "replay": replay}, status_code=200 if replay else 202,
                            headers={"Location": "/api/receipts/" + result["id"], "X-Correlation-ID": result["id"]})

    @app.get("/api/health")
    def health():
        with runtime.sessions() as session:
            session.execute(text("SELECT version FROM workflow_mutex WHERE id=1")).scalar_one()
        return {"status": "ready", "simulation": True, "model": runtime.model_name}

    @app.post("/api/webhooks/instagram", dependencies=[Depends(ingress_auth)])
    def instagram(payload: InstagramPayload):
        return capture(LeadEvent.instagram(payload))

    @app.post("/api/webhooks/website", dependencies=[Depends(ingress_auth)])
    def website(payload: WebsitePayload):
        return capture(LeadEvent.website(payload))

    @app.post("/api/simulator/instagram", dependencies=[Depends(operator)])
    def simulate_instagram(payload: InstagramPayload):
        if config.environment == "production":
            raise HTTPException(404, "Simulator disabled")
        return capture(LeadEvent.instagram(payload))

    @app.post("/api/simulator/website", dependencies=[Depends(operator)])
    def simulate_website(payload: WebsitePayload):
        if config.environment == "production":
            raise HTTPException(404, "Simulator disabled")
        return capture(LeadEvent.website(payload))

    @app.get("/api/receipts/{receipt_id}", dependencies=[Depends(operator)])
    def receipt(receipt_id: str):
        with runtime.sessions() as session:
            row = session.get(Receipt, receipt_id)
            if not row:
                raise HTTPException(404, "Receipt not found")
            return receipt_view(row)

    @app.get("/api/metrics", dependencies=[Depends(viewer)])
    def metrics():
        now = runtime.clock.now()
        with runtime.sessions() as session:
            leads = session.scalars(select(Lead)).all()
            actions = session.scalars(select(Action)).all()
            reviews = session.scalars(select(Review)).all()
            receipts = session.scalars(select(Receipt)).all()
            counts = {band: sum(lead.scoring.get("classification") == band for lead in leads) for band in ("Hot", "Warm", "Cold")}
            first_delivery = {}
            for action in actions:
                if action.delivered_at:
                    current = first_delivery.get(action.lead_id)
                    first_delivery[action.lead_id] = min(current, action.delivered_at) if current else action.delivered_at
            speeds = [(first_delivery[lead.id] - lead.created_at).total_seconds() for lead in leads if lead.id in first_delivery]
            booked = session.scalar(select(func.count()).select_from(Conversation).where(Conversation.state["booking"]["simulated"].as_boolean() == True))
            replays = session.scalar(select(func.count()).select_from(Audit).where(Audit.node == "webhook_replay"))
            extraction = session.scalars(select(Audit).where(Audit.node == "structured_extraction"))
            costs = [value for node in extraction for attempt in node.detail.get("attempts", [])
                     if (value := estimate_usd(attempt.get("model"), attempt.get("usage"))) is not None]
            return {"leads": len(leads), "bands": counts, "booked": booked,
                    "open_reviews": sum(item.state == "open" for item in reviews),
                    "accepted_reviews": sum(item.state == "accepted" for item in reviews),
                    "reviews": len(reviews), "events": len(receipts),
                    "processed": sum(item.status == "processed" for item in receipts),
                    "sent": sum(item.status == "sent" for item in actions),
                    "outbox_attention": sum(item.status in {"retry", "dead", "uncertain"} for item in actions),
                    "replays_prevented": replays,
                    "estimated_model_cost_usd": round(sum(costs), 8) if costs else None,
                    "hot_lead_share": round(counts["Hot"] / len(leads), 4) if leads else None,
                    "deduplicated_events": sum(item.lead_id is not None for item in receipts) - len({item.lead_id for item in receipts if item.lead_id}),
                    "average_speed_to_lead_seconds": round(sum(speeds) / len(speeds), 1) if speeds else None,
                    "sla_violation_24h": sum((first_delivery.get(lead.id, now) - lead.created_at) > timedelta(hours=24)
                                            for lead in leads if lead.route in {"clarify", "follow_up", "offer_booking"}),
                    "model": runtime.model_name, "data_mode": "simulation",
                    "faults_enabled": runtime.faults.enabled, "simulator_enabled": config.environment != "production",
                    "public_demo": config.public_demo,
                    "clock": now}

    @app.get("/api/leads", dependencies=[Depends(viewer)])
    def list_leads(q: str = Query(default="", max_length=120), limit: int = Query(default=100, ge=1, le=250)):
        with runtime.sessions() as session:
            rows = session.scalars(select(Lead).order_by(Lead.updated_at.desc()))
            query = q.casefold()
            result = []
            for row in rows:
                if not query or query in " ".join(str(part or "") for part in (
                    row.id, row.status, row.route, row.contacts.get("email"), row.qualification.get("company"),
                    row.qualification.get("need"), row.scoring.get("classification"),
                )).casefold():
                    result.append(lead_view(row))
                    if len(result) >= limit:
                        break
            return result

    @app.get("/api/leads/{lead_id}", dependencies=[Depends(viewer)])
    def detail(lead_id: str):
        with runtime.sessions() as session:
            lead = session.get(Lead, lead_id)
            if lead is None:
                raise HTTPException(404, "Lead not found")
            sources = session.scalars(select(Identity).where(Identity.lead_id == lead_id, Identity.source != "verified"))
            threads = session.scalars(select(Conversation).where(Conversation.lead_id == lead_id))
            timeline = session.scalars(select(Audit).where(Audit.lead_id == lead_id).order_by(Audit.id.desc()).limit(300))
            actions = session.scalars(select(Action).where(Action.lead_id == lead_id).order_by(Action.created_at.desc()))
            return {**lead_view(lead),
                    "sources": [objects(row, "key", "source", "created_at") for row in sources],
                    "threads": [objects(row, "key", "source", "consent", "state", "deadline") for row in threads],
                    "timeline": [objects(row, "id", "node", "detail", "correlation_id", "created_at") for row in timeline],
                    "actions": [{**objects(row, "id", "status", "attempts", "template", "error"),
                                 "body": delivered.body if (delivered := session.get(DeliveryRecord, row.idempotency_key)) else None}
                                for row in actions]}

    @app.post("/api/what-if", dependencies=[Depends(viewer)])
    def what_if(qualification: Qualification):
        return score(qualification)

    @app.post("/api/leads/{lead_id}/close", dependencies=[Depends(operator)])
    def close_lead(lead_id: str):
        now = runtime.clock.now()
        with runtime.sessions.begin() as session:
            lock_workflow(session)
            lead = session.get(Lead, lead_id)
            if lead is None:
                raise HTTPException(404, "Lead not found")
            if lead.status != "Closed":
                try:
                    transition(lead, "Closed")
                except ValueError as exc:
                    raise HTTPException(409, "The current lifecycle stage cannot be closed") from exc
                cancel_actions(session, lead.id)
                lead.route = "closed"
                lead.updated_at = now
                SqlAudit(session, now).record(uid(), "operator_close", {"status": lead.status}, lead.id)
            return {"status": lead.status}

    @app.get("/api/reviews", dependencies=[Depends(viewer)])
    def list_reviews():
        with runtime.sessions() as session:
            return [objects(row, "id", "lead_id", "reason", "state", "owner", "created_at", "accepted_at")
                    for row in session.scalars(select(Review).order_by(Review.created_at.desc()).limit(200))]

    @app.patch("/api/reviews/{review_id}", dependencies=[Depends(operator)])
    def update_review(review_id: str, change: ReviewEdit):
        now = runtime.clock.now()
        with runtime.sessions.begin() as session:
            lock_workflow(session)
            item = session.get(Review, review_id)
            if item is None:
                raise HTTPException(404, "Review not found")
            lead = session.get(Lead, item.lead_id)
            if change.owner:
                item.owner = lead.owner = change.owner
            if change.accepted:
                if not item.owner:
                    raise HTTPException(409, "Assign an owner before accepting")
                item.state = "accepted"
                item.accepted_at = item.accepted_at or now
            if (change.correction or change.classification) and item.state != "accepted":
                raise HTTPException(409, "Accept the review before recording a correction")
            item_detail = {"review_id": item.id, "state": item.state, "owner": item.owner,
                           "note": redact(change.note) if change.note else None,
                           "original_classification": lead.scoring.get("classification"),
                           "reviewed_classification": change.classification,
                           "correction": score(change.correction)["classification"] if change.correction else None}
            if change.correction:
                from backend.app.integrations.qualification import public_qualification
                item_detail["corrected_fields"] = public_qualification(change.correction)
            SqlAudit(session, now).record(uid(), "review_feedback", item_detail, lead.id)
            lead.updated_at = now
            return {"id": item.id, "state": item.state, "owner": item.owner}

    @app.get("/api/review-feedback", dependencies=[Depends(viewer)])
    def feedback():
        with runtime.sessions() as session:
            rows = session.scalars(select(Audit).where(Audit.node == "review_feedback").order_by(Audit.id))
            return {"version": "review-feedback-v1", "records": [
                {key: value for key, value in row.detail.items() if key not in {"owner", "note", "review_id"}}
                for row in rows if row.detail.get("reviewed_classification") or row.detail.get("correction")]}

    @app.get("/api/queue", dependencies=[Depends(viewer)])
    def queue():
        with runtime.sessions() as session:
            actions = session.scalars(select(Action).where(Action.status.in_(("pending", "dispatching", "retry", "dead", "uncertain", "suppressed", "cancelled", "cancel_requested")))
                                      .order_by(Action.created_at.desc()).limit(200))
            receipts = session.scalars(select(Receipt).where(Receipt.status.in_(("processing", "queued", "retry", "dead")))
                                       .order_by(Receipt.created_at.desc()).limit(200))
            return {"actions": [objects(row, "id", "lead_id", "template", "status", "error", "attempts", "available_at") for row in actions],
                    "receipts": [receipt_view(row) for row in receipts]}

    @app.post("/api/queue/{kind}/{item_id}/retry", dependencies=[Depends(operator)])
    def retry(kind: str, item_id: str):
        now = runtime.clock.now()
        with runtime.sessions.begin() as session:
            lock_workflow(session)
            model = {"action": Action, "receipt": Receipt}.get(kind)
            row = session.get(model, item_id) if model else None
            if row is None:
                raise HTTPException(404, "Queue item not found")
            if row.status not in {"dead", "retry"}:
                raise HTTPException(409, "Only failed items with known outcomes can be retried")
            if kind == "action" and (row.reserved_at or session.get(Lead, row.lead_id).opted_out):
                raise HTTPException(409, "Action requires manual reconciliation")
            row.status = "retry"
            row.available_at = now
            row.attempts = 0
            SqlAudit(session, now).record(row.correlation_id if kind == "action" else row.id, "operator_retry",
                                         {"kind": kind, "id": item_id}, row.lead_id)
        return {"status": "retry"}

    def lab_access():
        if not runtime.faults.enabled:
            raise HTTPException(404, "Reliability lab disabled")

    @app.get("/api/lab", dependencies=[Depends(operator)])
    def lab():
        lab_access()
        return {"faults": sorted(Faults.OPTIONS)}

    @app.post("/api/lab/fault", dependencies=[Depends(operator)])
    def fault(change: FaultRequest):
        lab_access()
        if change.name not in Faults.OPTIONS:
            raise HTTPException(404, "Unknown fault")
        runtime.faults.arm(change.name, change.count)
        return {"armed": change.name, "count": change.count}

    @app.post("/api/lab/clock", dependencies=[Depends(operator)])
    def clock(change: ClockRequest):
        lab_access()
        return {"clock": runtime.clock.advance(change.hours)}

    @app.get("/api/evaluation", dependencies=[Depends(viewer)])
    def evaluation():
        results = []
        for path in sorted((ROOT / "evaluation" / "results").glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if "run" in data:
                    results.append(data)
            except (OSError, ValueError):
                continue
        return {"runs": results}

    return app


app = create_app()

from datetime import datetime, timedelta, timezone
import logging
import random
import re
from time import perf_counter

from sqlalchemy import func, select, update

from backend.app.domain.events import LeadEvent, redact, safety
from backend.app.domain.policy import transition
from backend.app.infrastructure.db import Action, Audit, Conversation, Receipt, Review, uid
from backend.app.repositories.sql import SqlAudit, SqlLeads, cancel_actions, lock_workflow, review
from backend.app.workflows.qualification import build_graph, invoke

logger = logging.getLogger("leadpilot")
COMMAND = re.compile(r"^\s*(SLOT\s+([A-Za-z0-9]+)|CONFIRM)\s*[.!]?\s*$", re.I)


class IngressLimit(Exception):
    pass


def receipt_view(receipt):
    return {"id": receipt.id, "source": receipt.source, "event_id": receipt.event_id, "status": receipt.status,
            "attempts": receipt.attempts, "lead_id": receipt.lead_id, "result": receipt.result}


def delay_seconds(attempts):
    return min(300, (2 ** attempts) * 5) + random.uniform(0, 3)


def opt_out(session, lead, now):
    transition(lead, "Opted-out")
    lead.opted_out = True
    lead.route = "suppress"
    lead.updated_at = now
    for thread in session.scalars(select(Conversation).where(Conversation.lead_id == lead.id)):
        thread.consent = False
        thread.deadline = None
    cancel_actions(session, lead.id)


class LeadWorkflow:
    def __init__(self, factory, config, clock, model, faults, booking,
                 leads=SqlLeads, audit=SqlAudit, trace=None):
        self.sessions = factory
        self.config = config
        self.clock = clock
        self.model = model
        self.faults = faults
        self.booking = booking
        self.leads = leads
        self.audit = audit
        self.trace = trace

    def ingress(self, event):
        now = self.clock.now()
        with self.sessions.begin() as session:
            lock_workflow(session)
            statement = select(Receipt).where(Receipt.source == event.source, Receipt.tenant == event.tenant,
                                              Receipt.event_id == event.event_id)
            receipt = session.scalar(statement)
            if receipt is not None:
                self.audit(session, now).record(receipt.id, "webhook_replay", {"source": event.source}, receipt.lead_id)
                return receipt_view(receipt), True
            flag = safety(event.text, event.consent)
            recent = session.scalar(select(func.count()).select_from(Receipt).where(
                Receipt.source == event.source, Receipt.tenant == event.tenant, Receipt.actor == event.actor,
                Receipt.created_at >= now - timedelta(minutes=1)
            ))
            if recent >= self.config.inbound_limit and flag != "opt_out":
                raise IngressLimit
            receipt = Receipt(source=event.source, tenant=event.tenant, event_id=event.event_id, actor=event.actor,
                              payload=event.model_dump(mode="json"), created_at=now, available_at=now)
            session.add(receipt)
            session.flush()
            self.audit(session, now).record(receipt.id, "capture", {"source": event.source, "kind": event.kind})
            if flag:
                leads = self.leads(session)
                lead, thread, _, candidates = leads.resolve(event, now)
                session.flush()
                if flag == "opt_out":
                    for lead_id in candidates:
                        opt_out(session, leads.get(lead_id), now)
                        self.audit(session, now).record(receipt.id, "immediate_opt_out", {"route": "suppress"}, lead_id)
                elif not lead.opted_out:
                    if lead.status not in {"Closed", "Handed Over"}:
                        transition(lead, "Handed Over")
                    lead.route = "review"
                    lead.updated_at = now
                    thread.deadline = None
                    cancel_actions(session, lead.id)
                    review(session, lead.id, receipt.id, f"{flag}: verify evidence and consent", now)
                    self.audit(session, now).record(receipt.id, "immediate_handover", {"route": "review", "flag": flag}, lead.id)
                receipt.lead_id = lead.id
            return receipt_view(receipt), False

    def _claim(self):
        now = self.clock.now()
        with self.sessions.begin() as session:
            lock_workflow(session)
            exhausted = session.scalars(select(Receipt).where(Receipt.status == "processing",
                                        Receipt.available_at <= now, Receipt.attempts >= self.config.max_attempts))
            for item in exhausted:
                item.status = "dead"
                item.lease_token = None
                item.result = {"error": "processing_lease_exhausted", "action": "operator_review"}
                self.audit(session, now).record(item.id, "error_handling",
                    {"status": "dead", "attempt": item.attempts, "code": "processing_lease_exhausted"}, item.lead_id)
            session.execute(update(Receipt).where(Receipt.status == "processing", Receipt.available_at <= now)
                            .values(status="queued", lease_token=None))
            if session.scalar(select(Receipt.id).where(Receipt.status == "processing").limit(1)):
                return None
            receipt = session.scalar(select(Receipt).where(Receipt.status.in_(("queued", "retry")),
                                                          Receipt.available_at <= now)
                                     .order_by(Receipt.created_at, Receipt.id).limit(1))
            if receipt is None:
                return None
            receipt.attempts += 1
            receipt.status = "processing"
            receipt.lease_token = uid()
            receipt.available_at = now + timedelta(minutes=5)
            return receipt.id, receipt.lease_token, LeadEvent.model_validate(receipt.payload)

    def process_one(self):
        claim = self._claim()
        if claim is None:
            return False
        receipt_id, token, event = claim
        start = perf_counter()
        started_at = datetime.now(timezone.utc)
        last_context = None
        try:
            with self.sessions() as read:
                thread = read.get(Conversation, event.conversation)
                history = thread.state.get("history", []) if thread else []
            with self.sessions.begin() as session:
                last_context = Persistence(self, session, receipt_id, token, start)
                graph = build_graph(self.model, self.faults, self.config.review_threshold, last_context)
                state = invoke(graph, event, history[-7:], bool(COMMAND.fullmatch(event.text)))
        except Exception as exc:
            now = self.clock.now()
            with self.sessions.begin() as session:
                lock_workflow(session)
                receipt = session.get(Receipt, receipt_id)
                if receipt.lease_token == token:
                    dead = receipt.attempts >= self.config.max_attempts
                    receipt.status = "dead" if dead else "retry"
                    receipt.available_at = now + timedelta(seconds=delay_seconds(receipt.attempts))
                    receipt.lease_token = None
                    receipt.result = {"error": "workflow_failed", "action": "operator_review" if dead else "retry"}
                    audit = self.audit(session, now)
                    if last_context and last_context.partial_trace:
                        for row in last_context.partial_trace:
                            audit.record(receipt_id, row["node"], row, receipt.lead_id)
                    audit.record(receipt_id, "error_handling",
                                 {"status": receipt.status, "attempt": receipt.attempts, "code": type(exc).__name__,
                                  "latency_ms": round((perf_counter() - start) * 1000, 2)}, receipt.lead_id)
            logger.warning("workflow_failed correlation=%s error_type=%s", receipt_id, type(exc).__name__)
        else:
            if self.trace:
                self.trace.publish(receipt_id, started_at, state["route"], state["timeline"])
        return True

    def expire_one(self):
        now = self.clock.now()
        with self.sessions.begin() as session:
            lock_workflow(session)
            thread = session.scalar(select(Conversation).where(Conversation.deadline <= now)
                                    .order_by(Conversation.deadline).limit(1))
            if thread is None:
                return False
            lead = self.leads(session).get(thread.lead_id)
            thread.deadline = None
            thread.state = {**thread.state, "timed_out": True}
            if lead.status == "Awaiting Clarification":
                transition(lead, "Scored")
                lead.route = "review" if lead.scoring.get("classification") in {"Hot", "Warm"} else "park"
                transition(lead, "Handed Over" if lead.route == "review" else "Parked")
                lead.updated_at = now
                correlation = uid()
                cancel_actions(session, lead.id)
                if lead.route == "review":
                    review(session, lead.id, correlation, "clarification_timeout: verify missing evidence", now)
                self.audit(session, now).record(correlation, "clarification_timeout",
                    {"route": lead.route, "score": lead.scoring.get("total"), "missing": thread.state.get("missing", [])}, lead.id)
            return True


class Persistence:
    def __init__(self, workflow, session, receipt_id, token, started):
        self.workflow = workflow
        self.session = session
        self.receipt_id = receipt_id
        self.token = token
        self.started = started
        self.partial_trace = []
        self.booking_result = None

    def crm(self, state):
        self.partial_trace = state["timeline"]
        lock_workflow(self.session)
        self.now = self.workflow.clock.now()
        self.receipt = self.session.get(Receipt, self.receipt_id)
        if self.receipt.lease_token != self.token:
            raise RuntimeError("Receipt lease lost")
        if self.workflow.faults.take("crm_failure"):
            raise RuntimeError("Injected CRM failure")
        event = state["event"]
        self.lead, self.thread, conflict, candidates = self.workflow.leads(self.session).resolve(event, self.now)
        self.session.flush()
        stale = self.thread.last_event_at is not None and event.occurred_at < self.thread.last_event_at
        flag = state["guard"]
        fixed = None
        fixed_reason = None
        if self.lead.opted_out or flag == "opt_out":
            for candidate in candidates if flag == "opt_out" else [self.lead.id]:
                opt_out(self.session, self.workflow.leads(self.session).get(candidate), self.now)
            fixed, fixed_reason = "suppress", "consent_withdrawn"
        elif self.lead.status == "Closed":
            fixed, fixed_reason = "ignored", "lead_closed"
        elif flag or conflict:
            fixed, fixed_reason = "review", flag or "identity_conflict"
        elif stale or self.lead.status in {"Handed Over", "Booked"}:
            fixed, fixed_reason = "ignored", "stale_event" if stale else "terminal_lead_state"
        elif state["booking_command"]:
            fixed = "booking_reply" if self.lead.status == "Booking Pending" and self.thread.consent else "ignored"
            fixed_reason = "booking_command_received" if fixed == "booking_reply" else "booking_command_not_authorized"
        else:
            transition(self.lead, "Qualifying")
        if not stale and not self.lead.opted_out and not flag and not conflict and fixed != "ignored":
            if event.consent is True and event.kind != "comment":
                self.thread.consent = True
            self.thread.last_event_at = event.occurred_at
        if fixed is None:
            cancel_actions(self.session, self.lead.id)
            history = [*self.thread.state.get("history", []), redact(event.text)][-8:]
            self.thread.state = {**self.thread.state, "history": history}
            self.thread.deadline = None
        self.receipt.lead_id = self.lead.id
        self.session.execute(update(Audit).where(Audit.correlation_id == self.receipt.id, Audit.lead_id.is_(None))
                             .values(lead_id=self.lead.id))
        self.lead.updated_at = self.now
        context = {"fixed_route": fixed, "fixed_reason": fixed_reason, "conflict": conflict, "consent": self.thread.consent,
                   "already_clarified": bool(self.thread.state.get("clarified")), "stale_event": stale}
        return {"context": context, "_detail": {"lead_id": self.lead.id, "status": self.lead.status, **context}}

    def enqueue(self, template, parameters):
        action = Action(lead_id=self.lead.id, conversation_key=self.thread.key, correlation_id=self.receipt.id,
                        idempotency_key=f"{self.receipt.id}:{template}", template=template, parameters=parameters,
                        created_at=self.now, available_at=self.now)
        self.session.add(action)

    def apply(self, state):
        route = state["route"]
        lead = self.lead
        thread = self.thread
        context = state["context"]
        if context["fixed_route"] is None:
            qualification = state["extraction"].qualification.model_dump(mode="json")
            lead.qualification = {**qualification, "missing": state["missing"]}
            lead.scoring = state["result"]
            lead.certainty = {**state["certainty"], "route_reason": state["route_reason"]}
            thread.state = {**thread.state, "missing": state["missing"], "timed_out": False}
            transition(lead, "Scored")
        if route != "ignored":
            lead.route = route
        if route == "review":
            if lead.status != "Handed Over":
                transition(lead, "Handed Over")
            thread.deadline = None
            cancel_actions(self.session, lead.id)
            why = state["route_reason"]
            if not self.session.scalar(select(Review.id).where(Review.correlation_id == self.receipt.id)):
                review(self.session, lead.id, self.receipt.id, f"{why}: verify evidence and consent", self.now)
        elif route == "park":
            transition(lead, "Parked")
        elif route == "clarify":
            thread.state = {**thread.state, "clarified": True}
            # Delivery sets the reply deadline, so quiet hours and retries do not shorten it.
            transition(lead, "Awaiting Clarification")
            self.enqueue("clarify", {"questions": state["questions"]})
        elif route == "follow_up":
            self.enqueue("follow_up", {"service": lead.qualification["service"]})
        elif route == "offer_booking":
            slots = self.workflow.booking.availability(self.session, self.now)
            if slots:
                thread.state = {**thread.state, "slots": slots, "selected": None}
                transition(lead, "Booking Pending")
                self.enqueue("offer_booking", {"slots": slots})
            else:
                lead.route = "review"
                lead.certainty = {**lead.certainty, "route_reason": "no_available_slots"}
                transition(lead, "Handed Over")
                review(self.session, lead.id, self.receipt.id, "no_available_slots: arrange consultation manually", self.now)
        elif route == "booking_reply":
            self.booking_reply(state["event"].text)
        return {"_detail": {"route": route, "status_after": lead.status, "booking": self.booking_result}}

    def booking_reply(self, text):
        match = COMMAND.fullmatch(text)
        thread = self.thread
        chosen = match[2].upper() if match[2] else None
        if chosen:
            offer_delivered = self.session.scalar(select(Action.id).where(
                Action.conversation_key == thread.key, Action.template == "offer_booking",
                Action.status == "sent").order_by(Action.created_at.desc()).limit(1))
            if offer_delivered and chosen in {slot["id"] for slot in thread.state.get("slots", [])}:
                thread.state = {**thread.state, "selected": chosen}
                self.lead.route = "confirm_booking"
                self.booking_result = {"selected": chosen, "next": "Reply CONFIRM to reserve"}
            else:
                self.booking_result = {"error": "slot_not_offered"}
        elif thread.state.get("selected"):
            result = self.workflow.booking.reserve(self.session, thread.state["selected"], self.lead.id, self.now)
            if result:
                transition(self.lead, "Booked")
                self.lead.route = "booked"
                thread.state = {**thread.state, "booking": result}
                self.enqueue("booking_confirmation", result)
            else:
                thread.state = {**thread.state, "selected": None}
                transition(self.lead, "Handed Over")
                self.lead.route = "review"
                review(self.session, self.lead.id, self.receipt.id, "slot_unavailable: offer verified alternatives", self.now)
            self.booking_result = result or {"error": "slot_unavailable"}
        else:
            self.booking_result = {"error": "select_slot_first"}

    def audit(self, state):
        audit = self.workflow.audit(self.session, self.now)
        for row in state["timeline"]:
            audit.record(self.receipt.id, row["node"], row, self.lead.id)
        elapsed = round((perf_counter() - self.started) * 1000, 2)
        audit.record(self.receipt.id, "audit_persistence", {"latency_ms": elapsed, "status": "completed"}, self.lead.id)
        self.receipt.result = {"route": self.lead.route if state["route"] != "ignored" else "ignored",
                               "score": self.lead.scoring.get("total"), "confidence": self.lead.certainty.get("value"),
                               "classification": self.lead.scoring.get("classification"),
                               "conversation_status": self.lead.status, "booking": self.booking_result}
        self.receipt.status = "processed"
        self.receipt.lease_token = None
        logger.info("workflow_processed correlation=%s route=%s latency_ms=%s",
                    self.receipt.id, state["route"], elapsed)
        return {}

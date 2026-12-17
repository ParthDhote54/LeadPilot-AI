from datetime import time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select

from backend.app.application.workflow import delay_seconds
from backend.app.domain.policy import transition
from backend.app.infrastructure.db import Action, Conversation, Lead, Review
from backend.app.integrations.simulation import DeliveryFailure, render
from backend.app.repositories.sql import SqlAudit, lock_workflow, review


def quiet_until(now, config):
    if config.quiet_start == config.quiet_end:
        return None
    local = now.astimezone(ZoneInfo(config.quiet_timezone))
    start, end = config.quiet_start, config.quiet_end
    quiet = start <= local.hour < end if start < end else local.hour >= start or local.hour < end
    if not quiet:
        return None
    date = local.date() + timedelta(days=int(start > end and local.hour >= start))
    return local.combine(date, time(end), local.tzinfo).astimezone(timezone.utc)


class Outbox:
    def __init__(self, factory, config, clock, delivery, audit=SqlAudit):
        self.sessions = factory
        self.config = config
        self.clock = clock
        self.delivery = delivery
        self.audit = audit

    def claim(self):
        now = self.clock.now()
        with self.sessions.begin() as session:
            lock_workflow(session)
            action = session.scalar(select(Action).where(
                Action.status.in_(("pending", "retry", "dispatching", "cancel_requested")),
                or_(Action.status == "cancel_requested", Action.available_at <= now)
            ).order_by(Action.created_at, Action.id).limit(1))
            if action is None:
                return None, False
            if action.status == "cancel_requested":
                if self.delivery.accepted(session, action):
                    self.sent(session, action, now)
                elif self.delivery.idempotent:
                    self.finish(session, action, "cancelled", "policy_suppressed", now)
                else:
                    self.finish(session, action, "uncertain", "cancelled_after_dispatch_claim", now)
                return None, True
            if action.status == "dispatching" and not self.delivery.idempotent:
                self.finish(session, action, "uncertain", "expired_dispatch_lease", now)
                return None, True
            if action.reserved_at and self.delivery.accepted(session, action):
                self.sent(session, action, now)
                return None, True
            if action.status == "dispatching" and action.attempts >= self.config.max_attempts:
                self.finish(session, action, "uncertain", "dispatch_lease_exhausted", now)
                return None, True
            if not self.allowed(session, action, now):
                return None, True
            quiet = quiet_until(now, self.config)
            if quiet:
                action.available_at = quiet
                self.log(session, action, now, "deferred_for_quiet_hours")
                return None, True
            if not action.reserved_at:
                count = session.scalar(select(func.count()).select_from(Action).where(
                    Action.lead_id == action.lead_id, Action.id != action.id,
                    or_(Action.reserved_at >= now - timedelta(days=7), Action.delivered_at >= now - timedelta(days=7))
                ))
                if count >= self.config.outbound_limit:
                    self.finish(session, action, "suppressed", "rolling_message_limit", now)
                    return None, True
                action.reserved_at = now
            action.status = "dispatching"
            action.attempts += 1
            action.available_at = now + timedelta(minutes=2)
            self.log(session, action, now, "dispatch_claimed")
            return (action.id, action.attempts), True

    def allowed(self, session, action, now):
        lead = session.get(Lead, action.lead_id)
        thread = session.get(Conversation, action.conversation_key)
        if action.reserved_at and self.delivery.accepted(session, action):
            self.sent(session, action, now)
            return False
        if lead.opted_out or not thread.consent or lead.status in {"Handed Over", "Closed"}:
            self.finish(session, action, "cancelled", "consent_or_policy_block", now)
            return False
        return True

    def tick(self):
        claim, worked = self.claim()
        if claim is None:
            return worked
        action_id, attempt = claim
        now = self.clock.now()
        with self.sessions.begin() as session:
            lock_workflow(session)
            action = session.get(Action, action_id)
            if action.status != "dispatching" or action.attempts != attempt:
                return True
            if not self.allowed(session, action, now):
                return True
            try:
                body = render(action.template, action.parameters)
            except (KeyError, ValueError, TypeError):
                action.reserved_at = None
                self.finish(session, action, "dead", "invalid_template_parameters", now)
                return True
            try:
                self.delivery.send(session, action, body, now)
            except DeliveryFailure as exc:
                if exc.ambiguous and not self.delivery.idempotent:
                    self.finish(session, action, "uncertain", exc.code, now)
                elif exc.permanent or action.attempts >= self.config.max_attempts:
                    if not exc.ambiguous:
                        action.reserved_at = None
                    self.finish(session, action, "dead", exc.code, now)
                    lead = session.get(Lead, action.lead_id)
                    if session.scalar(select(Review.id).where(Review.correlation_id == action.id)) is None:
                        review(session, lead.id, action.id, "delivery_failed: manually verify the next step", now)
                else:
                    if not exc.ambiguous:
                        action.reserved_at = None
                    action.status = "retry"
                    action.error = exc.code
                    action.available_at = now + timedelta(seconds=delay_seconds(action.attempts))
                    self.log(session, action, now, "retry_scheduled")
            else:
                self.sent(session, action, now)
        return True

    def sent(self, session, action, now):
        action.status = "sent"
        action.delivered_at = action.reserved_at or now
        action.error = None
        lead = session.get(Lead, action.lead_id)
        thread = session.get(Conversation, action.conversation_key)
        if action.template == "follow_up" and lead.status == "Scored":
            transition(lead, "Follow-up Sent")
        if action.template == "clarify" and lead.status == "Awaiting Clarification":
            thread.deadline = action.delivered_at + timedelta(hours=self.config.clarification_hours)
        lead.updated_at = now
        self.log(session, action, now, "sent")

    def finish(self, session, action, status, code, now):
        action.status = status
        action.error = code
        self.log(session, action, now, status)
        if status == "suppressed" and action.template == "clarify":
            lead = session.get(Lead, action.lead_id)
            if lead.status == "Awaiting Clarification":
                transition(lead, "Scored")
                transition(lead, "Parked")
                lead.route = "park"
        if status == "uncertain":
            existing = session.scalar(select(Review.id).where(Review.correlation_id == action.id))
            if not existing:
                review(session, action.lead_id, action.id, "delivery_uncertain: reconcile with the provider", now)

    def log(self, session, action, now, event):
        self.audit(session, now).record(action.correlation_id, "outbox", {
            "action_id": action.id, "event": event, "status": action.status, "attempt": action.attempts,
            "error": action.error, "available_at": action.available_at.isoformat(), "template": action.template,
        }, action.lead_id)

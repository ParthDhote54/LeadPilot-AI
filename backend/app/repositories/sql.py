from sqlalchemy import select, update

from backend.app.infrastructure.db import Action, Audit, Conversation, Identity, Lead, Mutex, Review

PENDING = ("pending", "retry", "dispatching")


def lock_workflow(session):
    # An explicit database write acquires the same lock on PostgreSQL and SQLite.
    changed = session.execute(update(Mutex).where(Mutex.id == 1).values(version=Mutex.version + 1)).rowcount
    if changed != 1:
        raise RuntimeError("Database schema must be migrated before running LeadPilot")


class SqlLeads:
    def __init__(self, session):
        self.session = session

    def get(self, lead_id):
        return self.session.get(Lead, lead_id)

    def resolve(self, event, now):
        source = f"src:{event.source_identity}"
        contact_keys = event.contact.verified_keys()
        keys = [source, *contact_keys]
        known = {item.key: item.lead_id for item in self.session.scalars(select(Identity).where(Identity.key.in_(keys)))}
        candidates = set(known.values())
        lead_id = known.get(source) or (next(iter(candidates)) if len(candidates) == 1 else None)
        lead = self.get(lead_id) if lead_id else Lead(created_at=now, updated_at=now, contacts={})
        if lead_id is None:
            self.session.add(lead)
            self.session.flush()
        historical = set(self.session.scalars(select(Identity.key).where(Identity.lead_id == lead.id, Identity.source == "verified")))
        conflict = len(candidates) > 1 or any(
            old.split(":", 1)[0] == new.split(":", 1)[0] and old != new
            for old in historical for new in contact_keys
        )
        if not conflict:
            contacts = dict(lead.contacts)
            for kind in ("email", "phone"):
                value = getattr(event.contact, kind)
                verified = getattr(event.contact, kind + "_verified")
                if value and (verified or not contacts.get(kind + "_verified")):
                    contacts[kind] = value
                    contacts[kind + "_verified"] = verified
            lead.contacts = contacts
        for key in ([source] if conflict else keys):
            if key not in known:
                self.session.add(Identity(key=key, lead_id=lead.id,
                                          source=event.source if key == source else "verified", created_at=now))
        conversation = self.session.get(Conversation, event.conversation)
        if conversation is None:
            conversation = Conversation(key=event.conversation, source=event.source, lead_id=lead.id, state={})
            self.session.add(conversation)
        return lead, conversation, conflict, candidates | {lead.id}


class SqlAudit:
    def __init__(self, session, now):
        self.session = session
        self.now = now

    def record(self, correlation, node, detail, lead_id=None):
        self.session.add(Audit(correlation_id=correlation, node=node, detail=detail, lead_id=lead_id, created_at=self.now))


def cancel_actions(session, lead_id):
    pending = update(Action).where(Action.lead_id == lead_id, Action.status.in_(PENDING))
    session.execute(pending.where(Action.reserved_at.is_(None))
                    .values(status="cancelled", error="policy_suppressed"))
    session.execute(pending.where(Action.reserved_at.is_not(None))
                    .values(status="cancel_requested", error="policy_suppressed"))


def review(session, lead_id, correlation, reason, now):
    session.add(Review(lead_id=lead_id, correlation_id=correlation, reason=reason, created_at=now))

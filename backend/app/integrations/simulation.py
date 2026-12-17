from datetime import timedelta

from sqlalchemy import select

from backend.app.domain.policy import QUESTIONS
from backend.app.infrastructure.db import DeliveryRecord, Slot

SERVICE_LABELS = {"web": "website", "automation": "automation", "crm": "CRM", "analytics": "analytics"}


class DeliveryFailure(Exception):
    def __init__(self, code, *, permanent=False, ambiguous=False):
        super().__init__(code)
        self.code = code
        self.permanent = permanent
        self.ambiguous = ambiguous


def render(template, params):
    if template == "clarify":
        return "Thanks for reaching out. " + " ".join(QUESTIONS[item] for item in params["questions"][:2])
    if template == "follow_up":
        label = SERVICE_LABELS.get(params.get("service"), "technology services")
        return f"Thanks for asking about {label}. We can share an overview of the next steps if you are interested."
    if template == "offer_booking":
        slots = "; ".join(f"{item['id']} ({item['start']})" for item in params["slots"])
        return f"Simulation: consultation availability (UTC): {slots}. Reply SLOT followed by the slot ID to select."
    if template == "booking_confirmation":
        return f"Simulation: booking confirmed for {params['start']} UTC. Reference {params['reference']}. No real meeting was created."
    raise ValueError("Unknown approved template")


class SimulatedDelivery:
    idempotent = True

    def __init__(self, faults):
        self.faults = faults

    def accepted(self, session, action):
        return session.get(DeliveryRecord, action.idempotency_key) is not None

    def send(self, session, action, body, now):
        if self.accepted(session, action):
            return
        if self.faults.take("delivery_permanent"):
            raise DeliveryFailure("simulated_permanent", permanent=True)
        if self.faults.take("delivery_transient"):
            raise DeliveryFailure("simulated_transient")
        session.add(DeliveryRecord(key=action.idempotency_key, action_id=action.id, body=body, accepted_at=now))
        if self.faults.take("lost_ack"):
            raise DeliveryFailure("simulated_ack_lost", ambiguous=True)


class SimulatedBooking:
    def availability(self, session, now):
        first = (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
        for day in range(3):
            start = first + timedelta(days=day)
            slot_id = start.strftime("S%Y%m%d")
            if session.get(Slot, slot_id) is None:
                session.add(Slot(id=slot_id, start_at=start))
        session.flush()
        available = session.scalars(select(Slot).where(Slot.start_at > now, Slot.booked_lead_id.is_(None))
                                    .order_by(Slot.start_at).limit(3))
        return [{"id": slot.id, "start": slot.start_at.isoformat()} for slot in available]

    def reserve(self, session, slot_id, lead_id, now):
        slot = session.get(Slot, slot_id)
        if slot is None or slot.start_at <= now or slot.booked_lead_id is not None:
            return None
        slot.booked_lead_id = lead_id
        reference = f"SIM-{slot.id}-{lead_id[:8]}"
        slot.booked_reference = reference
        return {"reference": reference, "start": slot.start_at.isoformat(), "simulated": True,
                "platform": "Google Meet simulation", "join_url": f"https://meet.example.invalid/{reference.lower()}"}


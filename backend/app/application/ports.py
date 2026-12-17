from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from backend.app.domain.events import LeadEvent, Qualification


@dataclass
class Extraction:
    qualification: Qualification
    attempts: list[dict]
    valid: bool
    issues: list[str]


class LLMProvider(Protocol):
    def extract(self, messages: list[str]) -> Extraction: ...


class LeadRepository(Protocol):
    def resolve(self, event: LeadEvent, now: datetime): ...
    def get(self, lead_id: str): ...


class AuditRepository(Protocol):
    def record(self, correlation: str, node: str, detail: dict, lead_id: str | None = None): ...


class DeliveryProvider(Protocol):
    idempotent: bool
    def send(self, session, action, body: str, now: datetime): ...
    def accepted(self, session, action) -> bool: ...


class BookingProvider(Protocol):
    def availability(self, session, now: datetime) -> list[dict]: ...
    def reserve(self, session, slot_id: str, lead_id: str, now: datetime) -> dict | None: ...


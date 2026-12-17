from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, Engine, ForeignKey, Index, JSON, String, UniqueConstraint, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator):
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


def uid():
    return str(uuid4())


class Base(DeclarativeBase):
    type_annotation_map = {datetime: UTCDateTime(), dict: JSON, str: String(512)}


class Mutex(Base):
    __tablename__ = "workflow_mutex"
    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(default=0)


class Lead(Base):
    __tablename__ = "leads"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    status: Mapped[str] = mapped_column(String(32), default="New", index=True)
    owner: Mapped[str | None]
    contacts: Mapped[dict] = mapped_column(default=dict)
    qualification: Mapped[dict] = mapped_column(default=dict)
    scoring: Mapped[dict] = mapped_column(default=dict)
    certainty: Mapped[dict] = mapped_column(default=dict)
    route: Mapped[str | None] = mapped_column(String(32))
    opted_out: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]


class Identity(Base):
    __tablename__ = "lead_identities"
    key: Mapped[str] = mapped_column(primary_key=True)
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id"), index=True)
    source: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime]


class Conversation(Base):
    __tablename__ = "conversations"
    key: Mapped[str] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(16))
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id"), index=True)
    consent: Mapped[bool] = mapped_column(default=False)
    state: Mapped[dict] = mapped_column(default=dict)
    deadline: Mapped[datetime | None] = mapped_column(index=True)
    last_event_at: Mapped[datetime | None]


class Receipt(Base):
    __tablename__ = "webhook_receipts"
    __table_args__ = (
        UniqueConstraint("source", "tenant", "event_id", name="uq_webhook_source_event"),
        Index("ix_receipt_queue", "status", "available_at", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    source: Mapped[str] = mapped_column(String(16))
    tenant: Mapped[str]
    event_id: Mapped[str]
    actor: Mapped[str]
    payload: Mapped[dict]
    status: Mapped[str] = mapped_column(String(24), default="queued")
    result: Mapped[dict] = mapped_column(default=dict)
    attempts: Mapped[int] = mapped_column(default=0)
    lease_token: Mapped[str | None] = mapped_column(String(36))
    available_at: Mapped[datetime]
    created_at: Mapped[datetime]
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id"), index=True)


class Audit(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id"), index=True)
    correlation_id: Mapped[str] = mapped_column(String(36), index=True)
    node: Mapped[str] = mapped_column(String(48))
    detail: Mapped[dict]
    created_at: Mapped[datetime]


class Review(Base):
    __tablename__ = "human_reviews"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id"), index=True)
    correlation_id: Mapped[str] = mapped_column(String(36), unique=True)
    reason: Mapped[str]
    owner: Mapped[str | None]
    state: Mapped[str] = mapped_column(String(24), default="open", index=True)
    created_at: Mapped[datetime]
    accepted_at: Mapped[datetime | None]


class Action(Base):
    __tablename__ = "outbox_actions"
    __table_args__ = (Index("ix_action_queue", "status", "available_at"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id"), index=True)
    conversation_key: Mapped[str] = mapped_column(ForeignKey("conversations.key"))
    correlation_id: Mapped[str] = mapped_column(String(36), index=True)
    idempotency_key: Mapped[str] = mapped_column(unique=True)
    template: Mapped[str] = mapped_column(String(32))
    parameters: Mapped[dict] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(24), default="pending")
    available_at: Mapped[datetime]
    created_at: Mapped[datetime]
    reserved_at: Mapped[datetime | None]
    delivered_at: Mapped[datetime | None]
    attempts: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None]


class DeliveryRecord(Base):
    __tablename__ = "simulated_deliveries"
    key: Mapped[str] = mapped_column(primary_key=True)
    action_id: Mapped[str] = mapped_column(ForeignKey("outbox_actions.id"), unique=True)
    body: Mapped[str] = mapped_column(String(2000))
    accepted_at: Mapped[datetime]


class Slot(Base):
    __tablename__ = "booking_slots"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    start_at: Mapped[datetime] = mapped_column(unique=True)
    booked_lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id"), index=True)
    booked_reference: Mapped[str | None]


def make_engine(url: str) -> Engine:
    for scheme in ("postgres://", "postgresql://"):
        if url.startswith(scheme):
            url = "postgresql+psycopg://" + url[len(scheme):]
    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def enable_integrity(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=10000")
            cursor.close()
    return engine


def sessions(engine):
    return sessionmaker(engine, expire_on_commit=False)


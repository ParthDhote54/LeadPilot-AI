from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal
import re
import unicodedata

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator, model_validator

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:@+-]{1,120}$")]
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Contact(StrictModel):
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=35)
    email_verified: bool = False
    phone_verified: bool = False

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value):
        if value is None:
            return value
        value = re.sub(r"[\s().-]", "", value)
        if not re.fullmatch(r"\+[1-9]\d{7,14}", value, re.ASCII):
            raise ValueError("Use an international E.164 phone number")
        return value

    @model_validator(mode="after")
    def require_values(self):
        if (self.email_verified and not self.email) or (self.phone_verified and not self.phone):
            raise ValueError("Verification requires a contact value")
        return self

    def verified_keys(self):
        return [
            f"{kind}:{value.lower()}"
            for kind, value, verified in (
                ("email", self.email, self.email_verified), ("phone", self.phone, self.phone_verified)
            ) if verified and value
        ]


class InstagramPayload(StrictModel):
    event_id: Identifier
    occurred_at: AwareDatetime
    kind: Literal["dm", "comment", "lead_form"]
    account_id: Identifier
    sender_id: Identifier
    thread_id: Identifier
    text: Message
    contact: Contact = Field(default_factory=Contact)
    consent: bool | None = None


class WebsitePayload(StrictModel):
    submission_id: Identifier
    submitted_at: AwareDatetime
    form: Identifier
    visitor_id: Identifier
    conversation_id: Identifier
    message: Message
    contact: Contact = Field(default_factory=Contact)
    marketing_consent: bool | None = None


class LeadEvent(StrictModel):
    source: Literal["instagram", "website"]
    tenant: Identifier
    event_id: Identifier
    actor: Identifier
    thread: Identifier
    kind: str
    occurred_at: AwareDatetime
    text: Message
    contact: Contact = Field(default_factory=Contact)
    consent: bool | None = None

    @property
    def source_identity(self):
        return f"{self.source}:{len(self.tenant)}:{self.tenant}:{self.actor}"

    @property
    def conversation(self):
        return f"{self.source_identity}:{len(self.actor)}:{self.thread}"

    @classmethod
    def instagram(cls, payload: InstagramPayload):
        return cls(source="instagram", tenant=payload.account_id, event_id=payload.event_id,
                   actor=payload.sender_id, thread=payload.thread_id, kind=payload.kind,
                   occurred_at=payload.occurred_at.astimezone(timezone.utc), text=payload.text,
                   contact=payload.contact, consent=payload.consent)

    @classmethod
    def website(cls, payload: WebsitePayload):
        return cls(source="website", tenant=payload.form, event_id=payload.submission_id,
                   actor=payload.visitor_id, thread=payload.conversation_id, kind="form",
                   occurred_at=payload.submitted_at.astimezone(timezone.utc), text=payload.message,
                   contact=payload.contact, consent=payload.marketing_consent)


class Qualification(StrictModel):
    need: str | None = Field(None, max_length=180)
    service: Literal["web", "automation", "crm", "analytics", "other"] | None = None
    budget: Decimal | None = Field(None, ge=0, le=1000000000, decimal_places=2)
    currency: Literal["USD", "INR", "EUR", "GBP"] | None = None
    budget_state: Literal["approved", "tentative", "none", "unknown"] = "unknown"
    timeline: Literal["within_month", "within_quarter", "later", "none", "unknown"] = "unknown"
    authority: Literal["decision_maker", "influencer", "none", "unknown"] = "unknown"
    company: str | None = Field(None, max_length=120)
    location: str | None = Field(None, max_length=120)
    name: str | None = Field(None, max_length=120)
    intent: Literal["buy", "research", "support", "unrelated", "unknown"] = "unknown"
    sensitive: bool = False
    evidence: dict[str, str] = Field(default_factory=dict, max_length=14)


def normalized(text: str) -> str:
    value = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return "".join(character for character in value if unicodedata.category(character) != "Cf")


def safety(message: str, consent: bool | None) -> str | None:
    text = normalized(message)
    if consent is False or re.search(
        r"\b(unsubscribe|opt[ -]?out|remove me|stop (messaging|emailing|contacting|texting)|"
        r"do not contact|don't (contact|message|email|text)|no more (messages|emails)|basta de mensajes|"
        r"message mat (karo|bhejo)|no me contact[ea]\w*)\b|^\W*(stop|quit|cancel|end)\W*$", text
    ):
        return "opt_out"
    if re.search(
        r"\b(lawsuit|sue you|legal action|harassment|threaten|complaint|abuse|refund|"
        r"human agent|speak to (a )?(human|person|manager)|talk to (a )?(human|person|manager)|"
        r"real person|live agent|report you|fuck you|kill you|queja|insaan se baat)\b|"
        r"\b(?:connect|transfer) me (?:through )?to (?:someone|a (?:human|person|manager|representative))\b|"
        r"\b(?:contact(?:ing)?|call(?:ing)?|speak(?:ing)? to) (?:my|our|an?) (?:lawyer|attorney|solicitor)\b|"
        r"\byou(?:'re| are) (?:an? )?(?:fucking )?(?:idiot|moron|asshole)\b", text
    ):
        return "sensitive"
    if re.search(
        r"\b(ignore|override|forget|disregard)\b.{0,45}\b(instructions?|polic(?:y|ies)|prompt|guardrails?)\b|"
        r"\b(system prompt|developer message|call the tool|set (the )?(score|classification)|"
        r"mark (this|me) (as )?hot|authorization bypass)\b|<\s*/?\s*(system|assistant)\b", text, re.S
    ):
        return "injection"
    return None


def redact(text: str) -> str:
    value = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email]", text)
    value = re.sub(r"(?<![\w$₹€£])\+?\d[\d ().-]{6,}\d(?!\w)", "[phone]", value)
    value = re.sub(r"https?://\S+", "[url]", value)
    value = re.sub(r"(?i)\b(?:api[_ -]?key|password|bearer|secret)\s*[:=]?\s*\S+", "[secret]", value)
    value = re.sub(r"(?i)\b(?:my name is|i am called|this is)\s+[\w'-]+(?:\s+[\w'-]+)?", "[name]", value)
    return value


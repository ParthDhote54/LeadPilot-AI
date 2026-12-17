import json
import os
import re
from decimal import Decimal
from time import perf_counter

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langsmith import tracing_context
from pydantic import BaseModel, ValidationError

from backend.app.application.ports import Extraction
from backend.app.domain.events import Qualification, normalized, redact
from backend.app.prompts.qualification import PROMPTS


class EvidenceQuotes(BaseModel):
    need: str | None = None
    service: str | None = None
    intent: str | None = None
    budget: str | None = None
    currency: str | None = None
    budget_state: str | None = None
    timeline: str | None = None
    authority: str | None = None
    company: str | None = None
    location: str | None = None
    name: str | None = None


class EvidenceQualification(Qualification):
    evidence: EvidenceQuotes


# Ignore prose separators, but preserve words, signs, currency, numeric punctuation and negation.
EVIDENCE_TOKEN = re.compile(r"""[+\-−]?\d+(?:[.,]\d+)*|[^\W\d_]+(?:['’][^\W\d_]+)*|[^\s\w,.;:!?–—"“”‘’()[\]{}-]""")
AMOUNT = re.compile(r"(?<![\w.,])[+\-−]?\d+(?:,\d{3})*(?:\.\d+)?(?:\s?[kKmM])?(?![\w,.]\d|[\w])")
CURRENCY = {"USD": r"\bUSD\b|US\$", "INR": r"\bINR\b|₹|\bRs\.?(?:\W|$)",
            "EUR": r"\bEUR\b|€", "GBP": r"\bGBP\b|£"}
NEGATIVE_APPROVAL = re.compile(r"\b(?:not (?:yet )?approved|no (?:approved )?budget|funds? (?:are )?pending|"
                               r"not (?:yet )?funded|sin presupuesto|no aprobado)\b")
NEGATIVE_AUTHORITY = re.compile(r"\b(?:cannot (?:approve|sign|authorize)|can(?:'|’)t (?:approve|sign|authorize)|"
                                r"not the (?:decision maker|approver)|no authority|no puedo (?:aprobar|firmar))\b")


def evidence_tokens(text):
    return [normalized(match.group()) for match in EVIDENCE_TOKEN.finditer(text)]


def source_span(quote, messages):
    if not 2 <= len(quote) <= 400:
        return None
    wanted = evidence_tokens(quote)
    if not wanted:
        return None
    for message in reversed(messages):
        spans = list(EVIDENCE_TOKEN.finditer(message))
        words = [normalized(span.group()) for span in spans]
        width = len(wanted)
        for start in range(len(words) - width + 1):
            if words[start:start + width] == wanted:
                source = message[spans[start].start():spans[start + width - 1].end()]
                if len(source) <= 400:
                    return source
    return None


def amount(token):
    cleaned = token.lower().strip().replace(",", "").replace("−", "-")
    scale = {"k": 1000, "m": 1000000}.get(cleaned[-1])
    return Decimal(cleaned[:-1] if scale else cleaned) * (scale or 1)


def public_qualification(q):
    values = q.model_dump(mode="json", exclude={"name", "location", "company"})
    values["need"] = redact(values["need"]) if values["need"] else None
    values["evidence"] = {key: redact(value) for key, value in q.evidence.items()
                          if key not in {"name", "location", "company"}}
    return values


def ground(q: Qualification, messages: list[str], diagnostics: dict | None = None):
    values = q.model_dump()
    evidence = values.pop("evidence")
    issues = []
    supported = {}
    for key, value in tuple(values.items()):
        if value is None or value == "unknown" or key == "sensitive":
            continue
        quote = evidence.get(key, "").strip()
        literal = key in {"need", "company", "location", "name"}
        source = source_span(quote, messages)
        reason = "quote_missing" if not quote else "quote_not_in_message" if source is None else None
        if source is not None:
            if literal and source_span(value, [source]) is None:
                reason = "value_not_in_quote"
            elif key == "budget" and not any(value == amount(token) for token in AMOUNT.findall(normalized(source))):
                reason = "amount_not_in_quote"
            elif key == "currency" and not re.search(CURRENCY[value], source, re.I):
                # A bare dollar sign could refer to currencies other than USD.
                reason = "currency_not_identified"
            elif key == "budget_state" and value == "approved" and NEGATIVE_APPROVAL.search(normalized(source)):
                reason = "approval_negated"
            elif key == "authority" and value == "decision_maker" and NEGATIVE_AUTHORITY.search(normalized(source)):
                reason = "authority_negated"
        if reason is None:
            supported[key] = source
        else:
            issues.append(f"ungrounded_{key}")
            if diagnostics is not None:
                diagnostics[key] = reason
            values[key] = Qualification.model_fields[key].default
    # Competing approvals are held for manual review unless the latest message explicitly corrects the record.
    thread = "\n".join(messages)
    if re.search(r"\b(?:no budget|zero budget|sin presupuesto)\b", thread, re.I) and re.search(
        r"\b(?:approved budget|budget (?:is )?approved|presupuesto aprobado)\b", thread, re.I
    ) and not re.search(r"\b(?:correction|actually|update)\b", messages[-1], re.I):
        issues.append("contradictory_budget")
        for key in ("budget", "currency", "budget_state"):
            values[key] = Qualification.model_fields[key].default
            supported.pop(key, None)
    if q.budget_state == "none" and values["budget"] not in (None, 0):
        issues.append("inconsistent_budget")
        values["budget"] = values["currency"] = None
        supported.pop("budget", None)
        supported.pop("currency", None)
    return Qualification(**values, evidence=supported), issues


class GeminiProvider:
    def __init__(self, model, prompt_version, timeout, api_key=None):
        self.model = model
        self.version = prompt_version
        self.client = ChatGoogleGenerativeAI(model=model, temperature=0, timeout=timeout,
                                            max_retries=0, max_tokens=1800,
                                            api_key=api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"),
                                            vertexai=False).with_structured_output(
                                                EvidenceQualification if prompt_version == "v3" else Qualification,
                                                method="json_schema", include_raw=True
                                            )

    def extract(self, messages):
        original = [redact(message) for message in messages]
        attempts = []
        for index in range(2):
            started = perf_counter()
            meta = {"model": self.model, "prompt": self.version, "attempt": index + 1}
            system = PROMPTS[self.version]
            if index:
                system += "\nThe previous attempt failed validation. Return a complete schema-conforming object."
            try:
                with tracing_context(enabled=False):
                    response = self.client.invoke([SystemMessage(content=system),
                                                   HumanMessage(content=json.dumps(original, ensure_ascii=False))])
                raw = response["raw"]
                meta["usage"] = raw.usage_metadata
                meta["resolved_model"] = raw.response_metadata.get("model_name") or raw.response_metadata.get("model_version")
                if response["parsed"] is None:
                    parse_error = response.get("parsing_error")
                    cause = getattr(parse_error, "__cause__", None)
                    meta["failure_kind"] = ("schema_validation" if isinstance(parse_error, ValidationError)
                                            or isinstance(cause, ValidationError) else "malformed_or_empty_output")
                    raise ValueError("invalid structured output")
                parsed = response["parsed"]
                if isinstance(parsed, EvidenceQualification):
                    parsed = parsed.model_dump()
                    parsed["evidence"] = {key: value for key, value in parsed["evidence"].items() if value is not None}
                diagnostics = {}
                qualification, issues = ground(Qualification.model_validate(parsed), original, diagnostics)
                meta["evidence_rejections"] = diagnostics
                meta["status"] = "validated"
                attempts.append({**meta, "ms": round((perf_counter() - started) * 1000, 2)})
                return Extraction(qualification, attempts, True, issues)
            except (ValidationError, ValueError, TypeError, KeyError) as exc:
                meta.update(status="invalid_output", error=type(exc).__name__)
                meta.setdefault("failure_kind", "schema_validation" if isinstance(exc, ValidationError) else "invalid_payload")
            except Exception as exc:
                code = getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)
                code = code or {"GoogleRateLimitError": 429, "GoogleModelNotFoundError": 404}.get(type(exc).__name__)
                meta.update(status="provider_error", error=type(exc).__name__)
                if isinstance(code, int):
                    meta["http_status"] = code
            attempts.append({**meta, "ms": round((perf_counter() - started) * 1000, 2)})
            if meta.get("http_status") in {400, 401, 403, 404, 429}:
                break
        q = OfflineProvider().extract(original).qualification
        return Extraction(q, attempts, False, ["qualification_unavailable"])


class OfflineProvider:
    """Deterministic synthetic demo and reliability fixture, independent of evaluation labels."""

    patterns = {
        "service": (
            ("web", r"\b(?:website|web redesign|web design|landing page|sitio web|e-commerce|portal)\b"),
            ("automation", r"\b(?:automat\w*|workflow|rpa)\b"),
            ("crm", r"\b(?:crm|sales pipeline)\b"),
            ("analytics", r"\b(?:analytics|dashboard|reporting)\b"),
            ("other", r"\b(?:plumbing|catering|logo printing)\b"),
        ),
        "budget_state": (
            ("none", r"\b(?:no budget|zero budget|sin presupuesto|budget nahi)\b"),
            ("approved", r"\b(?:approved budget|budget (?:is )?approved|funds approved|presupuesto aprobado)\b"),
            ("tentative", r"\b(?:tentative budget|budget (?:is )?tentative|budget is around|estimated budget|budget range|budget roughly)\b"),
        ),
        "timeline": (
            ("within_month", r"\b(?:this month|within (?:a month|[1-4] weeks|30 days)|next week|this week|este mes|iss mahine)\b"),
            ("within_quarter", r"\b(?:this quarter|within (?:a quarter|[23] months|90 days)|next month)\b"),
            ("later", r"\b(?:next year|next quarter|maybe later|in [4-9] months|later this year)\b"),
            ("none", r"\b(?:no timeline|no deadline)\b"),
        ),
        "authority": (
            ("decision_maker", r"\b(?:i approve|i sign|i am the decision maker|i'm the owner|i own the business|yo apruebo|main approve)\b"),
            ("influencer", r"\b(?:my manager approves|finance signs|i recommend|i shortlist)\b"),
            ("none", r"\b(?:no authority|cannot approve|i have no approval)\b"),
        ),
        "intent": (
            ("support", r"\b(?:support ticket|fix my invoice|billing help)\b"),
            ("unrelated", r"\b(?:job application|looking for a job|wrong number|sell you|catering quote)\b"),
            ("research", r"\b(?:researching|just browsing|just curious|exploring|price research|comparing options)\b"),
            ("buy", r"\b(?:need|want to buy|want to hire|please quote|ready to buy|necesitamos|chahiye)\b"),
        ),
    }

    def extract(self, messages):
        started = perf_counter()
        text = "\n".join(messages)
        values = {}
        evidence = {}
        for key, candidates in self.patterns.items():
            for value, pattern in candidates:
                match = re.search(pattern, text, re.I)
                if match:
                    values[key], evidence[key] = value, match.group()
                    break
        need = re.search(r"(?i)\b(?:need|necesitamos|chahiye)\s+([^.!?;\n]{2,140})", text)
        if need:
            values["need"] = need[1].strip()
            evidence["need"] = need[0]
        amount = re.search(r"(USD|INR|EUR|GBP|[$₹€£])\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*([kKmM])?(?!\w)", text, re.I)
        if amount and values.get("budget_state") in {"approved", "tentative"}:
            from decimal import Decimal
            number = Decimal(amount[2].replace(",", "")) * {"k": 1000, "m": 1000000}.get((amount[3] or "").lower(), 1)
            if number <= 1000000000:
                values["budget"] = number
                values["currency"] = {"$": "USD", "₹": "INR", "€": "EUR", "£": "GBP"}.get(amount[1], amount[1].upper())
                evidence["budget"] = evidence["currency"] = amount[0]
        q, issues = ground(Qualification(**values, evidence=evidence), messages)
        return Extraction(q, [{"model": "offline-rules", "prompt": "rules-1", "attempt": 1,
                               "status": "validated", "ms": round((perf_counter() - started) * 1000, 2)}], True, issues)


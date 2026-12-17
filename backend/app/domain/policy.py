from backend.app.domain.events import Qualification

WEIGHTS = {"need": 30, "budget": 25, "timeline": 20, "authority": 15, "alignment": 10}
QUESTIONS = {
    "need": "What business problem would you like us to solve?",
    "service": "Which service are you looking for: websites, automation, CRM, or analytics?",
    "budget": "What budget range and currency have you set aside?",
    "timeline": "When are you hoping to start?",
    "authority": "Who will approve the project?",
}
OPTIONAL_EVIDENCE_ISSUES = {"ungrounded_company", "ungrounded_location", "ungrounded_name"}

TRANSITIONS = {
    "New": {"Qualifying", "Handed Over"},
    "Qualifying": {"Scored", "Handed Over"},
    "Scored": {"Qualifying", "Awaiting Clarification", "Handed Over", "Follow-up Sent", "Booking Pending", "Parked"},
    "Awaiting Clarification": {"Qualifying", "Scored", "Handed Over"},
    "Follow-up Sent": {"Qualifying", "Handed Over", "Closed"},
    "Booking Pending": {"Qualifying", "Booked", "Handed Over", "Parked"},
    "Booked": {"Handed Over", "Closed"},
    "Handed Over": {"Closed"},
    "Parked": {"Qualifying", "Handed Over", "Closed"},
    "Closed": set(),
    "Opted-out": set(),
}


def transition(lead, target: str):
    if target == lead.status:
        return
    if lead.status != "Opted-out" and (target == "Opted-out" or target in TRANSITIONS[lead.status]):
        lead.status = target
        return
    raise ValueError(f"Invalid lifecycle transition from {lead.status} to {target}")


def score(q: Qualification) -> dict:
    points = {
        "need": (30 if q.intent == "buy" else 15 if q.intent == "research" else 5) if q.need and q.intent not in {"support", "unrelated"} else 0,
        "budget": {"approved": 25 if q.budget is not None and q.budget > 0 and q.currency else 15,
                   "tentative": 12, "none": 0, "unknown": 0}[q.budget_state],
        "timeline": {"within_month": 20, "within_quarter": 13, "later": 5, "none": 0, "unknown": 0}[q.timeline],
        "authority": {"decision_maker": 15, "influencer": 7, "none": 0, "unknown": 0}[q.authority],
        "alignment": 10 if q.service in {"web", "automation", "crm", "analytics"} else 0,
    }
    total = sum(points.values())
    evidence = {signal: q.evidence.get(key) for signal, key in (
        ("need", "need"), ("budget", "budget_state"), ("timeline", "timeline"),
        ("authority", "authority"), ("alignment", "service"),
    )}
    band = "Hot" if total >= 75 else "Warm" if total >= 40 else "Cold"
    reason = ", ".join(f"{key} {value}/{WEIGHTS[key]}" for key, value in points.items())
    return {"total": total, "classification": band, "points": points, "reason": reason, "evidence": evidence}


def missing(q: Qualification) -> list[str]:
    return [
        key for key, unknown in (
            ("need", q.need is None), ("service", q.service is None),
            ("budget", q.budget_state == "unknown" or (q.budget_state == "approved" and (q.budget is None or q.currency is None))),
            ("timeline", q.timeline == "unknown"), ("authority", q.authority == "unknown"),
        ) if unknown
    ]


def confidence(q, valid, issues):
    keys = ("need", "service", "budget_state", "timeline", "authority")
    known = sum(bool(q.evidence.get(key)) for key in keys)
    base = .40 if valid else .10
    coverage = .12 * known
    blocking = [issue for issue in issues if issue not in OPTIONAL_EVIDENCE_ISSUES]
    penalty = min(.60, .15 * len(blocking))
    return {"value": round(max(0, min(1, base + coverage - penalty)), 2),
            "base": base, "coverage": round(coverage, 2), "penalty": round(penalty, 2),
            "grounded_signals": known, "issues": issues, "blocking_issues": blocking}


def choose_route(*, guard, conflict, valid, q, result, certainty, threshold, consent, timed_out, already_clarified):
    if guard == "opt_out":
        return "suppress", "consent_withdrawn"
    if guard or q.sensitive:
        return "review", guard or "sensitive_content"
    if conflict:
        return "review", "identity_conflict"
    if not valid:
        return "review", "qualification_unavailable"
    if certainty["blocking_issues"]:
        return "review", "unsupported_or_conflicting_evidence"
    band = result["classification"]
    if not consent:
        return ("review" if band != "Cold" else "park"), "channel_consent_required"
    if q.intent in {"support", "unrelated"}:
        return "park", "non_sales_intent"
    if timed_out:
        return ("review" if band != "Cold" else "park"), "clarification_timed_out"
    grounded_scope = q.need is not None and q.service in {"web", "automation", "crm", "analytics"}
    confident = certainty["value"] >= threshold
    if band == "Hot" and grounded_scope and q.intent == "buy" and confident and q.budget_state in {"approved", "tentative"}:
        return "offer_booking", "grounded_purchase_ready"
    if band == "Warm" and grounded_scope and q.intent in {"buy", "research"} and confident:
        return "follow_up", "grounded_need_for_follow_up"
    if missing(q) and not already_clarified and q.intent == "buy":
        return "clarify", "missing_purchase_information"
    if band != "Cold" or q.intent == "buy":
        return "review", "commercial_action_not_substantiated"
    if q.intent == "unknown" and not confident:
        return "review", "uncertain_intent"
    return "park", "no_actionable_purchase_signal"


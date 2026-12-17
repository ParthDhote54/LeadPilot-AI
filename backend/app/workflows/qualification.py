from time import perf_counter
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from backend.app.application.ports import Extraction
from backend.app.domain.events import Qualification, redact, safety
from backend.app.domain.policy import choose_route, confidence, missing, score
from backend.app.integrations.qualification import OfflineProvider, public_qualification


class WorkflowState(TypedDict, total=False):
    event: Any
    history: list[str]
    booking_command: bool
    guard: str | None
    extraction: Extraction
    context: dict
    result: dict
    certainty: dict
    missing: list[str]
    questions: list[str]
    route: str
    route_reason: str
    timeline: list[dict]


def build_graph(model, faults, threshold, callbacks):
    graph = StateGraph(WorkflowState)

    def node(name, handler):
        def run(state):
            start = perf_counter()
            update = handler(state)
            detail = update.pop("_detail", {})
            entry = {"node": name, "status": "completed", "latency_ms": round((perf_counter() - start) * 1000, 2), **detail}
            return {**update, "timeline": [*state.get("timeline", []), entry]}
        graph.add_node(name, run)

    def guard(state):
        event = state["event"]
        flag = safety(event.text, event.consent)
        return {"guard": flag, "_detail": {"flag": flag, "input": redact(event.text)}}

    def qualify(state):
        messages = [*state["history"], state["event"].text]
        fault = next((name for name in ("llm_timeout", "llm_malformed") if faults.take(name)), None)
        if fault:
            fallback = OfflineProvider().extract(messages).qualification
            result = Extraction(fallback, [{"model": "fault-simulator", "prompt": "fault-simulator",
                                            "attempt": 1, "status": fault}], False, ["qualification_unavailable"])
        else:
            result = model.extract(messages)
        return {"extraction": result, "_detail": {"attempts": result.attempts, "valid": result.valid,
                                                    "output": public_qualification(result.qualification)}}

    def extract_missing(state):
        q = state.get("extraction", Extraction(Qualification(), [], False, [])).qualification
        return {"missing": missing(q), "_detail": {"fields": missing(q)}}

    def questions(state):
        return {"questions": state["missing"][:2], "_detail": {"fields": state["missing"][:2]}}

    def assess(state):
        extraction = state.get("extraction") or Extraction(Qualification(), [], False, [])
        result = confidence(extraction.qualification, extraction.valid, extraction.issues)
        return {"certainty": result, "_detail": result}

    def scoring(state):
        result = score(state.get("extraction", Extraction(Qualification(), [], False, [])).qualification)
        detail = {**result, "evidence": {key: redact(value) if value else None for key, value in result["evidence"].items()}}
        return {"result": result, "_detail": detail}

    def routing(state):
        context = state["context"]
        extraction = state.get("extraction") or Extraction(Qualification(), [], False, [])
        if context.get("fixed_route"):
            route = context["fixed_route"]
            reason = context["fixed_reason"]
        else:
            route, reason = choose_route(guard=state["guard"], conflict=context["conflict"], valid=extraction.valid,
                                 q=extraction.qualification, result=state["result"], certainty=state["certainty"],
                                 threshold=threshold, consent=context["consent"], timed_out=False,
                                 already_clarified=context["already_clarified"])
        return {"route": route, "route_reason": reason,
                "_detail": {"route": route, "reason": reason, "confidence": state["certainty"], "policy": context}}

    node("safety_and_consent", guard)
    node("structured_extraction", qualify)
    node("missing_information", extract_missing)
    node("clarifying_questions", questions)
    node("crm_persistence", callbacks.crm)
    node("deterministic_scoring", scoring)
    node("confidence_assessment", assess)
    node("routing_policy", routing)
    node("action_creation", callbacks.apply)
    node("human_handover", callbacks.apply)
    node("audit_persistence", callbacks.audit)

    graph.add_edge(START, "safety_and_consent")
    graph.add_conditional_edges("safety_and_consent", lambda s: bool(s["guard"] or s["booking_command"]),
                                {True: "crm_persistence", False: "structured_extraction"})
    graph.add_edge("structured_extraction", "crm_persistence")
    graph.add_edge("crm_persistence", "deterministic_scoring")
    graph.add_edge("deterministic_scoring", "confidence_assessment")
    graph.add_edge("confidence_assessment", "missing_information")
    graph.add_edge("missing_information", "routing_policy")
    graph.add_conditional_edges("routing_policy", lambda s: s["route"],
                                {"clarify": "clarifying_questions", "review": "human_handover",
                                 **dict.fromkeys(("suppress", "park", "follow_up", "offer_booking",
                                                  "booking_reply", "ignored"), "action_creation")})
    graph.add_edge("clarifying_questions", "action_creation")
    graph.add_edge("action_creation", "audit_persistence")
    graph.add_edge("human_handover", "audit_persistence")
    graph.add_edge("audit_persistence", END)
    return graph.compile()


def invoke(graph, event, history, booking_command):
    with tracing_context(enabled=False):
        return graph.invoke({"event": event, "history": history, "booking_command": booking_command})

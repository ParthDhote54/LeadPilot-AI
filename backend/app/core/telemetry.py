from datetime import datetime, timezone
import logging
import os

from langsmith import Client

logger = logging.getLogger("leadpilot")
TOKEN_PRICES = {"gemini-3.1-flash-lite": (0.25, 1.50)}


def estimate_usd(model, usage):
    if not usage or model not in TOKEN_PRICES:
        return None
    input_rate, output_rate = TOKEN_PRICES[model]
    return (input_rate * usage.get("input_tokens", 0) + output_rate * usage.get("output_tokens", 0)) / 1_000_000


class WorkflowTrace:
    def __init__(self, enabled):
        key = os.getenv("LANGSMITH_API_KEY") if enabled else None
        self.client = Client(api_key=key, auto_batch_tracing=False, timeout_ms=2000) if key else None

    def publish(self, correlation, started_at, route, timeline):
        if self.client is None:
            return
        # Build an allowlisted projection. Never pass workflow state, model I/O, contact or notes.
        nodes = []
        for row in timeline:
            attempts = [{key: attempt.get(key) for key in ("model", "prompt", "attempt", "status", "ms", "http_status")}
                        for attempt in row.get("attempts", [])]
            nodes.append({"node": row["node"], "status": row["status"], "latency_ms": row["latency_ms"],
                          "attempts": attempts})
        try:
            self.client.create_run(name="LeadPilot qualification", inputs={"correlation_id": correlation},
                                   run_type="chain", start_time=started_at, end_time=datetime.now(timezone.utc),
                                   outputs={"route": route, "nodes": nodes}, project_name="leadpilot")
        except Exception as exc:
            logger.warning("trace_unavailable correlation=%s error_type=%s", correlation, type(exc).__name__)


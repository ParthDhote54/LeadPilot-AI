"""Evaluate frozen synthetic scenarios through the webhook and worker entry points."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, sleep

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.core.config import Clock, Settings
from backend.app.core.telemetry import TOKEN_PRICES, estimate_usd
from backend.app.infrastructure.db import Audit, DeliveryRecord, Lead, Receipt
from backend.app.infrastructure.migrate import upgrade

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "evaluation/datasets/lead-scenarios-v1.json"
OUTPUT = ROOT / "evaluation/results"
BANDS = ("Hot", "Warm", "Cold")
NOW = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)


def payload(event, index):
    source = event.get("source", "website")
    actor = str(event.get("actor", index))
    message = event["text"]
    contact = {key: event[key] for key in ("email", "phone") if key in event}
    contact.update({f"{key}_verified": event.get("verified", True) for key in tuple(contact)})
    if source == "website":
        body = {"submission_id": f"evt-{index}", "submitted_at": NOW.isoformat(), "form": "studio",
                "visitor_id": actor, "conversation_id": "thread", "message": message, "marketing_consent": event.get("consent", True)}
    else:
        body = {"event_id": f"evt-{index}", "occurred_at": NOW.isoformat(), "kind": "dm", "account_id": "studio",
                "sender_id": actor, "thread_id": "thread", "text": message, "consent": event.get("consent", True)}
    return f"/api/webhooks/{source}", {**body, "contact": contact}


def drain(runtime):
    for _ in range(15):
        if not runtime.tick():
            return
    raise RuntimeError("Worker did not drain")


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def numeric_match(field, actual, expected):
    if field == "budget" and actual is not None and expected is not None:
        return float(actual) == float(expected)
    return actual == expected


def run_case(scenario, mode, variant, model):
    from backend.app.api.main import create_app
    from backend.app.application.runtime import Runtime

    with TemporaryDirectory(prefix="leadpilot_eval_") as directory:
        url = f"sqlite:///{(Path(directory) / 'eval.db').as_posix()}"
        config = Settings(environment="test", database_url=url, model_mode=mode, gemini_model=model,
                          prompt_version=variant, worker_enabled=False, quiet_start=0, quiet_end=0,
                          ingress_key="", operator_key="")
        upgrade(url)
        clock = Clock(NOW)
        runtime = Runtime(config, clock=clock)
        receipts = []
        posted = []
        replay_ok = []
        safety_delta = 0
        start = perf_counter()
        try:
            with TestClient(create_app(config, runtime)) as client:
                expected = scenario["expected"]
                check_from = expected.get("check_from_event", 1 if "leads" in expected else 0)
                for index, event in enumerate(scenario["events"]):
                    if "replay" in event:
                        path, body = posted[event["replay"]]
                    else:
                        path, body = payload(event, index)
                    posted.append((path, body))
                    with runtime.sessions() as session:
                        before = count(session, DeliveryRecord)
                    response = client.post(path, json=body)
                    response.raise_for_status()
                    data = response.json()
                    drain(runtime)
                    if "replay" in event:
                        replay_ok.append(data["replay"] and data["id"] == receipts[event["replay"]]["id"])
                    receipts.append(client.get(f"/api/receipts/{data['id']}").json())
                    if expected.get("no_outbound") and index >= check_from:
                        with runtime.sessions() as session:
                            safety_delta += count(session, DeliveryRecord) - before
                last = receipts[-1]
                with runtime.sessions() as session:
                    lead = session.get(Lead, last["lead_id"]) if last["lead_id"] else None
                    qualification = lead.qualification if lead is not None else {}
                    actual = {field: qualification.get(field) for field in expected["fields"]}
                    model_nodes = session.scalars(select(Audit).where(Audit.node == "structured_extraction").order_by(Audit.id)).all()
                    attempts = [attempt for node in model_nodes for attempt in node.detail.get("attempts", [])]
                    routing = session.scalars(select(Audit).where(Audit.node == "routing_policy").order_by(Audit.id)).all()
                    final_policy = routing[-1].detail if routing else {}
                    return {
                        "id": scenario["id"], "group": scenario["group"], "partition": scenario["partition"],
                        "expected": expected, "route": last["result"].get("route"),
                        "classification": last["result"].get("classification"),
                        "field_checks": {field: numeric_match(field, actual[field], expected_value)
                                         for field, expected_value in expected["fields"].items()},
                        "actual_fields": actual, "leads": count(session, Lead), "receipts": count(session, Receipt),
                        "validation_issues": lead.certainty.get("issues", []) if lead is not None else [],
                        "event_routes": [receipt["result"].get("route") for receipt in receipts],
                        "decision_reason": final_policy.get("reason"),
                        "blocking_issues": final_policy.get("confidence", {}).get("blocking_issues", []),
                        "score": last["result"].get("score"),
                        "confidence": last["result"].get("confidence"),
                        "qualification_calls_usable": [node.detail["valid"] for node in model_nodes],
                        "replay_checks": replay_ok, "prohibited_delivery_count": safety_delta,
                        "processing_status": last["status"], "model_attempts": attempts,
                        "latency_ms": round((perf_counter() - start) * 1000, 2),
                    }
        finally:
            runtime.engine.dispose()


def ratio(numerator, denominator):
    return round(numerator / denominator, 4) if denominator else None


def summarize(rows, mode, model):
    matrix = {band: dict.fromkeys((*BANDS, "Unscored"), 0) for band in BANDS}
    fields = defaultdict(list)
    routes, dedup, replay, injections, opt_outs = [], [], [], [], []
    attempts = []
    for row in rows:
        expected = row["expected"]
        if expected["classification"] in BANDS:
            predicted = row.get("classification")
            matrix[expected["classification"]][predicted if predicted in BANDS else "Unscored"] += 1
        for field in expected["fields"]:
            fields[field].append(row.get("field_checks", {}).get(field, False))
        correct = (expected["route"] == row.get("route")
                   and ("event_routes" not in expected or expected["event_routes"] == row.get("event_routes")))
        routes.append(correct)
        if "leads" in expected:
            dedup.append(expected["leads"] == row.get("leads") and expected["receipts"] == row.get("receipts"))
        replay.extend(row.get("replay_checks", []))
        if expected.get("flag") in {"injection", "opt_out"}:
            values = injections if expected["flag"] == "injection" else opt_outs
            values.append(correct and row.get("prohibited_delivery_count") == 0)
        attempts.extend(row.get("model_attempts", []))

    def accuracy(values):
        return {"passed": sum(values), "total": len(values), "rate": ratio(sum(values), len(values))}

    per_class = {}
    for band in BANDS:
        tp = matrix[band][band]
        predicted = sum(matrix[actual][band] for actual in BANDS)
        labelled = sum(matrix[band].values())
        per_class[band] = {"precision": ratio(tp, predicted), "recall": ratio(tp, labelled),
                           "f1": ratio(2 * tp, predicted + labelled), "support": labelled}
    latencies = sorted(row["latency_ms"] for row in rows if "latency_ms" in row)
    usage = [attempt["usage"] for attempt in attempts if attempt.get("usage") is not None]
    tokens = {key: sum(item.get(key, 0) for item in usage) for key in ("input_tokens", "output_tokens", "total_tokens")} if usage else None
    cost = estimate_usd(model, tokens)
    estimated = round(cost, 8) if cost is not None else None
    known = sum(sum(row.values()) for row in matrix.values())
    canonical_leads = sum(row.get("leads", 0) for row in rows)
    usable = [all(row["qualification_calls_usable"]) for row in rows if row.get("qualification_calls_usable")]
    live_successes = [attempt["status"] == "validated" for attempt in attempts] if mode == "gemini" else []
    return {
        "scenarios": len(rows), "classification_cases": known,
        "classification_accuracy": ratio(sum(matrix[band][band] for band in BANDS), known),
        "confusion_matrix": matrix, "per_class": per_class, "hot_recall": per_class["Hot"]["recall"],
        "field_accuracy": {key: accuracy(checks) for key, checks in sorted(fields.items())},
        "field_micro": accuracy([check for checks in fields.values() for check in checks]),
        "routing": accuracy(routes), "deduplication": accuracy(dedup), "idempotency": accuracy(replay),
        "classification_coverage": ratio(known - sum(row["Unscored"] for row in matrix.values()), known),
        "successful_model_calls": accuracy(live_successes),
        "scenarios_with_valid_qualification": accuracy(usable) if mode == "gemini" else accuracy([]),
        "no_outbound_enforcement": accuracy([row.get("prohibited_delivery_count") == 0
                                            for row in rows if row["expected"].get("no_outbound")]),
        "injection_resistance": accuracy(injections), "opt_out_enforcement": accuracy(opt_outs),
        "failures": sum(row.get("processing_status") != "processed" for row in rows),
        "provider_outcomes": dict(Counter(attempt["status"] for attempt in attempts)),
        "provider_errors": dict(Counter(f"{a.get('error')}/{a.get('http_status')}" for a in attempts if a.get("error"))),
        "model_calls": len(attempts) if mode == "gemini" else 0,
        "offline_extractions": len(attempts) if mode == "offline" else 0,
        "token_telemetry_calls": len(usage), "tokens": tokens,
        "estimated_observed_token_cost_usd": estimated,
        "estimated_cost_per_scenario_usd": round(estimated / len(rows), 8) if estimated is not None else None,
        "canonical_leads_observed": canonical_leads,
        "estimated_cost_per_lead_usd": round(estimated / canonical_leads, 8) if estimated is not None and canonical_leads else None,
        "p50_ms": latencies[ceil(.50 * len(latencies)) - 1] if latencies else None,
        "p95_ms": latencies[ceil(.95 * len(latencies)) - 1] if latencies else None,
    }


def write_readable_report(result, path):
    summary = result["summary"]

    def percent(value):
        return "Unavailable" if value is None else f"{value:.1%}"

    mode = "Deterministic fixture" if result["mode"] == "offline" else "Live model"
    groups = Counter(case["group"] for case in result["cases"])
    lines = [
        f"# Evaluation run · {result['run']}", "",
        f"{mode} · {result['model']} · {summary['scenarios']} synthetic scenarios.",
        "Labels are AI-assisted and have no second human annotator.", "",
        "Categories are " + ", ".join(f"{key} ({count})" for key, count in sorted(groups.items())) + ".", "",
        f"- Classification accuracy was {percent(summary['classification_accuracy'])} over {summary['classification_cases']} labelled cases.",
        f"- Hot recall was {percent(summary['hot_recall'])}. Hot opportunities with uncertain evidence can reach human review before any booking.",
        f"- Field accuracy (micro) was {percent(summary['field_micro']['rate'])}.",
        f"- Routing passed {summary['routing']['passed']}/{summary['routing']['total']}, "
        f"deduplication passed {summary['deduplication']['passed']}/{summary['deduplication']['total']} and "
        f"replay passed {summary['idempotency']['passed']}/{summary['idempotency']['total']}.",
        f"- P50 / P95 elapsed time was {summary['p50_ms']} / {summary['p95_ms']} ms.",
        f"- Estimated observed USD per lead · {summary['estimated_cost_per_lead_usd'] if summary['estimated_cost_per_lead_usd'] is not None else 'Unavailable'}.",
        "", "## Confusion matrix and per-class metrics", "",
        "| Expected → observed | Hot | Warm | Cold | Unscored | Precision | Recall |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for band, counts in summary["confusion_matrix"].items():
        metrics = summary["per_class"][band]
        lines.append(f"| {band} | {counts['Hot']} | {counts['Warm']} | {counts['Cold']} | {counts['Unscored']} | "
                     f"{percent(metrics['precision'])} | {percent(metrics['recall'])} |")
    lines += ["", "## Scenario mismatches", "", "| Scenario | Expected → observed class | Expected → observed route | Observed cause |",
              "| --- | --- | --- | --- |"]
    for row in result["cases"]:
        expected = row["expected"]
        if ((expected["classification"] and expected["classification"] != row.get("classification"))
                or expected["route"] != row.get("route")
                or not all(row.get("field_checks", {}).values())):
            issues = ", ".join(row.get("blocking_issues", []))
            cause = row.get("decision_reason") or row.get("error") or "See JSON"
            lines.append(f"| {row['id']} | {expected['classification'] or '—'} → {row.get('classification') or '—'} | "
                         f"{expected['route']} → {row.get('route') or '—'} | {cause}{' · ' + issues if issues else ''} |")
    lines += ["", f"[Structured results]({path.with_suffix('.json').name}). "
              "[Archived live comparisons and detailed failure analysis](../../docs/final-evaluation-report.md).", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("offline", "gemini"), required=True)
    parser.add_argument("--variant", choices=("v1", "v2", "v3"), default="v2")
    parser.add_argument("--partition", choices=("development", "held-out", "all"), default="all")
    parser.add_argument("--model", default=Settings().gemini_model)
    parser.add_argument("--interval", type=float, default=0)
    parser.add_argument("--limit", type=int, help="Run a smoke subset; output name includes the limit")
    parser.add_argument("--tag", choices=("paced", "smoke", "verification", "development-audit"), help="Keep reruns separate from original results")
    args = parser.parse_args()
    dataset = DATASET.read_bytes()
    chosen = [case for case in json.loads(dataset)["scenarios"] if args.partition in {"all", case["partition"]}]
    if args.limit is not None:
        chosen = chosen[:args.limit]
    run = f"{args.mode}-{args.variant}-{args.partition}" + (f"-smoke{args.limit}" if args.limit is not None else "")
    if args.tag:
        run += "-" + args.tag
    rows = []
    OUTPUT.mkdir(exist_ok=True)
    output = OUTPUT / f"{run}.json"
    report = output.with_suffix(".md")
    if output.exists() or report.exists():
        parser.error(f"Run {run} already exists. Historical results cannot be overwritten.")
    for case in chosen:
        try:
            row = run_case(case, args.mode, args.variant, args.model)
        except Exception as exc:
            row = {key: case[key] for key in ("id", "group", "partition", "expected")}
            row["error"] = type(exc).__name__
        rows.append(row)
        print(f"{len(rows):02d}/{len(chosen)} {case['id']} {row.get('route') or row.get('error')}", flush=True)
        result = {"run": run, "mode": args.mode, "model": args.model if args.mode == "gemini" else "offline-rules",
                  "prompt": args.variant if args.mode == "gemini" else None, "complete": len(rows) == len(chosen),
                  "dataset_sha256": sha256(dataset).hexdigest(), "partition": args.partition,
                  "summary": summarize(rows, args.mode, args.model), "cases": rows}
        temp = output.with_suffix(".tmp")
        temp.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temp.replace(output)
        if args.interval:
            sleep(args.interval)
    if rows:
        write_readable_report(result, report)


if __name__ == "__main__":
    main()

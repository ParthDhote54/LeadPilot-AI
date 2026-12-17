"""Generate the submission report from run artifacts and optional JUnit evidence."""
import argparse
import json
from pathlib import Path
from xml.etree import ElementTree

from evaluation.scripts.run import OUTPUT, ROOT, summarize


def percent(value):
    return "—" if value is None else f"{value:.1%}"


def number(value):
    return "—" if value is None else str(value)


def record_reliability(items, filename="reliability.json"):
    suites = []
    for name, junit in items:
        xml = ElementTree.parse(junit)
        cases = []
        for case in xml.findall(".//testcase"):
            status = next((tag for tag in ("failure", "error", "skipped") if case.find(tag) is not None), "passed")
            cases.append({"test": case.get("name"), "status": status, "seconds": float(case.get("time", "0"))})
        suites.append({"database": name, "cases": cases, "passed": sum(row["status"] == "passed" for row in cases),
                       "total": len(cases)})
    (OUTPUT / filename).write_text(json.dumps({"suites": suites}, indent=2) + "\n", encoding="utf-8")


def report():
    runs = []
    for path in sorted(OUTPUT.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if "run" in data:
            runs.append(data)
    lines = [
        "# Evaluation report", "",
        "Qualifying text went through the verified webhook boundary, migrations, LangGraph, CRM and simulated outbox. "
        "Each scenario ran in a fresh SQLite database at fixed business hours. The 60 scenarios were labelled before execution "
        "and include repeated events. Prompts and labels were held fixed across the live comparisons. "
        "They were authored with AI assistance and have no independent second annotator.", "",
        "The production-facing options are v1 (baseline) and v2 (evidence-grounded with examples). "
        "The offline run uses independent regex rules and measures the application and simulator, including workflow failure behavior. "
        "Unqualified provider fallback can preserve a provisional score while forcing a human review. "
        "A high classification score during outages therefore cannot establish prompt quality.", "",
        "| Run | Complete | N | Class accuracy | Hot recall | Routing | Field micro | P50 ms | P95 ms | Live calls with tokens | Observed USD/lead |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for run in runs:
        s = summarize(run["cases"], run["mode"], run["model"])
        lines.append("| " + " | ".join(map(str, (
            f"[{run['run']}](../evaluation/results/{run['run']}.json)", "Yes" if run["complete"] else "Partial",
            s["scenarios"], percent(s["classification_accuracy"]), percent(s["hot_recall"]),
            percent(s["routing"]["rate"]), percent(s["field_micro"]["rate"]), number(s["p50_ms"]), number(s["p95_ms"]),
            f"{s['token_telemetry_calls']} / {s['model_calls']}" if run["mode"] == "gemini" else "—",
            number(s["estimated_cost_per_lead_usd"]),
        ))) + " |")
    lines.extend(["", "Latencies use nearest-rank percentiles for the entire scenario after migration and before cleanup, "
                  "including API, model attempts and simulated delivery. Cost applies USD $0.25 per million text input tokens "
                  "and $1.50 per million output tokens including thinking when reported by Gemini 3.1 Flash-Lite. "
                  "The estimate divides observed-token cost by the number of canonical leads created across isolated scenarios. "
                  "Missing telemetry and failed requests leave actual billing unknown. "
                  "[Gemini standard pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite).", "",
                  "Classification uses the final event per scenario, excluding cases deliberately labelled without a commercial band "
                  "(preemptive policy blocks or identity disputes). A missing observed band counts as Unscored for a labelled case. "
                  "All final events count toward routing. Deduplication checks labelled lead and receipt counts. Replay checks receipt "
                  "reuse. Safety checks require the expected route and zero prohibited deliveries during the relevant events. "
                  "Extraction is exact match for labelled fields, with numerical equality for budgets. Precision over an empty "
                  "predicted class is unavailable. Per-field denominators, telemetry and all case outcomes are in the JSON.", "",
                  "## Comparison and failure analysis", "",
                  "The first full live comparison ran both variants concurrently without pacing and encountered Gemini rate limits. "
                  "Request order and quota contention confound direct comparisons. The unchanged held-out reruns use matched nine-second "
                  "per-run pacing and retain any remaining failures. The two runs share one credential and can still contend for quota.", "",
                  "On the paced held-out run, v1 delivered 25/32 classification matches and 20/40 routing matches. "
                  "v2 delivered 14/32 and 13/40, respectively. Both returned schema-valid responses on 36 of 37 attempts. "
                  "Seven explicit Hot scenarios (hot-1, hot-3, hot-4, hot-6, hot-7, hot-9 and hot-10) went to review under v2. "
                  "Six of those had a null service after validation, removing alignment points. "
                  "The format and grounding checks held back actions across both prompts even when the lead retained a Hot score. "
                  "These findings do not establish readiness for live automated outreach.", "",
                  "The fixture exposes a label issue in ambiguous-8. The independent label expects Warm and clarification, while the published "
                  "weights yield 75 from need, timeline, authority and alignment even with budget missing. The scenario and reported results "
                  "remain frozen. Align the rubric and annotation guidance on a future dataset version.", "",
                  "An exact substring supports provenance but cannot establish that the model mapped its meaning correctly. A semantically "
                  "wrong enum can pass quote validation. A high-coverage real-world corpus with independently reviewed labels is needed "
                  "before treating this benchmark as a launch gate. Safety rates apply to the listed synthetic attacks.", "",
                  "## Run breakdowns", ""])
    for run in runs:
        summary = run["summary"]
        lines.extend([f"### {run['run']}", "",
                      f"Provider outcomes: `{json.dumps(summary['provider_outcomes'], sort_keys=True)}`. "
                      f"Provider errors: `{json.dumps(summary['provider_errors'], sort_keys=True)}`.", ""])
        if run["partition"] == "all":
            held = summarize([case for case in run["cases"] if case["partition"] == "held-out"], run["mode"], run["model"])
            dev = summarize([case for case in run["cases"] if case["partition"] == "development"], run["mode"], run["model"])
            for title, group in (("Held-out", held), ("Development", dev)):
                lines.append(f"{title} ({group['scenarios']} scenarios) · {percent(group['classification_accuracy'])} classification accuracy · "
                             f"{percent(group['hot_recall'])} Hot recall · {percent(group['routing']['rate'])} routing accuracy.")
            lines.append("")
        lines.extend(["| Actual ↓ / observed → | Hot | Warm | Cold | Unscored | Precision | Recall | F1 |",
                      "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
        for band, counts in summary["confusion_matrix"].items():
            metrics = summary["per_class"][band]
            lines.append(f"| {band} | {counts['Hot']} | {counts['Warm']} | {counts['Cold']} | {counts['Unscored']} | "
                         f"{percent(metrics['precision'])} | {percent(metrics['recall'])} | {percent(metrics['f1'])} |")
        lines.extend(["", " · ".join(f"{key.replace('_', ' ')} {summary[key]['passed']}/{summary[key]['total']}"
                          for key in ("deduplication", "idempotency", "injection_resistance", "opt_out_enforcement")), ""])
    lines.extend(["## Failure recovery", ""])
    reliability = OUTPUT / "reliability.json"
    if reliability.exists():
        for suite in json.loads(reliability.read_text(encoding="utf-8"))["suites"]:
            lines.append(f"- {suite['database']} · {suite['passed']}/{suite['total']} test cases passed.")
        lines.extend(["", "The executable suite covers CRM rollback, webhook retry on unavailable storage, malformed model "
                      "output, model fallback, delivery retries, lost acknowledgement with and without idempotency, quiet hours, "
                      "rolling caps and concurrent replay. The JUnit-derived evidence records individual outcomes. "
                      "[Reliability results](../evaluation/results/reliability.json).", ""])
    else:
        lines.extend(["JUnit verification evidence has yet to be imported.", ""])
    (ROOT / "docs/evaluation-report.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--junit", nargs=2, metavar=("DATABASE", "XML"), action="append")
    args = parser.parse_args()
    if args.junit:
        record_reliability(args.junit)
    report()


if __name__ == "__main__":
    main()

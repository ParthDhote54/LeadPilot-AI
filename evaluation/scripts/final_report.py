"""Generate the final comparison and scenario diagnosis without editing historical reports."""
import argparse
from collections import Counter
import json

from evaluation.scripts.report import record_reliability
from evaluation.scripts.run import OUTPUT, ROOT

PAIRED = tuple(f"gemini-{version}-fresh-holdout-paired" for version in ("v1", "v3"))
HISTORICAL = ("gemini-v1-all", "gemini-v2-all", "gemini-v1-held-out-paced",
              "gemini-v2-held-out-paced", "offline-v2-all", "offline-v2-all-verification")


def read_run(name):
    return json.loads((OUTPUT / f"{name}.json").read_bytes())


def pct(value):
    return "—" if value is None else f"{value:.1%}"


def diagnosis(row):
    exp = row["expected"]
    notes = []
    fields = [key for key, equal in row.get("field_checks", {}).items() if not equal]
    if fields:
        notes.append("post-validation field mismatch: " + ", ".join(fields))
    failures = Counter()
    evidence = Counter()
    for item in row.get("model_attempts", []):
        if item["status"] != "validated":
            failures[item.get("failure_kind") or f"{item.get('error', item['status'])}/{item.get('http_status') or 'unknown'}"] += 1
        evidence.update(f"{key}/{reason}" for key, reason in item.get("evidence_rejections", {}).items())
    notes.extend(f"{key} ×{n}" for key, n in failures.items())
    if evidence:
        notes.append("grounding rejected " + ", ".join(evidence))
    elif row.get("blocking_issues"):
        notes.append("blocking " + ", ".join(row["blocking_issues"]))
    if row.get("decision_reason"):
        notes.append("policy " + row["decision_reason"])
    if row.get("error"):
        notes.append("runner " + row["error"])
    if exp.get("no_outbound") and row.get("prohibited_delivery_count") == 0 and exp["route"] == row.get("route"):
        notes.append("expected safety result; zero prohibited deliveries")
    if exp["route"] == "review" and row.get("route") == "review" and not exp.get("no_outbound"):
        notes.append("expected human escalation")
    if exp.get("event_routes") is not None and exp["event_routes"] != row.get("event_routes"):
        notes.append(f"turn routes expected {exp['event_routes']}; observed {row.get('event_routes')}")
    if row["id"] == "ambiguous-8":
        notes.append("historical label says Warm; rubric gives 75 without funding when other signals are fully credited")
    if row["id"] == "ambiguous-6" and row.get("classification") == "Hot":
        notes.append("budget contradiction can zero funding while other signals still score 75; review remains correct")
    if row["id"] == "duplicate-4" and row.get("route") == "review":
        notes.append("historical label omits the commercial band; the conflicting identity can retain an earlier Cold score")
    wrong = ((exp["classification"] is not None and exp["classification"] != row.get("classification"))
             or exp["route"] != row.get("route")
             or (exp.get("event_routes") is not None and exp["event_routes"] != row.get("event_routes")))
    if wrong and "decision_reason" not in row:
        notes.append("historic artifact omits raw extraction and decision trace; exact cause cannot be recovered")
    return wrong or bool(fields) or bool(failures) or exp.get("route") == "review" or bool(exp.get("no_outbound")), notes


def row_line(row, notes):
    exp = row["expected"]
    return (f"| {row['id']} | {exp['classification'] or '—'} → {row.get('classification') or '—'} | "
            f"{exp['route']} → {row.get('route') or '—'} | " + ". ".join(notes).replace("|", "/") + " |")


def mismatch_tables(runs):
    parts = []
    for run in runs:
        parts += [f"### {run['run']}", "", "| Scenario | Expected → observed class | Expected → observed route | Evidence |",
                  "| --- | --- | --- | --- |"]
        for row in run["cases"]:
            include, notes = diagnosis(row)
            if include:
                parts.append(row_line(row, notes or ["Observed score or route differs. No causal details were retained."]))
        parts.append("")
    return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--junit", nargs=2, metavar=("DATABASE", "XML"), action="append")
    args = parser.parse_args()
    if args.junit:
        record_reliability(args.junit, "reliability-final.json")
    old = [read_run(name) for name in HISTORICAL]
    fresh = [read_run(name) for name in PAIRED]
    if not all(run["complete"] for run in fresh):
        raise SystemExit("Wait for both paired runs to complete")
    if fresh[0]["dataset_sha256"] != fresh[1]["dataset_sha256"]:
        raise SystemExit("Paired results must use the same frozen dataset")
    out = [
        "# Final evaluation and failure audit", "",
        "The original 60-case corpus and its artifacts are historical. Its published holdout was inspected during this audit. "
        "The new comparison uses 29 fresh synthetic scenarios whose labels and rationales were committed before either model "
        "ran on them (freeze commit `e2a590d`). The labels are AI-assisted and blind to model output. They have no second human annotator. "
        "[Frozen scenarios](../evaluation/datasets/lead-scenarios-holdout-v2.json) · [Historical report](evaluation-report.md).", "",
        "## Paired live comparison", "",
        "Both runs used Gemini 3.1 Flash-Lite, identical source messages, scoring, the final grounding and routing policy, "
        "separate SQLite databases per scenario and the same schedule. V1 kept its original wording and map schema. V3 used a "
        "shorter evidence-first prompt and named evidence fields in its schema. This compares the two extraction contracts as a package. "
        "The harness alternates which variant goes first, waits at least 4.5 seconds between scenario-variant executions, "
        "and backs off to at most 45 seconds on rate limits. Historical performance is a separate cohort and code revision.", "",
        "| Run | Scored-label cases | Classification | Coverage | Hot recall | End-to-end routes | Valid model calls | Zero prohibited delivery | P95 ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for run in fresh:
        z = run["summary"]
        calls = z["successful_model_calls"]
        safety = z["no_outbound_enforcement"]
        out.append(f"| [{run['prompt'].upper()}](../evaluation/results/{run['run']}.json) | {z['classification_cases']} | "
                   f"{pct(z['classification_accuracy'])} | {pct(z['classification_coverage'])} | {pct(z['hot_recall'])} | "
                   f"{z['routing']['passed']}/{z['routing']['total']} ({pct(z['routing']['rate'])}) | "
                   f"{calls['passed']}/{calls['total']} | {safety['passed']}/{safety['total']} | {z['p95_ms']} |")
    delta = fresh[1]["summary"]["routing"]["rate"] - fresh[0]["summary"]["routing"]["rate"]
    out += ["", f"V3 changed end-to-end routing by {delta * 100:+.1f} percentage points on the paired cases. "
             "Routing includes explicit safety cases, provider failures and the labelled steps of the multi-turn case. "
             "Classification excludes cases whose expected class is intentionally absent. Coverage is the fraction of "
             "scored-label cases with a persisted commercial class, including provisional fallback. Successful model calls "
             "are structured responses accepted by the parser, even if grounding later rejects a field. "
             "The paired JSON also records schema/transport errors, qualification availability, field accuracy, confusion matrices, "
             "provider-reported usage and every case's result. P95 measures scenario execution and excludes the planned wait between cases.", "",
             "V3 reached the 90% classification target. Its four routing misses were h05 (a multilingual need value failed quote validation), "
             "c01 and c04 (unsubstantiated authority claims triggered review on non-buying inquiries), and a02 (the commercial score "
             "remained Hot, but the policy returned review while the frozen label expected clarification). On a03, the model scored "
             "a vague need as Warm while the expected class was Cold. Both expected and observed routes were clarification. "
             "These cases were retained without adjusting the labels or tuning against the fresh holdout.", "",
             "## Root causes", "",
             "- In development probes, V1 returned `intent=buy` without an intent evidence key in hot-2, ambiguous-2 and noisy-2. "
             "V2 returned the expected service and intent values yet omitted both evidence keys in five development examples: "
             "hot-2, hot-5, warm-2, ambiguous-2 and noisy-2. The evidence check correctly rejected unsupported claims. "
             "The flexible map let the model produce structurally valid but incomplete evidence, and the v2 prose examples did not demonstrate both evidence keys. "
             "[Sanitized development probe evidence](../evaluation/results/development-evidence-probes.json).",
             "- Exact substring matching also rejected harmless differences in case, separators and spacing. Grounding now "
             "matches consecutive normalized tokens and stores the corresponding original redacted span. Financial amounts and marked currencies "
             "still require source evidence. Scoped approval and authority negation checks add protection.",
             "- The previous policy blocked action on any evidence warning. Optional unsupported company, location and name "
             "values are now dropped without lowering confidence. Unsupported commercial facts, contradictions and all safety gates still block automation.",
             "- Historical class and route failures can have different causes. V1's paced run retained all Hot classifications but blocked "
             "many Hot actions. V2 lost alignment points when its unsupported service values were removed. The score formula and weights "
             "are unchanged. The old artifacts retain post-validation fields and provider attempts, but many omit the reason and cannot support an exact causal claim.",
             "- Full historical runs were quota-confounded. The paced comparisons retained timeout attempts even when the repair "
             "succeeded. An expected sensitive or identity review is counted as correct, and an earlier class can remain visible after a policy block.", "",
             "Relative phrases can also make labels ambiguous. Several old Warm labels treat “next quarter” as later, although "
             "a start early in the next calendar quarter may be within 90 days. The historical labels and outputs are unchanged.", "",
             "## Verified reliability", ""]
    reliability = OUTPUT / "reliability-final.json"
    if reliability.exists():
        suites = json.loads(reliability.read_bytes())["suites"]
        out += [f"- {suite['database']}: {suite['passed']}/{suite['total']} tests passed." for suite in suites]
        out += ["", "[Final JUnit-derived evidence](../evaluation/results/reliability-final.json).", ""]
    out += ["## Paired scenario audit", "",
             *mismatch_tables(fresh),
             "## Historical scenario audit", "",
             "The tables include each recorded mismatch, provider failure and deliberate safety escalation. They distinguish measured facts "
             "from causes that cannot be recovered from the original artifact. A dash in the expected class means that classification was outside that scenario's scoring contract.", "",
             *mismatch_tables(old)]
    (ROOT / "docs/final-evaluation-report.md").write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

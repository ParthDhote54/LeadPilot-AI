"""Run a serialized, alternating comparison on the separately frozen holdout."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from time import sleep

from evaluation.scripts.run import OUTPUT, ROOT, run_case, summarize

HOLDOUT = ROOT / "evaluation/datasets/lead-scenarios-holdout-v2.json"
FROZEN_SHA256 = "eafda117e9e566ad0c5951b8c29cbe057248e24ff118ccc150803feb09d6668d"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="gemini-3.1-flash-lite")
    parser.add_argument("--interval", type=float, default=4.5)
    parser.add_argument("--tag", help="Optional separate artifact suffix for a reproduction run")
    args = parser.parse_args()
    if args.interval < 4 or args.interval > 60:
        parser.error("Use a bounded interval of 4–60 seconds")
    if args.tag and not re.fullmatch(r"[a-z0-9-]{1,30}", args.tag):
        parser.error("Use a short tag consisting of lowercase letters, digits and hyphens")
    blob = HOLDOUT.read_bytes()
    if sha256(blob).hexdigest() != FROZEN_SHA256:
        parser.error("Holdout digest differs from the committed label freeze")
    cases = json.loads(blob)["scenarios"]
    variants = ("v1", "v3")
    suffix = f"-{args.tag}" if args.tag else ""
    outputs = {version: OUTPUT / f"gemini-{version}-fresh-holdout-paired{suffix}.json" for version in variants}
    if existing := [path.name for path in outputs.values() if path.exists()]:
        parser.error(f"Preserve the existing run before any repeat: {', '.join(existing)}")
    results = {version: [] for version in variants}
    started = datetime.now(timezone.utc).isoformat()
    delay = args.interval
    for index, case in enumerate(cases):
        order = variants if index % 2 == 0 else tuple(reversed(variants))
        for version in order:
            try:
                row = run_case(case, "gemini", version, args.model)
            except Exception as exc:
                row = {key: case[key] for key in ("id", "group", "partition", "expected")}
                row["error"] = type(exc).__name__
            rows = results[version]
            rows.append(row)
            delay = min(45, max(12, delay * 2)) if any(
                attempt.get("http_status") == 429 for attempt in row.get("model_attempts", [])
            ) else max(args.interval, delay / 2)
            output = outputs[version]
            artifact = {"run": output.stem, "mode": "gemini", "model": args.model, "prompt": version,
                        "dataset": HOLDOUT.name, "dataset_sha256": FROZEN_SHA256, "partition": "held-out",
                        "started_at": started, "complete": len(rows) == len(cases),
                        "protocol": {"schedule": "serialize and alternate variant order each scenario",
                                     "min_interval_seconds": args.interval, "max_rate_limit_backoff_seconds": 45,
                                     "policy": "shared final qualification, consent and routing rules",
                                     "historical_v1_prompt_unchanged": True},
                        "summary": summarize(rows, "gemini", args.model), "cases": rows}
            temporary = output.with_suffix(".tmp")
            temporary.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            temporary.replace(output)
            print(f"{index+1:02d}/{len(cases)} {version} {row['id']} {row.get('route') or row.get('error')} {row.get('decision_reason','')}", flush=True)
            if index < len(cases) - 1 or version == order[0]:
                sleep(delay)


if __name__ == "__main__":
    main()

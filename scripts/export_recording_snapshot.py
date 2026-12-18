"""Capture anonymous synthetic demo reads into a Pages recording artifact."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re

import httpx

from scripts.verify_artifacts import KEY_PATTERNS


def capture(api_origin: str):
    with httpx.Client(base_url=api_origin, timeout=40) as client:
        def read(path):
            return client.get("/api" + path).raise_for_status().json()

        metrics = read("/metrics")
        leads = read("/leads")
        if not metrics.get("public_demo") or metrics["model"] != "offline-rules" or not leads:
            raise ValueError("Recording export requires a populated public synthetic demo.")
        if any(lead["contacts"].get("phone") or
               not lead["contacts"].get("email", "").endswith("@example.com") for lead in leads):
            raise ValueError("Recording export requires reserved synthetic contact addresses.")

        paths = ["/queue", "/reviews", "/evaluation", *("/leads/" + lead["id"] for lead in leads)]
        with ThreadPoolExecutor(max_workers=3) as pool:
            responses = dict(zip(paths, pool.map(read, paths), strict=True))
        responses.update({"/metrics": metrics, "/leads": leads})

    return {"captured_at": datetime.now(timezone.utc).isoformat(), "responses": responses}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api_origin")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    snapshot = capture(args.api_origin)
    content = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode()
    if KEY_PATTERNS.search(content) or re.search(rb"postgres(?:ql)?(?:\+psycopg)?://", content):
        raise ValueError("A credential-like pattern matched the recording artifact.")
    args.output.write_bytes(content)
    print(f"Captured {len(snapshot['responses'])} public synthetic responses.")


if __name__ == "__main__":
    main()

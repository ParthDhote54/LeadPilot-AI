"""Verify an isolated LeadPilot public demo API and optionally exercise both webhooks."""
import argparse
from datetime import datetime, timezone
import json
import os
import time
from uuid import uuid4

import httpx


def exercise_webhooks(client):
    ingress = {"X-Webhook-Key": os.environ["LEADPILOT_INGRESS_KEY"]}
    operator = {"X-Operator-Key": os.environ["LEADPILOT_OPERATOR_KEY"]}
    marker = "verification-" + uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    contact = {"email": marker + "@example.com", "email_verified": True}
    text = "Just browsing website examples. No budget. No timeline. I cannot approve."
    website = {"submission_id": marker, "submitted_at": now, "form": "release-verification", "visitor_id": marker,
               "conversation_id": "website", "message": text, "contact": contact, "marketing_consent": True}
    instagram = {"event_id": marker, "occurred_at": now, "kind": "dm", "account_id": "release-verification",
                 "sender_id": "ig-" + marker, "thread_id": "instagram", "text": text, "contact": contact, "consent": True}

    path = "/api/webhooks/website"
    assert client.post(path, json=website).status_code == 401
    capture = client.post(path, json=website, headers=ingress)
    assert capture.status_code == 202
    dm = client.post("/api/webhooks/instagram", json=instagram, headers=ingress)
    assert dm.status_code == 202 and dm.json()["id"] != capture.json()["id"]
    receipt_paths = ["/api/receipts/" + response.json()["id"] for response in (capture, dm)]
    for _ in range(35):
        receipts = [client.get(path, headers=operator).raise_for_status().json() for path in receipt_paths]
        if all(receipt["status"] == "processed" for receipt in receipts):
            break
        time.sleep(2)
    else:
        raise RuntimeError("Both synthetic receipts should process within the smoke-test window")
    lead_id = receipts[0]["lead_id"]
    assert lead_id and receipts[1]["lead_id"] == lead_id
    replay = client.post(path, json=website, headers=ingress)
    assert replay.status_code == 200 and replay.json()["replay"] and replay.json()["id"] == capture.json()["id"]
    lead = client.get("/api/leads/" + lead_id).raise_for_status().json()
    assert lead["status"] == "Parked" and not lead["actions"]
    assert {source["source"] for source in lead["sources"]} == {"website", "instagram"}
    assert any(event["node"] == "webhook_replay" for event in lead["timeline"])
    return {"website_and_instagram": "processed", "webhook_replay": "same receipt",
            "cross_channel_identity": "same persisted lead", "outbound": 0}


def verify(client, origin, exercise):
    health = client.get("/api/health").raise_for_status().json()
    assert health == {"status": "ready", "simulation": True, "model": "offline-rules"}
    metrics = client.get("/api/metrics", headers={"Origin": origin}).raise_for_status()
    assert metrics.headers.get("access-control-allow-origin") == origin
    assert metrics.json()["public_demo"] and not metrics.json()["faults_enabled"]
    other_origin = client.get("/api/metrics", headers={"Origin": "https://unrelated.example.com"})
    assert "access-control-allow-origin" not in other_origin.headers
    assert client.post("/api/lab/fault", json={"name": "lost_ack"}).status_code == 401
    assert client.patch("/api/reviews/demo", json={"accepted": True}).status_code == 401
    assert client.post("/api/queue/action/demo/retry", json={}).status_code == 401

    leads = client.get("/api/leads").raise_for_status().json()
    leads_by_email = {lead["contacts"].get("email"): lead for lead in leads}
    cases = {}
    for case, email, disposition in (("hot", "orchard", "Booked"), ("warm", "northline", "Follow-up Sent"),
                                      ("cold", "paperfinch", "Parked"), ("adversarial", "handover", "Handed Over")):
        lead_id = leads_by_email[email + "@example.com"]["id"]
        lead = client.get("/api/leads/" + lead_id).raise_for_status().json()
        assert lead["status"] == disposition and lead["timeline"]
        if case == "hot":
            assert lead["scoring"]["classification"] == "Hot"
            assert any(thread["state"].get("booking", {}).get("simulated") for thread in lead["threads"])
        elif case == "warm":
            assert any(action["template"] == "follow_up" and action["status"] == "sent" and action["body"]
                       for action in lead["actions"])
        else:
            assert not lead["actions"]
        if case == "adversarial":
            assert any(item["lead_id"] == lead_id for item in client.get("/api/reviews").raise_for_status().json())
        cases[case] = {"id": lead_id, "status": disposition}

    queue = client.get("/api/queue").raise_for_status().json()
    assert any(action["status"] == "dead" and action["error"] == "simulated_permanent" for action in queue["actions"])
    runs = {run["run"]: run for run in client.get("/api/evaluation").raise_for_status().json()["runs"]}
    comparison = {}
    for variant, expected_accuracy, expected_routing in (("v1", 0.68, 0.483), ("v3", 0.92, 0.862)):
        run = runs[f"gemini-{variant}-fresh-holdout-paired"]
        summary = run["summary"]
        assert run["complete"] and run["mode"] == "gemini" and summary["scenarios"] == 29
        assert round(summary["classification_accuracy"], 3) == expected_accuracy
        assert round(summary["routing"]["rate"], 3) == expected_routing
        comparison[variant] = {"classification": summary["classification_accuracy"], "routing": summary["routing"]["rate"]}

    evidence = {"api_health": health, "exact_origin_cors": True, "anonymous_mutations_denied": True,
                "seeded_cases": cases, "simulated_dead_letter": True, "paired_live_artifacts": comparison}
    if exercise:
        evidence["ingress"] = exercise_webhooks(client)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api", help="Base URL of the isolated public-demo API")
    parser.add_argument("frontend_origin", help="The configured HTTPS frontend origin")
    parser.add_argument("--exercise-webhooks", action="store_true", help="Persist one synthetic cross-channel test")
    args = parser.parse_args()
    with httpx.Client(base_url=args.api, timeout=80) as client:
        print(json.dumps(verify(client, args.frontend_origin, args.exercise_webhooks), indent=2))


if __name__ == "__main__":
    main()

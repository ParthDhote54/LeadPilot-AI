# Demo script

Target runtime is about four minutes. Start and seed the local workspace, set `LEADPILOT_MODEL_MODE=offline` for a repeatable demonstration, and enable development-only fault injection. Every event and booking in the video should be synthetic.

| Time | Screen | Narration and action |
| --- | --- | --- |
| 0:00–0:35 | Overview | Explain the handoff problem, channels, actual persisted demo counts and the distinction between extraction and action policy. |
| 0:35–1:30 | Conversations | Use a new sender and submit the Hot sample. Replay the receipt. After delivery, select a verified slot and send the displayed confirmation reply. Show the synthetic booking reference. |
| 1:30–2:05 | Lead CRM | Open the booked lead. Walk the five score components, quote evidence, confidence calculation and actual workflow timeline. Run a what-if signal change. |
| 2:05–2:50 | Conversations and review | Send an incomplete inquiry and show the two-question limit. Use a second sender for the human request or injection sample. Show the review case. Send STOP on the original sender and inspect suppression. |
| 2:50–3:32 | Reliability lab | Arm `lost_ack` and submit a complete Warm lead, for example “We need CRM for renewals. Tentative budget USD 4000. Next quarter. Finance signs.” Inspect retry and advance one hour to reconcile. Check the lead timeline for one accepted message. |
| 3:32–4:15 | Evaluation studio | Open a full live run, then the offline run. Explain quota failures, held-out methodology, Hot recall, routing accuracy and unknown telemetry. Point to the requirement map and production boundaries. |

If the workspace is in quiet hours, advance the development clock into business hours or start the demonstration with equal quiet-start and quiet-end settings. Record and review the video before submission. No video recording is included in this repository.

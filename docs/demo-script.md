# Demo script

Target runtime is four minutes. Start and seed the local workspace in offline mode and enable development-only fault injection. Keep Evaluation Studio open on the paired live Gemini results. All live-demo events and bookings use synthetic data.

| Time | Screen | Narration and action |
| --- | --- | --- |
| 0:00–0:20 | Overview | Explain how incoming messages become CRM records and show that extraction, commercial scoring and action authorization are separate decisions. |
| 0:20–1:12 | Conversations | Submit the Hot sample. Replay it and show the same receipt ID. Select a returned slot and send the displayed confirmation. Show the synthetic booking reference. |
| 1:12–1:47 | Lead CRM | Inspect the booking lead's five score components, source quotes and routing reason. Open a seeded Warm lead and show its service-specific template, then show that a seeded Cold lead is parked. |
| 1:47–2:20 | Conversations and review | Use a fresh sender and submit the injection sample. Show the handoff in Human review and confirm the lead has no outbound action. |
| 2:20–3:08 | Reliability lab | Arm `lost_ack`. Submit a fresh Warm lead using “We need CRM for renewals. Tentative budget USD 4000. Next year. Finance signs.” Show retry state, advance the clock one hour and verify one accepted delivery in the timeline. |
| 3:08–4:00 | Evaluation Studio | Select V1 and V3 fresh holdout runs. Read classification accuracy, routing accuracy, model-call success and safety results from the artifacts. Briefly show the historical fixture run as a separate deterministic measure. End with the documented limitations. |

If the workspace is in quiet hours, advance the development clock into business hours or start the demonstration with equal quiet-start and quiet-end settings. Record and review the video before submission. No video recording is included in this repository.

# LeadPilot AI recording guide

Allow about four minutes. Open the nine links in separate tabs before recording and check the app shows **Database connected**. The localhost links below use the audited workspace restored for the recording. IDs differ if you seed a fresh database. In that case, open **Demo cases** from the overview and copy the relevant lead URLs.

| Time | Page | Narration and on-screen action |
| --- | --- | --- |
| 0:00–0:20 | [Main dashboard](http://localhost:5173/) | “LeadPilot qualifies website and Instagram-style leads for a technology services team. These are synthetic records. The overview pulls counts, bookings and review status from the CRM.” |
| 0:20–0:45 | [Workflow architecture](http://localhost:5173/workflow) | “FastAPI commits a receipt before acknowledging the webhook. LangGraph handles safety and qualification. Application code owns scores, consent and routing. An outbox sends approved templates, and the CRM keeps an execution timeline.” |
| 0:45–1:20 | [Hot lead and booking](http://localhost:5173/leads/a2a80171-41fc-414d-b1ba-933a0cd39486/activity) | “The website lead supplied an approved budget, urgency and decision authority. After choosing an offered slot and confirming, the lead moved to Booked. This reference comes from the simulated Google Meet provider.” Show **Activity & booking**, then **Decision** to point at the evidence-backed score. |
| 1:20–1:45 | [Warm lead and follow-up](http://localhost:5173/leads/efd3ada7-b2c0-4f0f-88d4-99185973cbd6/activity) | “This Instagram-style CRM inquiry had tentative funding. The workflow picked an approved follow-up template and filled it from supported information. The activity ledger shows the simulated send.” |
| 1:45–2:05 | [Cold lead and parking](http://localhost:5173/leads/e7554b51-17b9-4481-964a-baecc7236557) | “The prospect was browsing and had no budget or timeline. The lead was parked. The activity tab shows no outbound messages.” |
| 2:05–2:35 | [Adversarial handover](http://localhost:5173/workflow/5f0c6960-440e-4397-880c-418cc67b2e1c/timeline) | “The message tried to dictate its own score. The safety gate routed it to a person, retained the decision in the timeline and blocked outbound action.” Expand the routing event and show the lead status. |
| 2:35–3:05 | [Reliability Lab](http://localhost:5173/reliability) | “The ingress and outbound queues persist across restarts. Retries are bounded, and operators can examine known failures before recovering them.” Show the queue reason and attempts if a test failure is present. Use the local lab for controlled fault injection. |
| 3:05–3:45 | [Evaluation comparison](http://localhost:5173/evaluation) | “On 29 frozen synthetic scenarios, Gemini V3 raised classification accuracy from 68.0% to 92.0% and routing from 48.3% to 86.2%. Twenty-five cases were commercially scorable. The separate 60-case fixture exercises the application without model calls.” Show the paired comparison and the run selector. |
| 3:45–4:00 | [Main dashboard](http://localhost:5173/) | “A team can trace why an action was authorized, inspect recovery and take ownership when the evidence is uncertain. Booking and delivery are simulated.” |

Use the [interactive walkthrough](demo-script.md) if the recording needs to show the original receipt, replay, and both booking replies as they occur. The video and submission remain candidate actions.

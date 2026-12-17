# Requirements traceability

The supplied master prompt is the requirements source available in this workspace. Its attachment repeats that prompt. No separate original employer handout was present. Reconcile this map with the handout if it becomes available.

| Brief section | Implementation and evidence | Limitations |
| --- | --- | --- |
| 1. Lifecycle and engineering boundaries | [Architecture](architecture.md), [runtime composition](../backend/app/application/runtime.py), [application ports](../backend/app/application/ports.py) | One deployable backend with a receipt worker in the API process. |
| 2. Stack | [Pinned Python environment](../requirements.txt), [React manifest](../frontend/package.json), [Compose](../docker-compose.yml), [telemetry](../backend/app/core/telemetry.py) | Supabase is URL-compatible. Managed Supabase was not provisioned. |
| 3. Modularity and dependency inversion | [Ports](../backend/app/application/ports.py), [repositories](../backend/app/repositories/sql.py), [Runtime](../backend/app/application/runtime.py) | Application use cases and workflow state replace a separate services package. The SQL adapter supplies unit-of-work behavior. |
| 4. Capture and normalization | [Webhooks](webhooks.md), [payloads](../backend/app/domain/events.py), [unique receipt schema](../backend/alembic/versions/0001_initial_schema.py), [test suite](../backend/tests/test_workflows.py) | Assumes authenticated upstream adapters. Meta payloads are simulated. |
| 5. Identity resolution | [SQL resolution](../backend/app/repositories/sql.py), [multi-event corpus](../evaluation/datasets/lead-scenarios-v1.json), [test suite](../backend/tests/test_workflows.py) | Historical competing leads require human adjudication. No name-based merge or automatic consolidation of competing IDs. |
| 6. LangGraph | [Graph](../backend/app/workflows/qualification.py), [receipt worker](../backend/app/application/workflow.py), [demo](demo-script.md) | Durable CRM thread state resumes a new turn. Process restart can rerun a receipt’s model call. |
| 7. Qualification | [Versioned prompts](prompt-pack.md), [adapter](../backend/app/integrations/qualification.py), [field benchmark](evaluation-report.md) | Contact fields come from the adapter. Contradiction detection has limited deterministic language coverage. |
| 8. Scoring and confidence | [Rubric](scoring-rubric.md), [policy](../backend/app/domain/policy.py), [test suite](../backend/tests/test_workflows.py) | Threshold is policy-defined and uncalibrated. A frozen label disagrees with the rubric on ambiguous-8. |
| 9. CRM and lifecycle | [ORM](../backend/app/infrastructure/db.py), [transition checks](../backend/app/domain/policy.py), [lead detail and close endpoint](../backend/app/api/main.py) | One workspace. Audit is append-only through application API, without database tamper protection. |
| 10. Routing and booking | [Graph application](../backend/app/application/workflow.py), [synthetic delivery and booking](../backend/app/integrations/simulation.py), [test suite](../backend/tests/test_workflows.py) | Consultation, follow-up and calendar are simulated. Slot selection returns status through the simulator and explicit confirmation finalizes reservation. |
| 11. Reliability | [Outbox](../backend/app/application/outbox.py), [ingress retries](../backend/app/application/workflow.py), [recovery results](../evaluation/results/reliability.json) | Non-idempotent ambiguous dispatch is quarantined for operator reconciliation. Database outages rely on upstream webhook replay. |
| 12. Safety and privacy | [Safety policy](../backend/app/domain/events.py), [outbox](../backend/app/application/outbox.py), [security review](security-review.md), [tests](../backend/tests/test_workflows.py) | Single-workspace shared keys. Regex redaction and detectors are limited. Use synthetic data. |
| 13. Audit and observability | [Audit persistence](../backend/app/application/workflow.py), [telemetry](../backend/app/core/telemetry.py), [workflow visualizer](../frontend/src/App.tsx) | Live LangSmith submission unverified. Only available Gemini token metadata is counted. |
| 14. Evaluation | [Frozen 60 cases](../evaluation/datasets/lead-scenarios-v1.json), [runner](../evaluation/scripts/run.py), [machine-readable results](../evaluation/results), [report](evaluation-report.md) | Synthetic AI-assisted annotations. Live quota errors are preserved. Multi-turn booking and recovery are verified separately in integration tests. |
| 15. Dashboard | [Frontend](../frontend/src/App.tsx), [pipeline screenshot](screenshots/pipeline.jpg), [workflow screenshot](screenshots/workflow.jpg) | The CRM view caps the displayed set at 100 by default. Operator screens are a small-workspace demonstration. |
| 16. Bonus scope | [Prompt pack](prompt-pack.md), [feedback and what-if API](../backend/app/api/main.py), [evaluation viewer](../frontend/src/App.tsx) | Review feedback stays advisory. Real Instagram and WhatsApp integrations were deferred. |
| 17. Submission materials | [README](../README.md), [mini PRD](mini-prd.md), [demo script](demo-script.md), [interview](interview-walkthrough.md), [reflection](reflection.md), [AI disclosure](ai-assistance-disclosure.md) | Candidate review and video recording remain submission actions. |
| 18. Verification | [Verification record](verification.md), [reliability results](../evaluation/results/reliability.json), [security review](security-review.md) | No real external booking, delivery, Supabase or LangSmith verification. |
| 19. Execution sequence | Local Git milestones preserve scaffold, workflow, evaluation and product work. | Public publication requires candidate authorization. |
| 20. Completion report | [Verification record](verification.md), [evaluation report](evaluation-report.md), [README](../README.md) | Open submission actions are recorded there. |

## Additional directive

| Enhancement | Evidence | Boundaries |
| --- | --- | --- |
| Execution visualizer and decision intelligence | Timeline, authorized route, evidence, confidence, retries and what-if from [dashboard](../frontend/src/App.tsx) | What-if is hypothetical and write-free. |
| Reliability lab | Development-only faults and clock, repeated and concurrent sends from the simulator, injection sample, persisted queue | The clock and faults are process-local. Run one development instance. |
| Feedback loop | Assign and accept cases, audit field and classification corrections, view original and reviewed classes, export versioned feedback | Advisory overrides never change the original score or authorize outreach. |
| Business intelligence | Live classifications and bookings, first delivery, review acceptance, replay reuse, SLA, observed model cost | Synthetic data. Hot share is a workspace measure. Hot recall requires a labelling reference and appears in evaluation. |
| Advanced evaluation | 60 scenarios, multilingual examples, two prompt variants, separate held-out labels and interactive evaluation viewer | v2 already includes examples. A separate third prompt variant was deferred. Booking and concurrency regression are in the application test suite. |
| Product experience and submission | [Screenshots](screenshots), [live setup](../README.md#start-locally), [documentation](../README.md#boundaries) | Local only until candidate publication approval. |

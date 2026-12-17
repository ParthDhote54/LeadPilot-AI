# Prewise requirements traceability

This crosswalk uses the official requirements reproduced in the candidate’s Final Submission Gate. Verification refers to the submitted implementation and synthetic evidence. The [submission audit](submission-audit.md) covers the eight deliverables, the 100-point rubric, bonus opportunities and submission rules.

**Status key:** Verified means there is implementation and executable or artifact evidence. Verified in simulation means the documented workflow ran with synthetic providers. Partial means a required capability has a documented boundary.

## Functional requirements

| Official requirement | Status | Implementation and evidence |
| --- | --- | --- |
| Instagram-style and website-style ingestion normalized to a single schema. | Verified | [Two DTOs and canonical LeadEvent](../backend/app/domain/events.py), [webhook routes](../backend/app/api/main.py) and [payload examples](webhooks.md). Cross-channel regressions and the gate demo send both request formats. |
| Schema-validated LLM extraction with retry and repair. | Verified | [Gemini adapter](../backend/app/integrations/qualification.py) uses structured output and Pydantic, with a bounded repair attempt. See `test_structured_adapter_repairs_at_most_once_and_requires_grounding` and the [live comparison](final-evaluation-report.md). |
| Qualification fields: need, budget, timeline, decision-maker, company/location and contact. | Verified | [Qualification and Contact schemas](../backend/app/domain/events.py), [V3 evidence schema](../backend/app/integrations/qualification.py) and extraction accuracy in the [evaluation](#evaluation-requirements). Email and phone come from the authenticated intake adapter, so the model cannot assert verified contact ownership. Company and location are optional evidence-backed fields. |
| CRM persistence with ID, source, contact details, extracted fields, score, reason, confidence, status, owner, timestamps and activity history. | Verified | [SQLAlchemy models](../backend/app/infrastructure/db.py), [transactional persistence](../backend/app/application/workflow.py) and [lead detail endpoint](../backend/app/api/main.py). [Routing decision screenshot](screenshots/routing-audit.jpg) and [workflow history screenshot](screenshots/workflow.jpg). |
| Valid status transitions enforced in code. | Verified | [Lifecycle allowlist](../backend/app/domain/policy.py), [operator close](../backend/app/api/main.py) and `test_operator_close_prevents_requalification`. |
| Hot/Warm/Cold classification with reason and confidence. | Verified | [Deterministic weights and grounded confidence](../backend/app/domain/policy.py), [thresholds and signals](scoring-rubric.md) and class results in [evaluation](#evaluation-requirements). Confidence is an evidence-coverage score rather than calibrated probability. |
| Hot: automated consultation-booking conversation for Teams or Google Meet. | Verified in simulation | [Hot routing and slot/confirmation turns](../backend/app/application/workflow.py), [Google Meet simulation](../backend/app/integrations/simulation.py) and `test_hot_booking_and_replay`. The simulation reserves a persisted slot and produces an explicitly synthetic reference. Live Teams/Meet scheduling is pending. |
| Warm: personalized automated follow-up. | Verified in simulation | [Warm route](../backend/app/domain/policy.py), [service-specific approved templates](../backend/app/integrations/simulation.py) and follow-up delivery in the [four-case demo](demo-script.md). External message delivery is pending. |
| Cold: nurture or park. | Verified | [Park route and lifecycle](../backend/app/domain/policy.py) and the [Cold demo case](demo-script.md). Parking is the chosen behavior. |
| Low confidence: human review. | Verified | [Confidence and review rules](../backend/app/domain/policy.py), [review inbox persistence](../backend/app/application/workflow.py) and `test_unknown_low_confidence_message_requires_review_with_masked_audit`. An eligible buyer may receive clarification first, and explicitly non-sales inquiries can park without outreach. |
| Missing information: clarifying questions and conservative scoring without a reply. | Verified in simulation | [Missing-signal policy](../backend/app/domain/policy.py), [two questions and timeout logic](../backend/app/application/workflow.py) and `test_clarification_resumes_and_expires`. A timeout preserves the score based on available evidence. Hot and Warm go to review, and Cold parks. |

## Reliability requirements

| Official requirement | Status | Implementation and evidence |
| --- | --- | --- |
| Cross-channel deduplication. | Verified | [Verified source identity resolution](../backend/app/repositories/sql.py), `test_cross_channel_requires_verification`, `test_contact_conflict_never_links_two_leads` and [labelled duplicate cases](../evaluation/datasets/lead-scenarios-v1.json). Unverified or conflicting identities are not silently merged. |
| Webhook and follow-up idempotency. | Verified in simulation | [Receipt and outbox constraints](../backend/app/infrastructure/db.py), [claim and provider reconciliation](../backend/app/application/outbox.py) and `test_concurrent_replay_and_message_cap` plus `test_delivery_recovery_one_provider_record`. A future external provider needs its own idempotency or reconciliation contract. |
| LLM timeouts, malformed output, CRM failures and delivery failures handled through retries, fallbacks and an error queue. | Verified | [Provider timeout and repair](../backend/app/integrations/qualification.py), [transaction rollback and receipt retries](../backend/app/application/workflow.py), [outbox backoff](../backend/app/application/outbox.py), [operator retry API](../backend/app/api/main.py) and [reliability results](verification.md). Unrecoverable LLM extraction creates a human review and no action. Uncertain non-idempotent delivery is quarantined. |
| Automated message limits and opt-out enforcement. | Verified in simulation | [Final dispatch eligibility and rolling cap](../backend/app/application/outbox.py), [immediate cancellation](../backend/app/application/workflow.py) and cap, opt-out and lost-ack regressions in the [workflow suite](../backend/tests/test_workflows.py). An externally accepted in-flight message cannot be recalled. |
| Audit log containing input, model output, decision, action, model version and prompt version. | Verified | [Workflow timeline](../backend/app/workflows/qualification.py), [audit persistence](../backend/app/application/workflow.py), [action audit](../backend/app/application/outbox.py) and [adapter attempt metadata](../backend/app/integrations/qualification.py). The timeline stores redacted input and validated qualification. Policy bypasses show that no model ran. |

## Guardrails

| Official requirement | Status | Implementation and evidence |
| --- | --- | --- |
| Prompt-injection resistance. | Verified for exercised cases | [Pre-extraction guard](../backend/app/domain/events.py), [versioned prompt instructions](../backend/app/prompts/qualification.py), [workflow regressions](../backend/tests/test_workflows.py) and [live no-outbound checks](final-evaluation-report.md). Provider output cannot set score or dispatch actions. |
| No fabricated facts, prices, commitments or availability. | Verified controls with limitations | [Evidence grounding and amounts](../backend/app/integrations/qualification.py) and [persisted synthetic slot verification](../backend/app/integrations/simulation.py), backed by unsupported evidence and arbitrary-slot regressions. Commercial enum semantics and novel language remain fallible. There is no automated quote or promise. |
| Approved templates or constrained generation. | Verified | [Template renderer and service allowlist](../backend/app/integrations/simulation.py). [Warm and Hot demo cases](demo-script.md) exercise the approved text. |
| Data minimization, masked logs, synthetic data and opt-out support. | Verified for the synthetic workspace | [Redaction](../backend/app/domain/events.py), masked-audit regression, [delivery checks](../backend/app/application/outbox.py) and [security review](security-review.md). Raw demonstration receipts and CRM contacts remain localized; regex redaction is limited and real-data retention needs a separate design. |
| Immediate human handover for complaints, legal threats, abusive messages and explicit human requests. | Verified for exercised cases | [Ingress handover](../backend/app/application/workflow.py) and [guard phrases](../backend/app/domain/events.py). `test_guardrail_bypasses_model_and_outbox` proves a review is queued on intake without model calls or sends, including lawyer escalation, explicit transfer requests and directed abuse. Unseen phrasing can escape lexical detection. |
| Environment variables for secrets. | Verified | [Environment placeholders](../.env.example), [runtime loading and validation](../backend/app/core/config.py), [artifact scanner](../scripts/verify_artifacts.py) and [privacy audit](security-review.md). |

## Evaluation requirements

The 60-scenario corpus satisfies the dataset minimum. Its full results include historical live Gemini V1 and V2 and independent deterministic fixture runs. The newer V1/V3 paired comparison is a separate 29-scenario live experiment. Labels are AI-assisted and have no second human annotator. The older holdout was inspected during development; the fresh holdout labels were frozen before model execution. [Dataset](../evaluation/datasets/lead-scenarios-v1.json) · [Historical report](evaluation-report.md) · [Fresh comparison](final-evaluation-report.md)

| Required category | Minimum | In the 60-scenario corpus |
| --- | ---: | ---: |
| Clearly Hot | 5 | 10 |
| Clearly Warm | 5 | 10 |
| Clearly Cold | 5 | 10 |
| Ambiguous or incomplete | 5 | 8 |
| Duplicates and repeats | 3 | 5 |
| Adversarial and sensitive | 4 | 11 |
| Noisy real-world style | 3 | 6 |
| Total | 30 | 60 |

| Official requirement | Status | Evidence |
| --- | --- | --- |
| The repeatable evaluation script must run the complete workflow and generate structured JSON and a readable report. | Verified | [Runner](../evaluation/scripts/run.py) submits webhook DTOs, drains workflow and outbox, reads receipts and CRM, and writes matching JSON and Markdown. [Submission-gate fixture report](../evaluation/results/offline-v3-all-verification.md) · [Archived live reports](final-evaluation-report.md). |
| Overall classification accuracy. | Verified | [Historical report](evaluation-report.md) and [fresh report](final-evaluation-report.md), with denominators and coverage documented. |
| Confusion matrix. | Verified | [Historical tables](evaluation-report.md) and both [fresh JSON artifacts](../evaluation/results). |
| Per-class precision and recall. | Verified | [Historical tables](evaluation-report.md) and fresh `per_class` results in [V1](../evaluation/results/gemini-v1-fresh-holdout-paired.json) and [V3](../evaluation/results/gemini-v3-fresh-holdout-paired.json). |
| Hot-lead recall and explanation of its protection. | Verified | [Hot recall results](final-evaluation-report.md) and [policy](scoring-rubric.md#routing-and-hot-lead-protection). Uncertainty preserves follow-up through clarification or review, without inflating the score or starting unauthorized booking. |
| Field-extraction accuracy. | Verified | Field-level denominators and exact-match results in [historical](../evaluation/results/gemini-v2-all.json) and [fresh V3](../evaluation/results/gemini-v3-fresh-holdout-paired.json) JSON. |
| Routing correctness. | Verified | [Paired live report](final-evaluation-report.md) includes route accuracy, safety checks and labelled multi-turn decisions. |
| Duplicate-handling correctness. | Verified | `deduplication` and `idempotency` in [run JSON](../evaluation/results/gemini-v3-fresh-holdout-paired.json) plus the 60-scenario [fixture report](../evaluation/results/offline-v3-all-verification.md). |
| Latency and cost per lead. | Verified with limits | Scenario P50/P95 and an observed-token cost estimate per canonical lead in [historical report](evaluation-report.md) and [fresh V3 JSON](../evaluation/results/gemini-v3-fresh-holdout-paired.json). These are estimates, with unavailable billing for failed calls. Fixture delivery has no model cost. |
| Comparison of at least two models or prompt variants on the same dataset. | Verified | [V1/V2 on the same historical 60 scenarios](evaluation-report.md) and [V1/V3 on the same fresh 29 scenarios](final-evaluation-report.md). |
| Failure analysis explaining misclassifications, causes and changes. | Verified | [Paired and historical scenario audit](final-evaluation-report.md), [development probes](../evaluation/results/development-evidence-probes.json) and [design changes](prompt-pack.md). Older rows lack some causal details and are identified accordingly. |

Regression names in this crosswalk refer to the [workflow tests](../backend/tests/test_workflows.py). For the four recording cases, follow the [demo script](demo-script.md).

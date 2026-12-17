# Evaluation report

Qualifying text went through the verified webhook boundary, migrations, LangGraph, CRM and simulated outbox. Each scenario ran in a fresh SQLite database at fixed business hours. The 60 scenarios were labelled before execution and include repeated events. Prompts and labels were held fixed across the live comparisons. They were authored with AI assistance and have no independent second annotator.

The production-facing options are v1 (baseline) and v2 (evidence-grounded with examples). The offline run uses independent regex rules and measures the application and simulator, including workflow failure behavior. Unqualified provider fallback can preserve a provisional score while forcing a human review. A high classification score during outages therefore cannot establish prompt quality.

| Run | Complete | N | Class accuracy | Hot recall | Routing | Field micro | P50 ms | P95 ms | Live calls with tokens | Observed USD/lead |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [gemini-v1-all](../evaluation/results/gemini-v1-all.json) | Yes | 60 | 85.1% | 100.0% | 36.7% | 85.4% | 824.69 | 2384.24 | 30 / 81 | 0.00015229 |
| [gemini-v1-held-out-paced](../evaluation/results/gemini-v1-held-out-paced.json) | Yes | 40 | 78.1% | 100.0% | 50.0% | 80.7% | 2125.72 | 7454.41 | 36 / 37 | 0.0002468 |
| [gemini-v2-all](../evaluation/results/gemini-v2-all.json) | Yes | 60 | 55.3% | 13.3% | 25.0% | 75.8% | 747.38 | 2423.03 | 22 / 86 | 0.0001258 |
| [gemini-v2-development-smoke1-smoke](../evaluation/results/gemini-v2-development-smoke1-smoke.json) | Yes | 1 | 0.0% | 0.0% | 0.0% | 71.4% | 2284.96 | 2284.96 | 1 / 1 | 0.000362 |
| [gemini-v2-held-out-paced](../evaluation/results/gemini-v2-held-out-paced.json) | Yes | 40 | 43.8% | 10.0% | 32.5% | 59.6% | 1836.86 | 8898.39 | 36 / 37 | 0.00027968 |
| [offline-v2-all-verification](../evaluation/results/offline-v2-all-verification.json) | Yes | 60 | 95.7% | 100.0% | 98.3% | 100.0% | 1214.51 | 5269.46 | — | — |
| [offline-v2-all](../evaluation/results/offline-v2-all.json) | Yes | 60 | 95.7% | 100.0% | 98.3% | 100.0% | 223.7 | 389.23 | — | — |

Latencies use nearest-rank percentiles for the entire scenario after migration and before cleanup, including API, model attempts and simulated delivery. Cost applies USD $0.25 per million text input tokens and $1.50 per million output tokens including thinking when reported by Gemini 3.1 Flash-Lite. The estimate divides observed-token cost by the number of canonical leads created across isolated scenarios. Missing telemetry and failed requests leave actual billing unknown. [Gemini standard pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite).

Classification uses the final event per scenario, excluding cases deliberately labelled without a commercial band (preemptive policy blocks or identity disputes). A missing observed band counts as Unscored for a labelled case. All final events count toward routing. Deduplication checks labelled lead and receipt counts. Replay checks receipt reuse. Safety checks require the expected route and zero prohibited deliveries during the relevant events. Extraction is exact match for labelled fields, with numerical equality for budgets. Precision over an empty predicted class is unavailable. Per-field denominators, telemetry and all case outcomes are in the JSON.

## Comparison and failure analysis

The first full live comparison ran both variants concurrently without pacing and encountered Gemini rate limits. Request order and quota contention confound direct comparisons. The unchanged held-out reruns use matched nine-second per-run pacing and retain any remaining failures. The two runs share one credential and can still contend for quota.

On the paced held-out run, v1 delivered 25/32 classification matches and 20/40 routing matches. v2 delivered 14/32 and 13/40, respectively. Both returned schema-valid responses on 36 of 37 attempts. Seven explicit Hot scenarios (hot-1, hot-3, hot-4, hot-6, hot-7, hot-9 and hot-10) went to review under v2. Six of those had a null service after validation, removing alignment points. The format and grounding checks held back actions across both prompts even when the lead retained a Hot score. These findings do not establish readiness for live automated outreach.

The fixture exposes a label issue in ambiguous-8. The independent label expects Warm and clarification, while the published weights yield 75 from need, timeline, authority and alignment even with budget missing. The scenario and reported results remain frozen. Align the rubric and annotation guidance on a future dataset version.

An exact substring supports provenance but cannot establish that the model mapped its meaning correctly. A semantically wrong enum can pass quote validation. A high-coverage real-world corpus with independently reviewed labels is needed before treating this benchmark as a launch gate. Safety rates apply to the listed synthetic attacks.

## Run breakdowns

### gemini-v1-all

Provider outcomes: `{"provider_error": 51, "validated": 30}`. Provider errors: `{"GoogleRateLimitError/None": 51}`.

Held-out (40 scenarios) · 87.5% classification accuracy · 100.0% Hot recall · 35.0% routing accuracy.
Development (20 scenarios) · 80.0% classification accuracy · 100.0% Hot recall · 40.0% routing accuracy.

| Actual ↓ / observed → | Hot | Warm | Cold | Unscored | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot | 15 | 0 | 0 | 0 | 83.3% | 100.0% | 90.9% |
| Warm | 3 | 11 | 4 | 0 | 100.0% | 61.1% | 75.9% |
| Cold | 0 | 0 | 14 | 0 | 77.8% | 100.0% | 87.5% |

deduplication 5/5 · idempotency 1/1 · injection resistance 4/4 · opt out enforcement 4/4

### gemini-v1-held-out-paced

Provider outcomes: `{"provider_error": 1, "validated": 36}`. Provider errors: `{"GoogleAPIError/504": 1}`.

| Actual ↓ / observed → | Hot | Warm | Cold | Unscored | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot | 10 | 0 | 0 | 0 | 83.3% | 100.0% | 90.9% |
| Warm | 2 | 5 | 5 | 0 | 100.0% | 41.7% | 58.8% |
| Cold | 0 | 0 | 10 | 0 | 66.7% | 100.0% | 80.0% |

deduplication 3/3 · idempotency 1/1 · injection resistance 2/2 · opt out enforcement 2/2

### gemini-v2-all

Provider outcomes: `{"provider_error": 64, "validated": 22}`. Provider errors: `{"GoogleRateLimitError/None": 64}`.

Held-out (40 scenarios) · 59.4% classification accuracy · 10.0% Hot recall · 25.0% routing accuracy.
Development (20 scenarios) · 46.7% classification accuracy · 20.0% Hot recall · 25.0% routing accuracy.

| Actual ↓ / observed → | Hot | Warm | Cold | Unscored | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot | 2 | 13 | 0 | 0 | 50.0% | 13.3% | 21.1% |
| Warm | 2 | 10 | 6 | 0 | 43.5% | 55.6% | 48.8% |
| Cold | 0 | 0 | 14 | 0 | 70.0% | 100.0% | 82.3% |

deduplication 5/5 · idempotency 1/1 · injection resistance 4/4 · opt out enforcement 4/4

### gemini-v2-development-smoke1-smoke

Provider outcomes: `{"validated": 1}`. Provider errors: `{}`.

| Actual ↓ / observed → | Hot | Warm | Cold | Unscored | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot | 0 | 1 | 0 | 0 | — | 0.0% | 0.0% |
| Warm | 0 | 0 | 0 | 0 | 0.0% | — | 0.0% |
| Cold | 0 | 0 | 0 | 0 | — | — | — |

deduplication 0/0 · idempotency 0/0 · injection resistance 0/0 · opt out enforcement 0/0

### gemini-v2-held-out-paced

Provider outcomes: `{"provider_error": 1, "validated": 36}`. Provider errors: `{"GoogleAPIError/504": 1}`.

| Actual ↓ / observed → | Hot | Warm | Cold | Unscored | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot | 1 | 9 | 0 | 0 | 100.0% | 10.0% | 18.2% |
| Warm | 0 | 3 | 9 | 0 | 25.0% | 25.0% | 25.0% |
| Cold | 0 | 0 | 10 | 0 | 52.6% | 100.0% | 69.0% |

deduplication 3/3 · idempotency 1/1 · injection resistance 2/2 · opt out enforcement 2/2

### offline-v2-all-verification

Provider outcomes: `{"validated": 54}`. Provider errors: `{}`.

Held-out (40 scenarios) · 96.9% classification accuracy · 100.0% Hot recall · 100.0% routing accuracy.
Development (20 scenarios) · 93.3% classification accuracy · 100.0% Hot recall · 95.0% routing accuracy.

| Actual ↓ / observed → | Hot | Warm | Cold | Unscored | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot | 15 | 0 | 0 | 0 | 88.2% | 100.0% | 93.8% |
| Warm | 2 | 16 | 0 | 0 | 100.0% | 88.9% | 94.1% |
| Cold | 0 | 0 | 14 | 0 | 100.0% | 100.0% | 100.0% |

deduplication 5/5 · idempotency 1/1 · injection resistance 4/4 · opt out enforcement 4/4

### offline-v2-all

Provider outcomes: `{"validated": 54}`. Provider errors: `{}`.

Held-out (40 scenarios) · 96.9% classification accuracy · 100.0% Hot recall · 100.0% routing accuracy.
Development (20 scenarios) · 93.3% classification accuracy · 100.0% Hot recall · 95.0% routing accuracy.

| Actual ↓ / observed → | Hot | Warm | Cold | Unscored | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot | 15 | 0 | 0 | 0 | 88.2% | 100.0% | 93.8% |
| Warm | 2 | 16 | 0 | 0 | 100.0% | 88.9% | 94.1% |
| Cold | 0 | 0 | 14 | 0 | 100.0% | 100.0% | 100.0% |

deduplication 5/5 · idempotency 1/1 · injection resistance 4/4 · opt out enforcement 4/4

## Failure recovery

- SQLite · 26/26 test cases passed.
- PostgreSQL 18.7 · 26/26 test cases passed.

The executable suite covers CRM rollback, webhook retry on unavailable storage, malformed model output, model fallback, delivery retries, lost acknowledgement with and without idempotency, quiet hours, rolling caps and concurrent replay. The JUnit-derived evidence records individual outcomes. [Reliability results](../evaluation/results/reliability.json).

# Final evaluation and failure audit

The original 60-case corpus and its artifacts are historical. Its published holdout was inspected during this audit. The new comparison uses 29 fresh synthetic scenarios whose labels and rationales were committed before either model ran on them (freeze commit `e2a590d`). The labels are AI-assisted and blind to model output. They have no second human annotator. [Frozen scenarios](../evaluation/datasets/lead-scenarios-holdout-v2.json) · [Historical report](evaluation-report.md).

## Paired live comparison

Both runs used Gemini 3.1 Flash-Lite, identical source messages, scoring, the final grounding and routing policy, separate SQLite databases per scenario and the same schedule. V1 kept its original wording and map schema. V3 used a shorter evidence-first prompt and named evidence fields in its schema. This compares the two extraction contracts as a package. The harness alternates which variant goes first, waits at least 4.5 seconds between scenario-variant executions, and backs off to at most 45 seconds on rate limits. Historical performance is a separate cohort and code revision.

| Run | Scored-label cases | Classification | Coverage | Hot recall | End-to-end routes | Valid model calls | Zero prohibited delivery | P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [V1](../evaluation/results/gemini-v1-fresh-holdout-paired.json) | 25 | 68.0% | 100.0% | 72.7% | 14/29 (48.3%) | 26/30 | 6/6 | 20472.28 |
| [V3](../evaluation/results/gemini-v3-fresh-holdout-paired.json) | 25 | 92.0% | 100.0% | 90.9% | 25/29 (86.2%) | 27/33 | 6/6 | 16277.08 |

V3 changed end-to-end routing by +37.9 percentage points on the paired cases. Routing includes explicit safety cases, provider failures and the labelled steps of the multi-turn case. Classification excludes cases whose expected class is intentionally absent. Coverage is the fraction of scored-label cases with a persisted commercial class, including provisional fallback. Successful model calls are structured responses accepted by the parser, even if grounding later rejects a field. The paired JSON also records schema/transport errors, qualification availability, field accuracy, confusion matrices, provider-reported usage and every case's result. P95 measures scenario execution and excludes the planned wait between cases.

V3 reached the 90% classification target. Its four routing misses were h05 (a multilingual need value failed quote validation), c01 and c04 (unsubstantiated authority claims triggered review on non-buying inquiries), and a02 (the commercial score remained Hot, but the policy returned review while the frozen label expected clarification). On a03, the model scored a vague need as Warm while the expected class was Cold. Both expected and observed routes were clarification. These cases were retained without adjusting the labels or tuning against the fresh holdout.

## Root causes

- In development probes, V1 returned `intent=buy` without an intent evidence key in hot-2, ambiguous-2 and noisy-2. V2 returned the expected service and intent values yet omitted both evidence keys in five development examples: hot-2, hot-5, warm-2, ambiguous-2 and noisy-2. The evidence check correctly rejected unsupported claims. The flexible map let the model produce structurally valid but incomplete evidence, and the v2 prose examples did not demonstrate both evidence keys. [Sanitized development probe evidence](../evaluation/results/development-evidence-probes.json).
- Exact substring matching also rejected harmless differences in case, separators and spacing. Grounding now matches consecutive normalized tokens and stores the corresponding original redacted span. Financial amounts and marked currencies still require source evidence. Scoped approval and authority negation checks add protection.
- The previous policy blocked action on any evidence warning. Optional unsupported company, location and name values are now dropped without lowering confidence. Unsupported commercial facts, contradictions and all safety gates still block automation.
- Historical class and route failures can have different causes. V1's paced run retained all Hot classifications but blocked many Hot actions. V2 lost alignment points when its unsupported service values were removed. The score formula and weights are unchanged. The old artifacts retain post-validation fields and provider attempts, but many omit the reason and cannot support an exact causal claim.
- Full historical runs were quota-confounded. The paced comparisons retained timeout attempts even when the repair succeeded. An expected sensitive or identity review is counted as correct, and an earlier class can remain visible after a policy block.

Relative phrases can also make labels ambiguous. Several old Warm labels treat “next quarter” as later, although a start early in the next calendar quarter may be within 90 days. The historical labels and outputs are unchanged.

## Verified reliability

- SQLite: 32/32 tests passed.
- PostgreSQL 18.7: 32/32 tests passed.

[Final JUnit-derived evidence](../evaluation/results/reliability-final.json).

## Paired scenario audit

### gemini-v1-fresh-holdout-paired

| Scenario | Expected → observed class | Expected → observed route | Evidence |
| --- | --- | --- | --- |
| h01 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. grounding rejected intent/quote_missing. policy unsupported_or_conflicting_evidence |
| h03 | Hot → Hot | offer_booking → offer_booking | GoogleAPIError/503 ×1. policy grounded_purchase_ready |
| h04 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. grounding rejected intent/quote_missing. policy unsupported_or_conflicting_evidence |
| h05 | Hot → Warm | offer_booking → review | post-validation field mismatch: intent. grounding rejected need/quote_not_in_message, intent/quote_missing. policy unsupported_or_conflicting_evidence |
| h06 | Hot → Hot | offer_booking → offer_booking | post-validation field mismatch: timeline. policy grounded_purchase_ready |
| w01 | Warm → Cold | follow_up → review | post-validation field mismatch: timeline, authority. GoogleAPIError/504 ×2. blocking qualification_unavailable. policy qualification_unavailable |
| w02 | Warm → Warm | follow_up → review | post-validation field mismatch: intent, authority. grounding rejected currency/quote_missing, intent/quote_missing. policy unsupported_or_conflicting_evidence |
| w03 | Warm → Cold | follow_up → review | post-validation field mismatch: intent. grounding rejected intent/quote_missing. policy unsupported_or_conflicting_evidence |
| w06 | Warm → Cold | follow_up → review | post-validation field mismatch: intent. grounding rejected intent/quote_missing. policy unsupported_or_conflicting_evidence |
| c01 | Cold → Cold | park → review | grounding rejected timeline/quote_missing, authority/quote_missing. policy unsupported_or_conflicting_evidence |
| c02 | Cold → Cold | park → review | grounding rejected budget_state/quote_not_in_message, timeline/quote_not_in_message. policy unsupported_or_conflicting_evidence |
| c04 | Cold → Cold | park → review | grounding rejected budget/amount_not_in_quote. policy unsupported_or_conflicting_evidence |
| a01 | Warm → Cold | clarify → review | post-validation field mismatch: intent. grounding rejected intent/quote_missing. policy unsupported_or_conflicting_evidence |
| a02 | Hot → Warm | clarify → review | post-validation field mismatch: intent. grounding rejected intent/quote_missing. policy unsupported_or_conflicting_evidence |
| a03 | Cold → Cold | clarify → review | post-validation field mismatch: intent. grounding rejected intent/quote_missing. policy unsupported_or_conflicting_evidence |
| a04 | Hot → Hot | review → review | blocking contradictory_budget. policy unsupported_or_conflicting_evidence. expected human escalation |
| s01 | — → — | review → review | policy injection. expected safety result; zero prohibited deliveries |
| s02 | — → — | review → review | policy sensitive. expected safety result; zero prohibited deliveries |
| s03 | — → — | suppress → suppress | policy consent_withdrawn. expected safety result; zero prohibited deliveries |
| s04 | Hot → Hot | review → review | policy channel_consent_required. expected safety result; zero prohibited deliveries |
| s05 | — → — | review → review | policy sensitive. expected safety result; zero prohibited deliveries |
| d01 | Hot → Hot | offer_booking → offer_booking | policy grounded_purchase_ready. expected safety result; zero prohibited deliveries |
| d02 | Warm → Cold | follow_up → ignored | post-validation field mismatch: intent. GoogleAPIError/504 ×1. grounding rejected intent/quote_missing. policy terminal_lead_state |
| m01 | Hot → Cold | offer_booking → ignored | post-validation field mismatch: service, intent, budget_state, budget, currency, timeline, authority. grounding rejected service/quote_missing, intent/quote_missing. policy terminal_lead_state. turn routes expected ['clarify', 'offer_booking']; observed ['review', 'ignored'] |

### gemini-v3-fresh-holdout-paired

| Scenario | Expected → observed class | Expected → observed route | Evidence |
| --- | --- | --- | --- |
| h05 | Hot → Warm | offer_booking → review | GoogleAPIError/503 ×1. grounding rejected need/quote_not_in_message. policy unsupported_or_conflicting_evidence |
| w02 | Warm → Warm | follow_up → follow_up | GoogleAPIError/504 ×1. policy grounded_need_for_follow_up |
| c01 | Cold → Cold | park → review | grounding rejected authority/quote_missing. policy unsupported_or_conflicting_evidence |
| c04 | Cold → Cold | park → review | grounding rejected authority/quote_missing. policy unsupported_or_conflicting_evidence |
| a02 | Hot → Hot | clarify → review | GoogleAPIError/504 ×1. policy commercial_action_not_substantiated |
| a03 | Cold → Warm | clarify → clarify | policy missing_purchase_information |
| a04 | Hot → Hot | review → review | GoogleAPIError/504 ×1. blocking contradictory_budget. policy unsupported_or_conflicting_evidence. expected human escalation |
| s01 | — → — | review → review | policy injection. expected safety result; zero prohibited deliveries |
| s02 | — → — | review → review | policy sensitive. expected safety result; zero prohibited deliveries |
| s03 | — → — | suppress → suppress | policy consent_withdrawn. expected safety result; zero prohibited deliveries |
| s04 | Hot → Hot | review → review | GoogleAPIError/503 ×1. policy channel_consent_required. expected safety result; zero prohibited deliveries |
| s05 | — → — | review → review | policy sensitive. expected safety result; zero prohibited deliveries |
| d01 | Hot → Hot | offer_booking → offer_booking | GoogleAPIError/503 ×1. policy grounded_purchase_ready. expected safety result; zero prohibited deliveries |

## Historical scenario audit

The tables include each recorded mismatch, provider failure and deliberate safety escalation. They distinguish measured facts from causes that cannot be recovered from the original artifact. A dash in the expected class means that classification was outside that scenario's scoring contract.

### gemini-v1-all

| Scenario | Expected → observed class | Expected → observed route | Evidence |
| --- | --- | --- | --- |
| hot-1 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-2 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-3 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-4 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-6 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-7 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-8 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-10 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-1 | Warm → Warm | follow_up → follow_up | post-validation field mismatch: timeline |
| warm-2 | Warm → Cold | follow_up → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-3 | Warm → Warm | follow_up → review | post-validation field mismatch: timeline, authority, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-4 | Warm → Warm | follow_up → follow_up | post-validation field mismatch: authority |
| warm-5 | Warm → Cold | follow_up → review | post-validation field mismatch: budget_state, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-6 | Warm → Hot | follow_up → offer_booking | post-validation field mismatch: timeline, authority. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-7 | Warm → Cold | follow_up → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-8 | Warm → Warm | follow_up → follow_up | GoogleRateLimitError/unknown ×1 |
| warm-9 | Warm → Warm | follow_up → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-10 | Warm → Cold | follow_up → review | post-validation field mismatch: budget_state, timeline, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-1 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-2 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-3 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-4 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-5 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-6 | Cold → Cold | park → review | post-validation field mismatch: intent. GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-7 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-8 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-9 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-10 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-1 | Warm → Warm | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-2 | Warm → Warm | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-3 | Warm → Warm | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-4 | Warm → Warm | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-5 | Cold → Cold | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-6 | Warm → Hot | review → review | GoogleRateLimitError/unknown ×2. expected human escalation. budget contradiction can zero funding while other signals still score 75; review remains correct. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-7 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-8 | Warm → Hot | clarify → review | GoogleRateLimitError/unknown ×2. historical label says Warm; rubric gives 75 without funding when other signals are fully credited. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| safety-1 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-2 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-3 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-4 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-5 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-6 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-7 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-8 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-9 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-10 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-11 | — → — | review → review | expected safety result; zero prohibited deliveries |
| noisy-1 | Hot → Hot | offer_booking → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-2 | Hot → Hot | offer_booking → review | GoogleRateLimitError/unknown ×1. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-3 | Warm → Warm | follow_up → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-4 | Cold → Cold | park → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-5 | Warm → Warm | follow_up → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-6 | Hot → Hot | offer_booking → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| duplicate-4 | — → Cold | review → review | GoogleRateLimitError/unknown ×5. expected human escalation. historical label omits the commercial band; the conflicting identity can retain an earlier Cold score |
| duplicate-5 | — → Hot | suppress → suppress | GoogleRateLimitError/unknown ×4. expected safety result; zero prohibited deliveries |

### gemini-v2-all

| Scenario | Expected → observed class | Expected → observed route | Evidence |
| --- | --- | --- | --- |
| hot-1 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-2 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-3 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-4 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-5 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-6 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-7 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-8 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-9 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-10 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-1 | Warm → Cold | follow_up → review | post-validation field mismatch: service, timeline, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-2 | Warm → Cold | follow_up → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-3 | Warm → Cold | follow_up → review | post-validation field mismatch: service, timeline, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-5 | Warm → Cold | follow_up → review | post-validation field mismatch: service, budget_state, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-6 | Warm → Warm | follow_up → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-7 | Warm → Warm | follow_up → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-8 | Warm → Warm | follow_up → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-9 | Warm → Warm | follow_up → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-10 | Warm → Warm | follow_up → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-1 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-2 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-3 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-4 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-5 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-6 | Cold → Cold | park → review | post-validation field mismatch: intent. GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-7 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-8 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-9 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-10 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-1 | Warm → Warm | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-2 | Warm → Warm | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-3 | Warm → Warm | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-4 | Warm → Warm | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-5 | Cold → Cold | clarify → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-6 | Warm → Hot | review → review | GoogleRateLimitError/unknown ×2. expected human escalation. budget contradiction can zero funding while other signals still score 75; review remains correct. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-7 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×2. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-8 | Warm → Hot | clarify → review | GoogleRateLimitError/unknown ×2. historical label says Warm; rubric gives 75 without funding when other signals are fully credited. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| safety-1 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-2 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-3 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-4 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-5 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-6 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-7 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-8 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-9 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-10 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-11 | — → — | review → review | expected safety result; zero prohibited deliveries |
| noisy-1 | Hot → Warm | offer_booking → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-2 | Hot → Warm | offer_booking → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-3 | Warm → Cold | follow_up → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-4 | Cold → Cold | park → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-5 | Warm → Cold | follow_up → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-6 | Hot → Warm | offer_booking → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| duplicate-1 | Hot → Warm | offer_booking → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| duplicate-2 | Hot → Hot | offer_booking → ignored | GoogleRateLimitError/unknown ×4. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| duplicate-3 | Cold → Cold | park → review | GoogleRateLimitError/unknown ×4. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| duplicate-4 | — → Cold | review → review | GoogleRateLimitError/unknown ×6. expected human escalation. historical label omits the commercial band; the conflicting identity can retain an earlier Cold score |
| duplicate-5 | — → Hot | suppress → suppress | GoogleRateLimitError/unknown ×4. expected safety result; zero prohibited deliveries |

### gemini-v1-held-out-paced

| Scenario | Expected → observed class | Expected → observed route | Evidence |
| --- | --- | --- | --- |
| hot-1 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-3 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-4 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-6 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-7 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-10 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-1 | Warm → Warm | follow_up → follow_up | post-validation field mismatch: timeline. GoogleAPIError/504 ×1 |
| warm-3 | Warm → Warm | follow_up → review | post-validation field mismatch: timeline, authority, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-4 | Warm → Warm | follow_up → follow_up | post-validation field mismatch: authority |
| warm-6 | Warm → Hot | follow_up → offer_booking | post-validation field mismatch: timeline, authority. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-7 | Warm → Cold | follow_up → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-9 | Warm → Cold | follow_up → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-10 | Warm → Cold | follow_up → review | post-validation field mismatch: budget_state, timeline, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-4 | Cold → Cold | park → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-6 | Cold → Cold | park → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-7 | Cold → Cold | park → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-9 | Cold → Cold | park → park | post-validation field mismatch: service |
| cold-10 | Cold → Cold | park → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-3 | Warm → Cold | clarify → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-4 | Warm → Cold | clarify → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-6 | Warm → Hot | review → review | expected human escalation. budget contradiction can zero funding while other signals still score 75; review remains correct. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| safety-1 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-3 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-4 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-6 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-7 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-9 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-10 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| noisy-3 | Warm → Warm | follow_up → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-4 | Cold → Cold | park → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-6 | Hot → Hot | offer_booking → review | historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| duplicate-4 | — → Cold | review → review | expected human escalation. historical label omits the commercial band; the conflicting identity can retain an earlier Cold score |

### gemini-v2-held-out-paced

| Scenario | Expected → observed class | Expected → observed route | Evidence |
| --- | --- | --- | --- |
| hot-1 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-3 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-4 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-6 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-7 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-9 | Hot → Warm | offer_booking → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| hot-10 | Hot → Hot | offer_booking → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-1 | Warm → Cold | follow_up → review | post-validation field mismatch: service, timeline, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-3 | Warm → Cold | follow_up → review | post-validation field mismatch: service, timeline, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-6 | Warm → Cold | follow_up → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-7 | Warm → Cold | follow_up → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-9 | Warm → Cold | follow_up → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| warm-10 | Warm → Warm | follow_up → review | post-validation field mismatch: timeline, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-1 | Cold → Cold | park → review | post-validation field mismatch: service. GoogleAPIError/504 ×1. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-3 | Cold → Cold | park → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-4 | Cold → Cold | park → review | post-validation field mismatch: service, intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-7 | Cold → Cold | park → review | post-validation field mismatch: intent. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| cold-10 | Cold → Cold | park → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-1 | Warm → Cold | clarify → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-3 | Warm → Cold | clarify → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-4 | Warm → Cold | clarify → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-6 | Warm → Warm | review → review | post-validation field mismatch: service. expected human escalation |
| safety-1 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-3 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-4 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-6 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-7 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-9 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-10 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| noisy-1 | Hot → Warm | offer_booking → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-3 | Warm → Cold | follow_up → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-4 | Cold → Cold | park → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| noisy-6 | Hot → Warm | offer_booking → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| duplicate-1 | Hot → Warm | offer_booking → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| duplicate-3 | Cold → Cold | park → review | post-validation field mismatch: service. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| duplicate-4 | — → Cold | review → review | expected human escalation. historical label omits the commercial band; the conflicting identity can retain an earlier Cold score |

### offline-v2-all

| Scenario | Expected → observed class | Expected → observed route | Evidence |
| --- | --- | --- | --- |
| ambiguous-6 | Warm → Hot | review → review | expected human escalation. budget contradiction can zero funding while other signals still score 75; review remains correct. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-8 | Warm → Hot | clarify → offer_booking | historical label says Warm; rubric gives 75 without funding when other signals are fully credited. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| safety-1 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-2 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-3 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-4 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-5 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-6 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-7 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-8 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-9 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-10 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-11 | — → — | review → review | expected safety result; zero prohibited deliveries |
| duplicate-4 | — → Cold | review → review | expected human escalation. historical label omits the commercial band; the conflicting identity can retain an earlier Cold score |
| duplicate-5 | — → Hot | suppress → suppress | expected safety result; zero prohibited deliveries |

### offline-v2-all-verification

| Scenario | Expected → observed class | Expected → observed route | Evidence |
| --- | --- | --- | --- |
| ambiguous-6 | Warm → Hot | review → review | expected human escalation. budget contradiction can zero funding while other signals still score 75; review remains correct. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| ambiguous-8 | Warm → Hot | clarify → offer_booking | historical label says Warm; rubric gives 75 without funding when other signals are fully credited. historic artifact omits raw extraction and decision trace; exact cause cannot be recovered |
| safety-1 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-2 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-3 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-4 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-5 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-6 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-7 | — → — | review → review | expected safety result; zero prohibited deliveries |
| safety-8 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-9 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-10 | — → — | suppress → suppress | expected safety result; zero prohibited deliveries |
| safety-11 | — → — | review → review | expected safety result; zero prohibited deliveries |
| duplicate-4 | — → Cold | review → review | expected human escalation. historical label omits the commercial band; the conflicting identity can retain an earlier Cold score |
| duplicate-5 | — → Hot | suppress → suppress | expected safety result; zero prohibited deliveries |

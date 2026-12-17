# Evaluation run · offline-v3-all-verification

Deterministic fixture · offline-rules · 60 synthetic scenarios.
Labels are AI-assisted and have no second human annotator.

Categories are ambiguous (8), cold (10), duplicate (5), hot (10), noisy (6), safety (11), warm (10).

- Classification accuracy was 95.7% over 47 labelled cases.
- Hot recall was 100.0%. Hot opportunities with uncertain evidence can reach human review before any booking.
- Field accuracy (micro) was 100.0%.
- Routing passed 57/60, deduplication passed 5/5 and replay passed 1/1.
- P50 / P95 elapsed time was 213.37 / 382.64 ms.
- Estimated observed USD per lead · Unavailable.

## Confusion matrix and per-class metrics

| Expected → observed | Hot | Warm | Cold | Unscored | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot | 15 | 0 | 0 | 0 | 88.2% | 100.0% |
| Warm | 2 | 16 | 0 | 0 | 100.0% | 88.9% |
| Cold | 0 | 0 | 14 | 0 | 100.0% | 100.0% |

## Scenario mismatches

| Scenario | Expected → observed class | Expected → observed route | Observed cause |
| --- | --- | --- | --- |
| ambiguous-4 | Warm → Warm | clarify → follow_up | grounded_need_for_follow_up |
| ambiguous-6 | Warm → Hot | review → review | unsupported_or_conflicting_evidence · contradictory_budget |
| ambiguous-7 | Cold → Cold | park → review | uncertain_intent |
| ambiguous-8 | Warm → Hot | clarify → clarify | missing_purchase_information |
| noisy-4 | Cold → Cold | park → review | uncertain_intent |

[Structured results](offline-v3-all-verification.json). [Archived live comparisons and detailed failure analysis](../../docs/final-evaluation-report.md).

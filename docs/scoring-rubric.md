# Scoring rubric

The rubric prioritizes a concrete problem and funded intent so a technology-services team spends consultation time where discovery can lead to scoped work. Authority and timing distinguish a buying decision from exploration. Alignment recognizes work the team can deliver.

| Signal | Points | Evidence required |
| --- | --- | --- |
| Business need /30 | 30 buy, 15 research, 5 other uncertain intent with stated need, 0 absent/support/unrelated | A described business problem, with intent grounded separately |
| Budget readiness /25 | 25 approved positive amount with named currency, 15 approval with incomplete amount/currency, 12 tentative, 0 none/unknown | Explicit funding language and amount/currency as separate fields |
| Timeline /20 | 20 within a month, 13 within a quarter, 5 later, 0 none/unknown | A concrete start horizon |
| Authority /15 | 15 decision maker, 7 influencer, 0 no authority/unknown | Evidence of who can approve |
| Service alignment /10 | 10 website, automation, CRM or analytics, 0 other/unknown | Requested deliverable maps to an approved service |

Budget contradictions with competing approval and no funding are zeroed absent an explicit correction and escalate for review. Other ungrounded values are cleared. Exact excerpts show where a field came from. Semantic correctness still requires evaluation.

Total bands are **Hot** at 75–100, **Warm** at 40–74, **Cold** at 0–39. A validated extraction starts at confidence 0.40, or 0.10 for fallback, then adds 0.12 for each evidenced core signal and subtracts 0.15 per blocking issue up to 0.60. Optional unsupported name, company and location evidence is dropped without a penalty. Clamp the result to [0, 1]. The initial automated qualification threshold is 0.70. Confidence expresses rule coverage and validation outcomes and has no calibrated probability interpretation.

## Routing and Hot-lead protection

Opt-out suppresses outreach. Sensitive requests, identity conflicts, invalid output and unsupported commercial evidence go to review. Missing channel consent blocks automation. Eligible incomplete purchase inquiries get one clarification turn with at most two questions. A provisional Hot lead stays visible for clarification or review. It gets booking options only with grounded scope, buying intent, a funding signal and sufficient confidence. Authorized Warm leads get an approved follow-up. Clearly Cold cases park, while low-confidence unknown intent goes to review.

On reply timeout, the score reflects available evidence. Hot and Warm go to review and Cold parks. Delivery rechecks consent, quiet hours and the rolling limit. [Measured Hot recall](final-evaluation-report.md)

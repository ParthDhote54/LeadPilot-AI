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

Total bands are **Hot** at 75–100, **Warm** at 40–74, **Cold** at 0–39. A validated extraction starts at confidence 0.40, or 0.10 for fallback, then adds 0.12 for each evidenced core signal and subtracts 0.15 per issue up to 0.60. Clamp the result to [0, 1]. The initial automated qualification threshold is 0.70. Confidence expresses rule coverage and validation outcomes and has no calibrated probability interpretation.

Opt-out first suppresses outreach. Sensitive requests, identity conflicts, invalid output and ambiguous evidence go to review. Missing channel consent blocks all automated actions. A qualified but uncertain Hot lead escalates. Eligible incomplete sales inquiries can receive one clarification turn with at most two questions. Hot gets verified simulated availability, Warm gets an approved follow-up template and Cold parks. On reply timeout the existing evidence and score remain conservative, with Warm or Hot escalated and Cold parked. Delivery repeats the consent check and enforces quiet hours and a rolling limit.

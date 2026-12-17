# Prewise submission audit

The candidate’s Final Submission Gate reproduces the original Prewise requirements, deliverables, scoring criteria, bonus opportunities and submission rules. The [requirements crosswalk](requirements-traceability.md) uses that wording. The evidence below records implementation and verification without assigning an employer score.

## Eight deliverables

| # | Official deliverable | Status | Artifact and boundary |
| ---: | --- | --- | --- |
| 1 | Code: public GitHub repository with README (setup, architecture, assumptions, how to run). | Ready | [Public GitHub repository](https://github.com/ParthDhote54/LeadPilot-AI), [README](../README.md), [startup evidence](verification.md). |
| 2 | Workflow diagram: sources, agents, CRM, scoring, routing, handover and failure paths. | Ready | [Workflow and failure-path diagrams](architecture.md). |
| 3 | Prompt pack: all prompts and schemas, versioned, with design notes. | Ready | [Prompt pack](prompt-pack.md) links extraction V1–V3, input/output contracts, evidence validation and approved message templates. |
| 4 | Scoring rubric: a one-page definition of Hot, Warm and Cold with signals and weights. | Ready | [Scoring rubric](scoring-rubric.md). |
| 5 | Evaluation report: dataset description, metrics, comparison table, failure analysis. | Ready | [Historical 60-scenario live and fixture report](evaluation-report.md), [fresh 29-scenario comparison](final-evaluation-report.md) and [submission-gate fixture report](../evaluation/results/offline-v3-all-verification.md). |
| 6 | Mini PRD (1–2 pages): users, what is automated versus handed to humans, success metrics, risks. | Ready | [Mini PRD](mini-prd.md). |
| 7 | Demo video (3–5 minutes): one hot, one warm and one cold lead end to end, plus one adversarial case. | Recording and video link pending | [Four-minute recording plan](demo-script.md), [verified demo outcomes](verification.md) and [actual screenshots](screenshots). |
| 8 | Reflection (half page): limitations, cost and latency, what you would do next. | Ready | [Reflection](reflection.md). |

## Seven scoring criteria

| Official criterion | Points available | Evidence for the evaluator | Boundary |
| --- | ---: | --- | --- |
| Workflow and agent design | 15 | [Workflow diagrams](architecture.md), [LangGraph nodes](../backend/app/workflows/qualification.py), [source walkthrough](interview-walkthrough.md). | Modular monolith with a low-volume worker and simulator adapters. |
| Qualification and scoring quality | 20 | [V3 prompt and evidence schema](prompt-pack.md), [rubric](scoring-rubric.md), [fresh live comparison](final-evaluation-report.md). | Semantic interpretation remains fallible. Routing reached 86.2% on the fresh evaluation. |
| Evaluation rigor | 20 | [Category minimums and required metrics](requirements-traceability.md#evaluation-requirements), [historical 60-case results](evaluation-report.md) and [label-first paired comparison](final-evaluation-report.md). | Artificial inputs and AI-assisted labels have no second human annotation. Historical provider failures and label ambiguities remain visible. |
| CRM, routing and reliability | 15 | [CRM and outbox diagrams](architecture.md), [reliability code and tests](requirements-traceability.md#reliability-requirements), [gate verification](verification.md). | External messaging and live calendar providers remain unconfigured. |
| Guardrails and compliance | 10 | [Security review](security-review.md), [guardrail crosswalk](requirements-traceability.md#guardrails), [no-outbound checks](final-evaluation-report.md). | Synthetic-data demonstration with bounded lexical safeguards, shared operator credentials and regex masking. Production data governance is future work. |
| Product thinking | 10 | [Mini PRD](mini-prd.md), [scoring rubric](scoring-rubric.md), [operator and candidate walkthrough](interview-walkthrough.md). | Success metrics require a prospective pilot before claiming actual business lift. |
| Code, documentation and demo | 10 | [Public repository](https://github.com/ParthDhote54/LeadPilot-AI), [verification](verification.md), [screenshots](screenshots), [demo case sequence](demo-script.md). | The video recording and link are pending. Docker Compose startup is unverified. |
| **Total** | **100** | Employer assessment only. | |

## Bonus opportunities

The original bonus is up to 10 points in total. No points are claimed here.

| Official opportunity | Status | Evidence |
| --- | --- | --- |
| Real Instagram or WhatsApp integration | Pending | [Instagram-style ingress](webhooks.md) supports simulated payloads. Neither live channel is integrated. |
| Observability traces (Langfuse/LangSmith) | Partial | [Opt-in metadata-only LangSmith exporter](../backend/app/core/telemetry.py) and [persisted workflow timeline](screenshots/workflow.jpg). Hosted LangSmith traces were not verified. |
| Multilingual handling | Verified for exercised examples | [Synthetic multilingual cases](../evaluation/datasets/lead-scenarios-holdout-v2.json) and [live case audit](final-evaluation-report.md). Spanish and code-switched text were exercised, with misses reported. |
| A simple dashboard | Verified | [React workspace](../frontend/src/App.tsx) and [live local screenshot](screenshots/submission-gate.jpg). |
| A feedback loop where human outcomes improve scoring | Partial | [Accepted review feedback and export](../backend/app/api/main.py). Operator labels and scores are advisory evidence for future rubric changes. No scoring weights are updated automatically. |

## Submission rules

| Official rule | Status and evidence |
| --- | --- |
| Where the brief is open, state your assumptions in the README and defend them. | Ready. [Scope and assumptions](../README.md#assumptions-and-boundaries) explains simulated providers, authority separation, identity, opt-out and evaluation limits. |
| AI coding assistants are allowed. Disclose how you used them and be ready to explain every design decision. | [Disclosure](ai-assistance-disclosure.md) and [candidate walkthrough](interview-walkthrough.md) are ready. Candidate review and explanation remain personal submission steps. |
| Submit by the deadline with links to the repository, video and documents. | Pending video recording and final form authorization. Use the deadline from the invitation. [Checklist](submission-checklist.md). |
| Use meaningful commit messages. | Separate public commits capture implementation, evaluation and the submission audit. [History provenance](security-review.md#publication-review). |

The submission gate leaves historical benchmark artifacts intact. The [verification record](verification.md) contains the clean native startup and demo evidence and the Docker boundary.

# Thirty-minute technical walkthrough

| Time | Focus | Explain from the implementation |
| --- | --- | --- |
| 0–4 min | Product scope | Why speed, identity and safe handover matter. Show a Hot cohort and a commercially Hot case that cannot send. |
| 4–9 min | Persistence | Trace DTO normalization, composite receipt uniqueness, verified identity matching, conflict handling and ORM migrations. Contrast the source identity with conversation identity. |
| 9–14 min | Graph and model | Walk conditional edges, repair bounds, redaction, structured extraction and why action authority lives in deterministic code. Show a provider error’s provisional score and route. |
| 14–19 min | Delivery and lifecycle | Draw transaction boundaries, the worker lease, quiet hours, rolling reservations and booking confirmation. Explain provider idempotency using a lost acknowledgement and the non-idempotent case. |
| 19–25 min | Evaluation | Explain independent labels, frozen split, duplicate aggregation, Unscored observations, class metrics, token accounting and rate-limit confounding. Identify the ambiguous-8 label issue. |
| 25–30 min | Trade-offs | Show testing on both dialects, trace allowlist and reviewer audit. Discuss per-lead concurrency, authentication, retention and live provider obligations. |

Useful starting points are [workflow persistence](../backend/app/application/workflow.py), [graph definition](../backend/app/workflows/qualification.py), [outbox](../backend/app/application/outbox.py) and [evaluation evidence](evaluation-report.md).

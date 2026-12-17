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

## Candidate source walkthrough

| Source | Decision to explain |
| --- | --- |
| [API and simulator](../backend/app/api/main.py) | Ingress returns a durable receipt quickly. Stronger identity proof comes from the upstream adapter. Operator endpoints use a distinct key. |
| [Events and safety](../backend/app/domain/events.py) | Normalize the two channel shapes, retain stable delivery identifiers, check opt-out before model execution and redact input before the provider call. Regex protections have language and context limits. |
| [Identity repository](../backend/app/repositories/sql.py) | Merge only using verified keys. Independent source IDs remain visible. A conflict is a review problem, even when outreach would be commercially attractive. |
| [Versioned prompts](../backend/app/prompts/qualification.py) and [model adapter](../backend/app/integrations/qualification.py) | V2 returned relevant fields with absent evidence keys. V3 names the quote slots and explains service and intent separately. The adapter accepts source normalization while retaining original redacted evidence. |
| [Scoring and routing policy](../backend/app/domain/policy.py) | Explain why 75 commercial points can coexist with clarification, why unsupported optional metadata does not block outreach, and why conflicting commercial evidence still goes to review. |
| [LangGraph workflow](../backend/app/workflows/qualification.py) and [persistence](../backend/app/application/workflow.py) | Graph nodes expose decision reasons. Receipt claims, CRM updates, audit events and outbox creation use transactional boundaries. A crashed worker can rerun an extraction before it commits a receipt. |
| [Delivery outbox](../backend/app/application/outbox.py) and [simulation](../backend/app/integrations/simulation.py) | Distinguish acknowledgement loss from failure to deliver, bounded retries from operator recovery, and a duplicate provider record from an ambiguous outcome that must be quarantined. |
| [Persistence and migration](../backend/app/infrastructure/db.py) and [Alembic revision](../backend/alembic/versions/0001_initial_schema.py) | Use uniqueness, durable states and named foreign keys to support replay and identity consistency. The audit changes did not require a schema migration. |
| [Paired evaluator](../evaluation/scripts/paired.py) and [audit report](final-evaluation-report.md) | The old holdout became diagnostic. Explain the commit-before-run freeze, alternating request order, turn-level routing, provisional fallback and model-call coverage. |
| [React operator workspace](../frontend/src/App.tsx) | Show a concrete policy reason next to the commercial score plus a source-grounded timeline. Demonstration data, deterministic fixtures and live benchmark metrics have separate labels. |

For the interview, prepare one example in which suppression wins over a strong commercial score, one genuine V3 failure and one trade-off you would revisit before deploying a real messaging provider.

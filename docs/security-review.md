# Security review

This review covers the committed application and synthetic-data environment. The executable evidence includes authentication, validation, request limits, prompt injection, identity collision, lost acknowledgements, deferral, replay, opt-out and concurrency tests.

| Surface | Implemented control | Remaining exposure |
| --- | --- | --- |
| Ingress | Separate webhook and operator keys, constant-time comparison, body size cap, strict schemas, per-actor rate limit and durable receipt ID | Shared keys lack per-channel cryptographic verification and per-user operator roles. Put a trusted adapter and network edge in front of production. |
| Model trust | Model sees a separate instruction message and a bounded redacted conversation. Schema and evidence checks apply. The model cannot call tools, change scoring or authorize a send. | Literal matching cannot prove enum semantics. Regex detectors and redaction can miss identifiers and variants. Use synthetic data in this environment. |
| Contact ownership | Only adapter-attested identifiers merge across channels. Competing verified identifiers create review. Unverified contact cannot replace stored verified details. | Direct use of a trusted ingest credential can assert ownership. Restrict credentials and verify contact ownership upstream. |
| Delivery and consent | Immediate persisted opt-out, cancellation, final dispatch consent check, rolling cap, accepted-ledger reconciliation and idempotency keys | Already-in-flight messages cannot be recalled. External delivery needs explicit reconciliation and provider idempotency evidence. |
| Secrets | Runtime environment and example placeholders, ignored local configuration, no key required for dashboard bundles, no raw provider errors in logs | Production needs a secret manager, access rotation, ingress TLS and access audit. |
| Operator privacy | Redacted audit details and opt-in LangSmith allowlist. HTTP validation does not echo payload values. | Raw synthetic receipts and contact fields are stored in CRM. Encryption, per-user data access, retention and erasure are future work. |
| Fault controls | Disabled in production and reachable through operator auth only when enabled. Production also requires a configured Gemini provider. | Any local developer with access to the development operator route can affect that demonstration worker. |
| Audit retention | Correlation timeline and reviewer event inserts are exposed through read APIs | The relational audit is not independently immutable. Use external append-only retention for real compliance requirements. |

No real prospect records, external meetings or messaging credentials were used. The artifact scan found no matching credential material in tracked source, Git history or the compiled dashboard. On December 17, 2026, `pip-audit` reported no known advisories for 70 pinned Python dependencies and `npm audit --omit=dev` reported zero for the frontend runtime dependency scope. A third-party penetration test remains outside the recorded checks. [Verification](verification.md).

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

At the submission gate, the masked-audit regression verified that synthetic email and phone values are removed from audit input. Handoff regressions verified that human-transfer requests, lawyer escalation and directed abuse create review without model use or outreach. The native four-case demo uses a separate local SQLite database, and committed artifacts contain only synthetic records. The credential scan checks known patterns and configured environment values. It does not prove absence of arbitrary secret formats, and screenshot privacy requires visual inspection.

## Publication review

The publication scan covered every reachable historical file version and commit message, the indexed files and available compiled frontend assets. It checked recognizable secret formats, configured credential values, generated artifacts, and whether email addresses in evaluation data use synthetic domains. The application screenshots were inspected for visible private data. The only environment file in Git is the placeholder configuration template.

Publication uses the account's GitHub noreply address in author and committer metadata. The public history preserves the original commit trees, messages, timestamps and ancestry. The original hashes in immutable evaluation and verification artifacts correspond to these public commits.

| Evidence | Audited local revision | Public revision |
| --- | --- | --- |
| Frozen paired-evaluation labels | `e2a590d` | [`0ad1cd9`](https://github.com/ParthDhote54/LeadPilot-AI/commit/0ad1cd93d82d8321cadf11f004af96b5167befd0) |
| Clean native verification archive | `c4bed52` | [`625c736`](https://github.com/ParthDhote54/LeadPilot-AI/commit/625c736f70723a8bc2f28386cff7de3b9af4e76d) |
| Final submission audit baseline | `4cc09b3` | [`b6d7995`](https://github.com/ParthDhote54/LeadPilot-AI/commit/b6d7995a06fad289e09794fa0395464ffcffe172) |

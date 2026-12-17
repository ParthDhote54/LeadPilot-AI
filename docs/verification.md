# Verification record

## Final Prewise submission gate

The native verification used a clean archive of commit `c4bed52`, with a new Python venv, a separate SQLite database and a separate frontend install. The README startup sequence passed with Python 3.14.2 and Node.js 24.13.0. Only the loopback ports were changed to 8012 for Uvicorn and 5182 for Vite to preserve the existing workspace.

| Gate | Observed evidence |
| --- | --- |
| Native backend | Fresh `python -m venv`, pinned `pip install`, and `pip check` succeeded. Alembic upgraded an empty database and reported no schema drift. Seeding created nine synthetic leads. Uvicorn startup and health through the Vite proxy succeeded in offline simulation mode. |
| Native frontend | Fresh `npm ci`, TypeScript/Vite production build, and Vite dev-server launch passed. The browser displayed all four completed demonstration paths. [Actual captured dashboard](screenshots/submission-gate.jpg). |
| Four demo scenarios | Hot 100 reached Booked with a simulated Google Meet reference and receipt replay. Warm 64 reached Follow-up Sent with one CRM-specific template. Cold 10 parked with no outbound action. The adversarial case reached Handed Over with no model call or outbound action. [Sanitized HTTP outcomes](../evaluation/results/submission-gate-demo.json). |
| Final regressions | **36/36 SQLite and 36/36 PostgreSQL 18.7** tests passed. New checks cover an explicit request for a person, lawyer escalation, directed abuse and unknown low-confidence intent with masked audit input. [Final reliability artifact](../evaluation/results/reliability-submission-gate.json). |
| Full deterministic evaluation | All 60 original labelled scenarios completed through the native snapshot. Classification 95.7%, Hot recall 100%, routing 57/60, deduplication 5/5, replay idempotency 1/1 and no prohibited delivery in all 12 labelled no-outbound checks. Zero Gemini calls. [Readable run report](../evaluation/results/offline-v3-all-verification.md) · [Structured output](../evaluation/results/offline-v3-all-verification.json). |
| Docker | `docker compose config --quiet` passed. The Docker Desktop Linux engine returned HTTP 500 from its version endpoint and the system drive had about 0.39 GiB available. Container startup remains unverified. No unrelated data was deleted. |
| Public artifact hygiene | The tracked source, committed history and compiled dashboard passed the credential pattern scan. The browser screenshot and native evidence contain only synthetic records and no tokens. Runtime databases, local configuration and logs are ignored. [Privacy audit](security-review.md). |

The 60-case runner reported three route disagreements without changing labels. A sufficiently grounded Warm lead received follow-up in `ambiguous-4` where the label expected clarification. The strengthened low-confidence guard sent `ambiguous-7` and `noisy-4` to human review where the labels expected parking. The archive created before the line-ending rule used Windows CRLF. Its raw file fingerprint is retained in the run JSON, and the parsed labels match the repository corpus exactly. [Historical live and fixture results](evaluation-report.md) and the [fresh 29-case live comparison](final-evaluation-report.md) remain separate, unchanged experiments.

## Final quality audit

The final implementation passed 32 tests on SQLite and 32 on PostgreSQL 18.7. The suite covers grounded evidence, routing reasons, unsupported optional metadata, a Hot score with missing funding, transient retry exhaustion and operator recovery in addition to the original workflows. The SQLite migration and Alembic drift check passed without a schema change. TypeScript and Vite production builds passed.

The existing native demo database was retained. Browser verification submitted a synthetic lead that received a Hot classification but entered clarification because funding was missing. The decision view displayed that reason. Evaluation Studio displayed the completed 29-case V3 artifact as Live Gemini. [Routing decision screenshot](screenshots/routing-audit.jpg) · [Live evaluation screenshot](screenshots/fresh-evaluation.jpg) · [Final JUnit-derived results](../evaluation/results/reliability-final.json).

Compose configuration validated again. Docker Desktop returned HTTP 500 when listing the LeadPilot images and services. The system drive reported about 0.2 GB free. Container startup remains unverified. No files, volumes or databases were deleted to make space. The native setup and PostgreSQL test path remain verified.

## Initial delivery verification

Verification took place on December 17, 2026 using Python 3.14.2, Node.js 24.13.0, SQLAlchemy 2.0.59, FastAPI 0.168.1, LangGraph 1.3.4 and langchain-google-genai 4.6.0.

| Check | Evidence |
| --- | --- |
| FastAPI startup and health probe | Uvicorn ran locally, returned readiness and served the seeded workspace at the Vite preview URL. The browser displayed 9 synthetic leads, 2 Hot leads, 1 booking and 1 open review on the captured overview. |
| SQLite and PostgreSQL workflows | 26 tests passed on SQLite and 26 passed on temporary PostgreSQL 18.7 schemas. Alembic applied the schema for every fixture. SQLite also passed a separate upgrade, schema check, downgrade and re-upgrade. [JUnit-derived outcomes](../evaluation/results/reliability.json). |
| Workflow entry points | Tests exercised actual webhooks and workers for ingest, replay, verified cross-channel identity and collisions, clarification and timeout, booking, consent, opt-out, injection, model failures, transaction rollback and delivery recovery. |
| Frontend | `npm run build` passed. Browser checks exercised the seeded dashboard, synthetic submission, persisted timeline, evaluation filtering and the mobile layout at 390 CSS pixels. The final browser check sent a clarification case and four concurrent replays that all reused the original receipt. [Pipeline](screenshots/pipeline.jpg) · [Workflow](screenshots/workflow.jpg). |
| Evaluation | 60 frozen synthetic scenarios. Full and paced live Gemini artifacts preserve provider errors. The offline run exercises application behavior separately. [Benchmark report](evaluation-report.md). |
| Compose | Configuration validated with `docker compose config --quiet`. Docker pulled PostgreSQL and installed the pinned Python dependencies in the Linux build. The build returned an unexpected EOF during image export while the system drive reported no free space. Container startup remains unverified. Native API startup and separate PostgreSQL integration tests passed. |
| Secret and dependency hygiene | Repository and build-output scans found no matching credential material. `pip-audit` reported no known advisories for 70 pinned Python dependencies. `npm audit --omit=dev` reported zero advisories. See the [security review](security-review.md). |

## Submission checks

The official requirements supplied in the Final Submission Gate are mapped in the [traceability matrix](requirements-traceability.md) and [submission audit](submission-audit.md). Record the walkthrough using the [demo script](demo-script.md), review the AI assistance disclosure, and publish or submit only after candidate authorization. [Final checklist](submission-checklist.md)

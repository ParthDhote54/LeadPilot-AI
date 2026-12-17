# Verification record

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

The employer handout was not separately supplied. Review the [traceability map](requirements-traceability.md) against it before submission. Record the walkthrough using the [demo script](demo-script.md), review the AI assistance disclosure, and publish or submit only after candidate authorization.

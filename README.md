# LeadPilot AI

**Evidence-backed lead qualification, CRM routing, and delivery recovery**

AI engineering portfolio project by [Parth Dhote](https://github.com/ParthDhote54), built for the Prewise Digital AI Workflows assignment.

LeadPilot brings website and Instagram-style inquiries into one CRM. Gemini proposes qualification fields with source quotes. The application validates the evidence, calculates a deterministic score, and applies consent and routing rules before any follow-up or simulated booking. Operators can inspect decisions, take ownership of reviews, and recover failed work.

[Run locally](#start-locally) · [Measured results](#live-gemini-v1-vs-v3) · [Screenshots](#application-screenshots) · [Assignment documents](#assignment-documents)

[Open the hosted demo](https://leadpilot-ai-7zz.pages.dev/) · [Watch the 4:30 demo video](https://drive.google.com/file/d/13Z5Qq_OSwSeqSTUr2AY0LfS2Owigby9Q/view?usp=sharing) · [Release verification](docs/hosting.md) · [Nine-page recording guide](docs/demo-recording.md)

## Live Gemini V1 vs V3

**V3 improved classification accuracy by 24.0 percentage points and end-to-end routing by 37.9 points** on the same paired holdout.

Both contracts used Gemini 3.1 Flash-Lite on 29 frozen, AI-assisted synthetic scenarios. Of those, 25 were eligible for commercial classification. Routing includes safety cases and provider failures.

| Contract | Classification accuracy | Hot recall | End-to-end routing | Structurally valid model calls |
| --- | ---: | ---: | ---: | ---: |
| V1 original prompt | 68.0% | 72.7% | 48.3% | 26/30 |
| V3 evidence-first | **92.0%** | **90.9%** | **86.2%** | 27/33 |

V3 passed all six no-outbound checks. It reached the 90% classification target, while routing remained below 90%. The [paired report](docs/final-evaluation-report.md) includes provider failures, latency, exact denominators, and the four routing misses.

### Deterministic fixture and archived live runs

The **60-scenario deterministic fixture** exercised the complete application workflow without a model call. The submission-gate rerun measured 95.7% classification accuracy, 100% Hot recall, and 57/60 correct routes. [Fixture report](evaluation/results/offline-v3-all-verification.md)

The [historical evaluation report](docs/evaluation-report.md) preserves the original V1/V2 live results, provider failures, and deterministic checks. Its [60-scenario corpus](evaluation/datasets/lead-scenarios-v1.json) meets the assignment’s seven category minimums. The paired live results above come from a separate 29-scenario holdout.

## Application screenshots

![Public LeadPilot dashboard displaying the dated read-only recording snapshot](docs/screenshots/hosted-dashboard.jpg)

![Public Evaluation Studio comparing the archived live Gemini V1 and V3 runs](docs/screenshots/hosted-evaluation.jpg)

<details>
<summary>Published booking, reliability and local views</summary>

![Public booking page showing the persisted simulated consultation](docs/screenshots/hosted-booking.jpg)

![Public Reliability Lab showing the persisted simulated delivery failure](docs/screenshots/hosted-reliability.jpg)

![Polished local dashboard showing live synthetic pipeline metrics](docs/screenshots/release-dashboard.jpg)

![Local Evaluation Studio comparing the actual live Gemini V1 and V3 runs](docs/screenshots/release-evaluation.jpg)

</details>

<details>
<summary>Audited demo cases, scoring and action authorization</summary>

![Audited dashboard showing Hot, Warm, Cold and adversarial demo cases](docs/screenshots/submission-gate.jpg)

![Grounded score components and a Hot lead routed to clarification](docs/screenshots/routing-audit.jpg)

</details>

<details>
<summary>Workflow execution and audit timeline</summary>

![Persisted workflow nodes, action history, and timings](docs/screenshots/workflow.jpg)

</details>

<details>
<summary>Live evaluation comparison</summary>

![Evaluation Studio with the completed 29-scenario V1 live Gemini baseline](docs/screenshots/fresh-evaluation-v1.jpg)

![Evaluation Studio with the completed 29-scenario V3 live Gemini run](docs/screenshots/fresh-evaluation.jpg)

</details>

<details>
<summary>Reliability Lab and failed delivery</summary>

![Reliability Lab showing an injected synthetic delivery failure in the dead-letter queue](docs/screenshots/reliability-lab.jpg)

</details>

## Engineering design

- **Intake and identity.** FastAPI normalizes website and Instagram-style payloads. Adapter-verified identifiers link leads across channels, and receipt IDs make replay idempotent.
- **Qualification and policy.** LangChain validates Gemini’s structured fields and quotes. LangGraph coordinates extraction, clarification, scoring, routing, and handover. Code owns the score, consent, and action authorization.
- **Persistence and recovery.** SQLAlchemy persists CRM transitions and a transactional outbox. The worker records retries, reconciles idempotent delivery, and surfaces ambiguous cases for review. React displays the evidence and audit trail.

[Workflow and failure-path diagrams](docs/architecture.md) · [Reliability and verification evidence](docs/verification.md)

## Start locally

### Local Python and Node

The verified native setup uses Python 3.14 and Node.js 24. From the repository root in PowerShell:

```powershell
python -m venv .venv
$env:LEADPILOT_MODEL_MODE = 'offline'
$env:LEADPILOT_QUIET_START = '0'
$env:LEADPILOT_QUIET_END = '0'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_demo
.\.venv\Scripts\python.exe -m uvicorn backend.app.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

On macOS or Linux, use `.venv/bin/python` and `export` the same three variables. In a separate terminal, from the repository root:

```sh
cd frontend
npm ci
npm run dev
```

Open [the dashboard](http://localhost:5173) or [the API documentation](http://localhost:8000/api/docs). The default database is local SQLite. Set `LEADPILOT_DATABASE_URL` before running Alembic to use PostgreSQL. If the default ports are occupied, configure `LEADPILOT_PROXY_TARGET` for the alternate backend port and use `npm run dev -- --port <port>`.

The offline demo works without API credentials. For live extraction, set `LEADPILOT_MODEL_MODE=gemini` and supply `GEMINI_API_KEY` through the process environment or an untracked `.env` file. V3 is the default prompt. Fault injection is confined to development. [Configuration template](.env.example)

### Docker Compose

Docker Compose configuration passed static validation. **Container startup remains unverified** after local Docker engine errors and insufficient system-drive space. Native startup and separate PostgreSQL integration tests passed.

```sh
docker compose up --build
docker compose run --rm backend python -m scripts.seed_demo
```

The Compose dashboard is configured for port 8080. [Infrastructure verification](docs/verification.md)

## Try the four demo cases

Use [the demo script](docs/demo-script.md) to book a synthetic Hot consultation, send the approved Warm follow-up, park a Cold lead, and check the human handover for an adversarial message. The [gate evidence](evaluation/results/submission-gate-demo.json) records each verified outcome.

## Verify or reproduce

```sh
python -m pytest -q backend/tests
python -m evaluation.scripts.run --mode offline --variant v3 --partition all --tag development-audit
python -m evaluation.scripts.paired --interval 4.5 --tag reproduction
python -m scripts.verify_artifacts
cd frontend
npm run build
```

Use the activated virtual environment or its direct Python path. Set `LEADPILOT_TEST_POSTGRES` to an isolated PostgreSQL database to rerun the tests against temporary schemas. Use a fresh evaluation tag for each run. The fixture runner writes JSON and Markdown. The paired runner saves live attempt-level JSON and requires Gemini credentials.

## Repository layout

| Location | Responsibility |
| --- | --- |
| `backend/app/api`, `domain`, `core` | Webhooks, HTTP contracts, policy, configuration, and telemetry |
| `backend/app/application`, `workflows` | Receipt processing, use cases, transactional outbox, and LangGraph |
| `backend/app/infrastructure`, `repositories`, `integrations`, `prompts` | Persistence, provider adapters, and versioned prompts |
| `backend/alembic`, `backend/tests` | Migrations and workflow verification |
| `frontend` | React and TypeScript operator workspace |
| `evaluation`, `docs`, `scripts` | Datasets, result artifacts, assignment material, and tooling |

## Assumptions and boundaries

- **Booking and delivery use synthetic providers.** The consultation conversation reserves a persisted simulated slot and returns a synthetic Google Meet reference. Outbound messages are recorded in the local simulated delivery ledger.
- Channel adapters attest email or phone ownership. Unverified contact details and names cannot merge leads by themselves.
- Application policy governs classification and consent. Clarification preserves uncertainty, and an unqualified lead can park without outreach.
- Opt-out blocks newly authorized sends after commit. A real external provider would require reconciliation for messages already in flight.
- The demo uses synthetic data and supports separate webhook and operator keys. Production use requires per-user authorization, channel signature verification, retention controls, and independent audit storage.

## Assignment documents

| Deliverable | Direct link |
| --- | --- |
| Code and README | [Repository setup](#start-locally) |
| Workflow diagram | [Architecture and failure paths](docs/architecture.md) |
| Prompt pack | [Versioned prompts, schemas, and design notes](docs/prompt-pack.md) |
| Scoring rubric | [Hot, Warm, and Cold scoring](docs/scoring-rubric.md) |
| Evaluation report | [Paired live results and failure audit](docs/final-evaluation-report.md) · [Historical report](docs/evaluation-report.md) |
| Mini PRD | [Users, scope, metrics, and risks](docs/mini-prd.md) |
| Demo video | [Watch the 4:30 demo video](https://drive.google.com/file/d/13Z5Qq_OSwSeqSTUr2AY0LfS2Owigby9Q/view?usp=sharing) · [Recording script](docs/demo-script.md) |
| Reflection | [Limitations, latency, cost, and next steps](docs/reflection.md) |

[Official requirements crosswalk](docs/requirements-traceability.md) · [Submission audit](docs/submission-audit.md) · [Security review](docs/security-review.md) · [AI assistance disclosure](docs/ai-assistance-disclosure.md) · [Candidate walkthrough](docs/interview-walkthrough.md) · [Submission checklist](docs/submission-checklist.md)

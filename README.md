# LeadPilot AI

**Reliable agentic lead qualification and automation**

Prewise Digital AI Engineer (AI Workflows) take-home · Parth Dilip Dhote · B.Tech CSE, IIIT Bhopal, 2027

LeadPilot brings website and Instagram-style inquiries into one CRM. It extracts evidence from conversations, asks for missing information, scores readiness and routes leads to follow-up, a simulated consultation or a human. The dashboard shows the supporting evidence, current authorization, retries and model failures behind each decision.

**Gemini extracts. The application authorizes.** LangChain validates structured extraction. LangGraph coordinates explicit nodes. Code owns identity matching, scoring, consent, outreach limits, routing and booking. A transactional outbox makes retries visible. An operator can claim a review, add corrections and inspect the original record.

![Seeded LeadPilot pipeline dashboard](docs/screenshots/pipeline.jpg)

[Workflow timeline screenshot](docs/screenshots/workflow.jpg) · [Routing decision screenshot](docs/screenshots/routing-audit.jpg) · [Live evaluation screenshot](docs/screenshots/fresh-evaluation.jpg) · [Final evaluation](docs/final-evaluation-report.md) · [Submission audit](docs/submission-audit.md)

## Fresh paired live evaluation

Both extraction contracts ran on the same 29 label-first synthetic scenarios, with 25 cases eligible for commercial classification.

| Contract | Classification accuracy | Hot recall | End-to-end routing | Structurally valid model calls |
| --- | ---: | ---: | ---: | ---: |
| V1 original prompt | 68.0% | 72.7% | 48.3% | 26/30 |
| V3 evidence-first | 92.0% | 90.9% | 86.2% | 27/33 |

V3 recovered six provider errors and routed all six no-outbound checks without prohibited delivery. It reached the 90% classification target. Routing remained below 90%. The [case-by-case audit](docs/final-evaluation-report.md) records every mismatch and distinguishes deliberate review from qualification failures.

## Historical results

| Run | Scenarios | Classification accuracy | Hot recall | Routing accuracy |
| --- | ---: | ---: | ---: | ---: |
| Gemini v1, paced held-out | 40 | 78.1% | 100% | 50.0% |
| Gemini v2, paced held-out | 40 | 43.8% | 10.0% | 32.5% |
| Deterministic application fixture | 60 | 95.7% | 100% | 98.3% |

Gemini often returned valid fields without quote evidence, causing the validator to withhold automatic actions. The offline fixture measures deterministic workflow behaviour. The historical corpus is now diagnostic and its [original report](docs/evaluation-report.md) remains available. See the [paired live evaluation](docs/final-evaluation-report.md) for V1 versus V3 on the newly frozen holdout.

## Start locally

### Docker Compose and PostgreSQL

The Compose configuration passes static validation. Actual container startup remains unverified because the local Docker engine returned errors and the system drive had about 0.2 GB available. The native setup below was verified.

```sh
docker compose up --build
```

Open [the dashboard](http://localhost:8080). The API serves [OpenAPI documentation](http://localhost:8000/api/docs). Compose starts PostgreSQL, runs Alembic, starts the backend and serves the compiled frontend.

Use offline mode for a repeatable synthetic workspace. Configure it before starting the stack, then populate the sample scenarios in a second terminal.

```sh
docker compose run --rm backend python -m scripts.seed_demo
```

Use `LEADPILOT_MODEL_MODE=offline` for predictable synthetic demonstrations or set `GEMINI_API_KEY` through your local environment or untracked `.env` to use Gemini. `auto` uses Gemini when a key is present and the explicitly labelled offline extractor otherwise. `gemini` requires credentials. The default extraction contract is V3 with Gemini 3.1 Flash-Lite. Quiet hours default to 20:00–08:00 Asia/Kolkata. Equal start and end values disable quiet hours for deterministic local demos. Enable fault injection only in development. See [example settings](.env.example).

### Local Python and Node

Verified environment uses Python 3.14 and Node.js 24. Use `python -m venv .venv` and activate the environment for your shell. Run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python -m alembic -c backend/alembic.ini upgrade head
python -m scripts.seed_demo
python -m uvicorn backend.app.api.main:app --port 8000 --no-access-log
```

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The default database is the local `leadpilot.db`. For PostgreSQL or a Supabase PostgreSQL connection, set `LEADPILOT_DATABASE_URL` before running Alembic. Local examples use shared API keys when configured. Production settings require distinct secrets and PostgreSQL, disable the simulators and documentation routes, and reject fault injection. The provided Compose file is for local development.

## Try the lifecycle

1. Open **Conversations**, submit the Hot sample and watch the receipt become processed. Replay it to see the same receipt.
2. Select an offered slot and send the generated `SLOT …` message. Send `CONFIRM`. The system reserves a synthetic slot and returns a clearly labelled simulation.
3. Use a fresh sender and submit **Clarification**. The workflow asks at most two questions. Reply in the same conversation with budget, timeline and authority to requalify.
4. Use **Human request** or **Prompt injection** to create a review. Submit **Opt out** on an existing conversation to suppress later contact immediately.
5. Enable development faults and use **Reliability lab** to simulate a delivery failure or lost acknowledgement. Use the development clock and inspect the queue and timeline.

See [webhook payloads](docs/webhooks.md), [demo script](docs/demo-script.md) and [interview walkthrough](docs/interview-walkthrough.md).

## Verify or reproduce

```sh
python -m pytest -q backend/tests
python -m evaluation.scripts.run --mode offline --partition all --tag development-audit
python -m evaluation.scripts.paired --interval 4.5 --tag reproduction
python -m evaluation.scripts.final_report
python -m scripts.verify_artifacts
cd frontend
npm run build
```

Set `LEADPILOT_TEST_POSTGRES` to an isolated PostgreSQL database and rerun the test command to create and remove a temporary schema per test. The test user needs schema creation privileges in that database. Use a new tag for each reproduction to preserve existing artifacts. The live artifacts include separate provider errors, token telemetry, classification coverage, policy reasons and end-to-end routing outcomes. [Evaluation methodology and results](docs/final-evaluation-report.md)

## Repository layout

| Location | Responsibility |
| --- | --- |
| `backend/app/api` | Webhooks, HTTP contracts and operator endpoints |
| `backend/app/domain`, `backend/app/core` | Pydantic types, policy, settings, clock and telemetry |
| `backend/app/application`, `backend/app/workflows` | Use cases, provider ports, worker, outbox and LangGraph |
| `backend/app/infrastructure`, `repositories`, `integrations`, `prompts` | Persistence, adapter implementations and versioned prompts |
| `backend/alembic`, `backend/tests` | Migrations and workflow verification |
| `frontend` | React and TypeScript operator workspace |
| `evaluation` | Frozen corpus, runner, JSON results and report generation |
| `docs`, `scripts` | Architecture, product material, screenshots and reproducible demo |

## Boundaries

Booking and outbound delivery use synthetic providers. Identity ownership is attested by the authenticated adapter. Opt-out blocks new automated sends after commit, subject to any submission already in flight externally. The audit records application events but has no independent tamper-resistant storage. Demo authorization uses two shared keys and one workspace. In production, add per-user authorization, verified channel signatures, upstream contact verification, explicit data retention and reconciliation for real downstream providers.

Read [architecture](docs/architecture.md), [scoring](docs/scoring-rubric.md), [product scope](docs/mini-prd.md), [security review](docs/security-review.md), [reflection](docs/reflection.md) and [AI assistance disclosure](docs/ai-assistance-disclosure.md).

The [submission audit](docs/submission-audit.md) records the engineering evidence and the unresolved official-assignment crosswalk.

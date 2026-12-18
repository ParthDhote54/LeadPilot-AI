# Hosted demonstration

Cloudflare Pages serves the React frontend. Render Free runs FastAPI with a single in-process worker, and a dedicated Neon PostgreSQL project holds synthetic records. The database and application access keys are stored in the LeadPilot Render secret store. The browser receives only the public API origin.

[Public demo](https://leadpilot-ai-7zz.pages.dev/) · [API health](https://leadpilot-ai-api.onrender.com/api/health) · [Recording guide](demo-recording.md)

## Release verification

| Check | Result |
| --- | --- |
| Local SQLite and PostgreSQL | 37 tests passed on each database. |
| Local browser | All nine recording links loaded directly. Eleven views passed overflow checks at 1440, 1024 and 390 pixels. Browser back and reload restored the workflow detail. The production frontend build passed. |
| Neon schema | Existing Alembic migrations applied to the independent LeadPilot database. Alembic detected no model or schema drift. |
| Neon seed | Ten synthetic leads persisted. The database recorded one booked consultation, two follow-ups, two parked leads, one handover and one failed simulated delivery in the dead-letter queue. |
| Neon-backed API smoke | The production-mode API ran on loopback and connected to hosted PostgreSQL. It verified the four demo cases, the dead-letter queue, exact-origin CORS and denied anonymous mutations. Both authenticated channels processed into one CRM lead, replay returned the original receipt, and no message was sent for the parked lead. The first read-only pass saw a transient database 503. The complete rerun passed. |
| Render API | The public readiness check returned `ready` and queried Neon. The hosted smoke verified all four seeded scenarios, the dead-letter outcome, exact-origin CORS, blocked anonymous mutations, and the archived live evaluation comparison. The two authenticated webhook requests persisted as one lead, and a replay returned its original receipt. |
| Cloudflare Pages | All nine recording URLs rendered in the browser. The Hot booking survived reload and hid operator actions in the recording snapshot. The Pages build contained the public Render origin and no deployment credentials or localhost API references. [Browser screenshots](../README.md#application-screenshots) |
| Free-tier availability | Render served the initial live smoke. Later cold-start checks returned 502, including after the recovery deployment went idle. All nine recording URLs were then rechecked with the labeled snapshot visible. |
| Docker runtime | Container startup remains unverified. |

## Hosted security and runtime

- The hosted demo requires PostgreSQL, distinct webhook and operator keys, offline extraction, and an exact HTTPS CORS origin. Public users can inspect seeded cases, stored evaluations, the queue and deterministic what-if scores. Capture, retries, lead closure and review changes require authentication.
- Ingress applies the existing body-size and sender limits. The single-process public API limits aggregate requests. Its deterministic runtime makes zero Gemini calls. [Archived live Gemini results](final-evaluation-report.md)
- Fault injection is disabled on the hosted API. The trusted one-time seed process can put one actual simulated delivery failure into the queue to demonstrate the persisted recovery state.
- Use a direct TLS connection for migrations and a pooled TLS connection for app traffic. Keep the public demo database separate from live prospects. Run the trusted seed command against that database only.
- Render Free sleeps when idle. The worker polls while the API is awake. Backoff and pending work remain durable in Neon while the API sleeps and resume after it wakes. If the API is unreachable, the production frontend labels its dated, read-only snapshot so the public recording routes still show the persisted synthetic results. The snapshot never authenticates users or runs actions. [Render Free limits](https://render.com/docs/free) · [Neon plan limits](https://neon.com/docs/introduction/plans)

## Reproduce the release

Configure the backend via [Render service definition](../render.yaml) and [startup command](../scripts/start_render.sh). The startup command also accepts a server-side secret file named `leadpilot-env`. With the hosted environment configured and pointed at the dedicated database, run `python -m scripts.seed_demo --public-release` once. The command applies only to a workspace explicitly configured as a public demo.

Set `VITE_API_BASE_URL` to the actual backend HTTPS origin, then build with `npm ci` and `npm run build` from `frontend`. Upload `dist` using Wrangler Pages Direct Upload. Cloudflare Pages uses its SPA fallback for direct navigation and refresh. [Cloudflare Pages Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/)

To publish the optional recording fallback, set `VITE_RECORDING_SNAPSHOT=true` before the frontend build. From the repository root run `python -m scripts.export_recording_snapshot <public-demo-api> frontend/dist/recording-snapshot.json` after the build and before upload. The exporter checks that the API runs as a populated public synthetic workspace and accepts only reserved demo contact addresses. An isolated loopback API on the same Neon release database can export the same public reads during a Render outage. Scan the complete upload and keep the generated snapshot outside Git.

Run `python -m scripts.verify_deployment <api-origin> <frontend-origin>` to verify readiness, CORS, mutation protection, seeded cases, the dead-letter outcome and evaluation artifacts. Add `--exercise-webhooks` with the isolated webhook and operator keys in the process environment to verify both authenticated channels, replay and cross-channel deduplication. This option persists one synthetic test lead.

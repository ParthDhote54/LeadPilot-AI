# Hosted demonstration

The frontend is prepared for Cloudflare Pages Direct Upload. Render runs FastAPI with a single in-process worker, and a dedicated Neon PostgreSQL project holds synthetic records. Service credentials belong in the Render secret store. The browser receives only the public API origin.

## Release verification

| Check | Result |
| --- | --- |
| Local SQLite and PostgreSQL | 37 tests passed on each database. |
| Local browser | All nine recording links loaded directly. Eleven views passed overflow checks at 1440, 1024 and 390 pixels. Browser back and reload restored the workflow detail. The production frontend build passed. |
| Neon schema | Existing Alembic migrations applied to the independent LeadPilot database. Alembic detected no model or schema drift. |
| Neon seed | Ten synthetic leads persisted. The database recorded one booked consultation, two follow-ups, two parked leads, one handover and one failed simulated delivery in the dead-letter queue. |
| Neon-backed API smoke | The production-mode API ran on loopback and connected to hosted PostgreSQL. It verified the four demo cases, the dead-letter queue, exact-origin CORS and denied anonymous mutations. Both authenticated channels processed into one CRM lead, replay returned the original receipt, and no message was sent for the parked lead. The first read-only pass saw a transient database 503. The complete rerun passed. |
| Render and Pages end to end | Pending authorized transfer of the isolated LeadPilot database and access secrets to Render. |
| Docker runtime | Container startup remains unverified. |

## Hosted security and runtime

- The hosted demo requires PostgreSQL, distinct webhook and operator keys, offline extraction, and an exact HTTPS CORS origin. Public users can inspect seeded cases, stored evaluations, the queue and deterministic what-if scores. Capture, retries, lead closure and review changes require authentication.
- Ingress applies the existing body-size and sender limits. The single-process public API limits aggregate requests. Its deterministic runtime makes zero Gemini calls. [Archived live Gemini results](final-evaluation-report.md)
- Fault injection is disabled on the hosted API. The trusted one-time seed process can put one actual simulated delivery failure into the queue to demonstrate the persisted recovery state.
- Use a direct TLS connection for migrations and a pooled TLS connection for app traffic. Keep the public demo database separate from live prospects. Run the trusted seed command against that database only.
- Render Free sleeps when idle. The worker polls while the API is awake. Backoff and pending work remain durable in Neon while the API sleeps and resume after it wakes. The free tier provides no always-on delivery SLA. [Render Free limits](https://render.com/docs/free) · [Neon plan limits](https://neon.com/docs/introduction/plans)

## Reproduce the release

Configure the backend via [Render service definition](../render.yaml) and [startup command](../scripts/start_render.sh). The startup command also accepts a server-side secret file named `leadpilot-env`. With the hosted environment configured and pointed at the dedicated database, run `python -m scripts.seed_demo --public-release` once. The command applies only to a workspace explicitly configured as a public demo.

Set `VITE_API_BASE_URL` to the actual backend HTTPS origin, then build with `npm ci` and `npm run build` from `frontend`. Upload `dist` using Wrangler Pages Direct Upload. Cloudflare Pages uses its SPA fallback for direct navigation and refresh. [Cloudflare Pages Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/)

Run `python -m scripts.verify_deployment <api-origin> <frontend-origin>` to verify readiness, CORS, mutation protection, seeded cases, the dead-letter outcome and evaluation artifacts. Add `--exercise-webhooks` with the isolated webhook and operator keys in the process environment to verify both authenticated channels, replay and cross-channel deduplication. This option persists one synthetic test lead.

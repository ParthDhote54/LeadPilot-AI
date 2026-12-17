# Architecture

LeadPilot is a FastAPI modular monolith. API handlers map inbound DTOs into canonical events. Application services drive use cases and transactions. Domain modules own the score, consent and lifecycle rules. SQLAlchemy adapters and provider adapters implement the application’s integration boundaries, wired in `Runtime`. PostgreSQL is the Compose target and SQLite supports local verification.

```mermaid
flowchart LR
  I[Instagram and website adapters] --> A[Authenticated FastAPI webhooks]
  A --> R[(Durable receipts)]
  A --> O[Immediate opt-out and cancellation]
  R --> W[Receipt worker]
  W --> G[LangGraph safety gate]
  G -->|Ordinary inquiry| L[LangChain structured Gemini extraction]
  L --> C[Evidence validation and CRM]
  G -->|Policy case or booking command| C
  C --> S[Scoring and confidence]
  S --> P{Application routing}
  P -->|Needs evidence| Q[Up to two template questions]
  P -->|Human required| H[(Review inbox)]
  P -->|Cold without actionable intent| K[Park without outreach]
  P -->|Authorized Hot booking or Warm follow-up| X[(Transactional outbox)]
  Q --> X
  X --> D{Consent, limit and quiet hours}
  D -->|Eligible| B[Simulated delivery]
  B -->|New reply| I
  C --> T[(Audit timeline)]
  P --> T
  B --> T
```

```mermaid
flowchart TB
  In[Webhook] --> DB{Receipt committed?}
  DB -->|No| E[503 with Retry-After. Caller retries same event ID]
  DB -->|Yes| A[Return 202 or replay existing receipt]
  A --> Work{Worker result}
  Work -->|Model unavailable| M[Provisional score and human review]
  Work -->|CRM transaction fails| R[Roll back and retry durable receipt]
  R -->|Attempts exhausted| DL[Dead-letter queue]
  Work -->|Success| O[Commit CRM and outbox together]
  O --> D{Dispatch response}
  D -->|Known transient failure| B[Backoff with jitter]
  B --> D
  D -->|Known permanent failure| DL
  D -->|Ambiguous, idempotent| L[Reconcile by action key]
  D -->|Ambiguous, no guarantee| H[Quarantine for operator reconciliation]
```

## Transactions and persistence

The receipt is committed before HTTP acknowledgement. The worker claims it with a durable token and lease, draws recent conversation history from CRM, then runs inference outside the write lock. Receipt completion, canonical identities, CRM updates, routing, audit and outbox inserts share a transaction. A late worker cannot commit using an expired lease token. Conversation state lives in the CRM database across turns and processes. A crashed graph reruns the receipt from the start after its lease expires.

A database mutex row serializes identity resolution, throttling, booking and policy-sensitive dispatch transitions for this low-volume demonstration. Primary keys and unique constraints are a second line of defense. This favors readable correctness over throughput. The worker currently permits one qualifying receipt at a time across instances and performs model calls synchronously in its worker thread. A production upgrade could use per-lead locks, dedicated workers and work partitioning across keys.

A sender identity is scoped to channel and account/form. A verified, normalized mailbox or phone can link an unseen sender to a canonical lead. Competing verified identities are retained and escalated. Instagram-only handles and anonymous website visitor IDs cannot safely link across channels. Verified flags are assertions of the authenticated intake adapter. An actual deployment must perform verification upstream.

Booking and delivery are simulated and separately injectable. The simulation has a local durable delivery ledger. An external provider call can succeed when the acknowledging transaction fails. A replacement adapter needs stable reconciliation or a provider idempotency contract for automatic recovery. The system quarantines ambiguous outcomes without that guarantee. An opt-out blocks future dispatch after its serialized database commit. A message already in flight can still reach the provider.

## Deployment boundary

Use a private network, authenticated ingress adapters, operator identity with per-user roles, a retention schedule, KMS-backed encryption, load tests, managed audit storage and provider-specific reconciliation before admitting real leads. Development URLs, synthetic clocks and fault injection belong only in isolated demo environments. Supabase can provide PostgreSQL through a standard connection URL. Managed Supabase itself was not provisioned.

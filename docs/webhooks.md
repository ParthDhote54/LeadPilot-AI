# Simulation webhook contracts

Both endpoints accept JSON with a 32 KiB body limit. Send `X-Webhook-Key` when configured. The operator simulator uses separate authenticated endpoints. A trusted upstream adapter supplies stable event IDs, authenticates channel customers, validates contact ownership and sets verified flags. These examples are synthetic.

## Website form or reply

```json
{
  "submission_id": "web-20261217-01",
  "submitted_at": "2026-12-17T09:05:00Z",
  "form": "consultation",
  "visitor_id": "visitor-802",
  "conversation_id": "thread-18",
  "message": "We need a website to register volunteers. Approved budget USD 12000. This month. I approve.",
  "contact": {
    "email": "synthetic@example.com",
    "email_verified": true
  },
  "marketing_consent": true
}
```

POST to `/api/webhooks/website`. A reply uses a fresh `submission_id` and keeps the form, visitor and conversation identifiers.

## Instagram-style message

```json
{
  "event_id": "ig-20261217-01",
  "occurred_at": "2026-12-17T09:06:00Z",
  "kind": "dm",
  "account_id": "prewise-demo",
  "sender_id": "synthetic-sender-431",
  "thread_id": "ig-thread-39",
  "text": "We need CRM to track renewals. Could you share the next steps?",
  "contact": {
    "email": "synthetic@example.com",
    "email_verified": true,
    "phone": "+1 (202) 555-0124",
    "phone_verified": true
  },
  "consent": true
}
```

POST to `/api/webhooks/instagram`. Supported kinds are `dm`, `comment` and `lead_form`. Comments cannot establish consent. A matching verified email links this sender to the website lead while preserving both channels. To simulate an Instagram handle with no verification, omit `contact`.

## Response and retry

A new durable receipt returns **202** with `id`, current status, and a `Location` header. A replay returns **200** with the existing receipt, even if processing is in progress. Operator access can read `GET /api/receipts/{id}`. Invalid input returns **422** with a generic structured error. Oversized input returns **413**. Sender throttling returns **429** with `Retry-After`. Opt-outs bypass this limit. Storage failure returns **503** and asks the caller to retry the same authenticated payload and event ID. The source controls delivery into the ingress when storage is unavailable.

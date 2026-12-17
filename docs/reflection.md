# Reflection

The most consequential design choice was making qualification advisory. A Gemini response can supply evidence, while the code decides identity, score, consent and whether an action is appropriate. A transactional outbox gives the operator something durable to inspect when a workflow fails. It also makes the distinction between a queued message and a provider acceptance visible.

Live Gemini runs exposed an operational weakness that the deterministic checks did not. Quota pressure pushed leads to human review even when a provisional score survived. The comparison reports that degradation and preserves the original attempts. Cost estimates reflect the tokens the provider returned and exclude unknown billing. A low cost per scenario under throttling can mean fewer completed qualifications, so a future comparison should track cost per successfully qualified lead and review load together.

The benchmark is small, deliberately synthetic, and AI-assisted. Independent annotation, harder contradictory examples, a benchmark with stable quota and a shadow-mode pilot are necessary for a confident launch decision. Throughput also remains limited by a single qualifying lease and coarse write serialization. A production change would introduce per-identity concurrency only after collecting workload and lock telemetry, and use provider reconciliation wherever possible.

Real channel/calendar adapters, independently verified contact ownership and retention controls remain deployment work. The demonstration’s simulated ledger is sufficient to expose retry behavior and prove the tested local invariants.

The second audit exposed a distinction the first report could only infer. In development probes, a structurally valid model result could omit the quotes for service and intent. V3 gives each supported field a named quote slot. The policy now separates harmless dropped metadata from commercial claims that can change authorization. Paired results are reported against a fresh label-first cohort. Unresolved extraction and routing errors remain visible for the next development cycle.

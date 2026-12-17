# Reflection

The most consequential design choice was keeping qualification advisory. The model proposes evidence, and code owns identity, consent, scoring and authorization. A transactional outbox lets reviewers distinguish queued work from acknowledged delivery. This is why a commercially Hot lead can still need clarification or review.

On the fresh paired corpus, V3 reached 92.0% classification accuracy and 86.2% routing. Median scenario latency was 4.50 seconds and P95 was 16.28 seconds, excluding inter-case pacing. The estimated observed model cost was about USD 0.000336 per canonical lead. That estimate uses reported tokens and does not establish actual billing for failed calls. [Run evidence](../evaluation/results/gemini-v3-fresh-holdout-paired.json)

The synthetic labels were AI-assisted, with no second human annotator. Live model misses, rate-limit failures and disagreement about how to handle incomplete leads remain useful evidence. Real providers, verified contact ownership and retention controls are outside this demonstration. A launch plan starts with independently reviewed labels and a shadow-mode pilot. I would measure cost per successfully qualified lead, review workload and tail latency, then validate external calendar and messaging reconciliation before enabling outbound actions.

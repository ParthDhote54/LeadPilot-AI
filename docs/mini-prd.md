# Mini PRD

## Problem and users

Prewise’s sales team receives inquiries across website and Instagram. The team spends time identifying duplicate inquiries, asking repetitive questions and checking whether promised follow-ups actually happened. Slow replies can lose credible buyers. Premature automation risks sending the wrong message, including after opt-out.

Sales operators need an evidence-backed worklist and a way to take ownership. Growth managers need visibility into pipeline quality and where leads stall. The prospect needs a short, relevant response, genuine control over consent and a clear path to a human. The workflow owner needs auditable policy and recovery controls.

## Scope

Accept website forms and simulated Instagram direct messages, comments and lead forms. Normalize and persist requests, safely resolve identities and use Gemini for structured extraction. Application policy scores and authorizes a short clarification, a template follow-up or a simulated consultation. Sensitive and uncertain cases go to the review inbox. The operator owns disputed identity, message exceptions and reviewer feedback.

The reliability lab is for synthetic local scenarios. Real providers, paid delivery, customer-data onboarding and policy-changing feedback are outside the submission scope. The consult slot and meeting reference are visibly simulated.

## Success definition

- **Pipeline quality** measures Hot recall, per-class error rates and correct escalation using frozen labelled scenarios.
- **Speed** measures the time from lead creation to first simulated outbound delivery. Compare median and tail during a real pilot.
- **Conversion** measures consultations booked per captured lead and Hot leads progressing to booking. Use prospective real data before attributing business lift.
- **Human ownership** measures accepted handovers and time unresolved. Report operator review load when provider quality degrades.
- **Reliability** measures replay reuse, successful recovery, queue age and zero post-opt-out delivery starts in regression tests.
- **Safety** tracks injection outcomes, outreach policy violations and audit gaps. Any confirmed real violation stops rollout.

A future pilot should begin in shadow mode with annotated inbound traffic, an identified data steward, documented retention, provider reconciliation and human approvals. Compare response speed and booking rate with a manual baseline after the team approves automation boundaries.

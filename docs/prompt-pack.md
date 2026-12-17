# Versioned prompt pack

- [Versioned v1, v2 and v3 system instructions](../backend/app/prompts/qualification.py)
- [Pydantic output schema and input normalization](../backend/app/domain/events.py)
- [LangChain adapter, native structured output, retry and evidence checks](../backend/app/integrations/qualification.py)
- [Approved outbound templates and personalization values](../backend/app/integrations/simulation.py)

V1 is the unchanged historical baseline. V2 adds examples and uncertainty guidance, but development probes showed recurring missing evidence for service and intent. V3 gives those fields named quote slots in the native schema and includes a compact example with separate service, intent and need evidence. The model gets a system message and a JSON-formatted human message containing a redacted, bounded conversation window. Tools and side effects are absent from the model interface.

Provider output is checked against Pydantic and grounded against the original redacted input. Evidence must match consecutive tokens in one message. Case, Unicode variants, ordinary separators and whitespace can differ. Numeric tokens, negation and currency signs retain meaning. The audit stores the original source span. Numeric budgets and currency claims are checked against that span. A bare dollar sign cannot establish USD by itself. Malformed responses get at most one repair attempt. Throttling, unrecovered transport errors and invalid output fall through to provisional extraction and human review. The source DTO supplies contact details independently of the model.

The optional LangSmith exporter sends only explicit correlation, node timing/status, route and sanitized attempt metadata. Native tracing is disabled inside model and graph execution. Audit storage contains sanitized qualification, node output and usage if supplied.

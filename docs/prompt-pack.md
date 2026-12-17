# Versioned prompt pack

- [v1 and v2 system instructions](../backend/app/prompts/qualification.py)
- [Pydantic output schema and input normalization](../backend/app/domain/events.py)
- [LangChain adapter, native structured output, retry and evidence checks](../backend/app/integrations/qualification.py)
- [Approved outbound templates and personalization values](../backend/app/integrations/simulation.py)

v1 requests a structured baseline with nullable fields and literal evidence. v2 adds examples, authority and budget distinctions, correction handling and explicit uncertainty. The model gets a separate system message and a JSON-formatted human message containing a redacted, bounded conversation window. Tools and side effects are absent from the model interface.

Provider output is checked against Pydantic and grounded against the original redacted input. Textual fields must retain their literal substring. Numeric budgets and currencies are additionally verified against their excerpts. Malformed responses get at most one repair attempt. Known non-retryable provider errors, including throttling, fall through to provisional extraction and human review. The source DTO supplies contact details independently of the model. User messages cannot assert verified identifiers through extraction.

The optional LangSmith exporter sends only explicit correlation, node timing/status, route and sanitized attempt metadata. Native tracing is disabled inside model and graph execution. Audit storage contains sanitized qualification, node output and usage if supplied.

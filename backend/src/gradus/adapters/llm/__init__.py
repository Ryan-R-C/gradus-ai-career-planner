"""LLM adapter: the only access point to a language model (stage 5).

Two levels (stage 5 decision 2): the adapter (prompts, schemas, conversion) calls an internal
`LLMClient`; `RecordingClient` wraps the client, so it sees exactly the text that leaves the
process, instructions and retries included (RN-904).
"""

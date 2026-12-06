# AgentFlow

A distributed, fault-tolerant AI workflow orchestration platform.

AgentFlow lets developers define, run, and monitor multi-agent AI workflows
with reliable execution: if a worker crashes, the platform recovers from
persisted state instead of restarting the whole workflow.

## Goals

- Durable workflow state in PostgreSQL (single source of truth)
- Leases, heartbeats, retries, idempotency, and dead-letter handling
- Parallel execution and dynamic fan-out/fan-in
- LLM gateway with rate limiting, budgets, and cost tracking
- Observability: metrics, traces, and logs
- Local-first: everything runs with Docker, no paid cloud services

## Status

Early development. Repository skeleton only.

## Repository layout

See `docs/architecture.md` (coming soon).

## License

TBD

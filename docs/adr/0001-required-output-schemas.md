# ADR 0001: Require Output Schemas for Every Workflow Task

- **Status:** Accepted (the invalid-output policy is deferred to ADR 0002, see Open Questions)
- **Date:** 2026-12-08

## 1. Context

AgentFlow executes workflows where the output of one task may become the input of another. Without a defined output structure, AI tasks may return inconsistent or unexpected data. This can cause failures in downstream tasks, waste paid LLM calls on bad input, and make validation difficult.

Additionally, a task-agnostic Mock LLM needs a predictable way to generate structured test responses for any task type without knowing the task in advance.

## 2. Decision

Every workflow task node must declare an `output_schema` using JSON Schema.

- For tasks that produce free-form text, a trivial schema containing a single string field named `text` is used. A schema is therefore always present, but may be simple.
- **Schema dialect:** JSON Schema draft 2020-12, validated in Python with the `jsonschema` library. Because providers such as Gemini support only a subset of JSON Schema for structured output, AgentFlow will standardize on a conservative subset (objects, arrays, strings, numbers, booleans, enums, required fields) and document it.
- Validation happens at two points:
  - **Definition time:** when a workflow definition is saved, AgentFlow checks that each upstream task's `output_schema` is compatible with the input expected by its downstream tasks. Mistakes are caught before any run starts and before any tokens are spent.
  - **Run time:** when a task completes, its output is validated against its declared schema before it is stored as a checkpoint or passed downstream.
- **Provider-native structured output** (such as Gemini or OpenAI response-schema modes) may be used to improve compliance, but it does not replace AgentFlow's own validation. Models can still violate the schema, and providers differ in what they support.

## 3. Alternatives Considered

### Optional Output Schemas
Tasks could define schemas only when needed. This would make validation inconsistent, prevent reliable definition-time compatibility checks, and reduce the effectiveness of the Mock LLM's schema synthesizer, which would need a different fallback for schema-less tasks.

### Validation Only in Application Code
Each task could implement its own validation logic. This would create inconsistent rules, hide the contract inside code instead of the workflow definition, and make workflow-level compatibility checks impossible.

### Relying Only on Provider-Native Structured Output
Delegating schema enforcement to the provider is simpler, but it ties correctness to provider behavior, does not cover non-LLM tasks or the Mock LLM, and gives no guarantee when the model still returns invalid output.

## 4. Consequences

### Benefits
- Predictable and structured task outputs.
- Invalid outputs are stopped at the task boundary instead of silently propagating through the workflow.
- Enables schema-based response generation in the Mock LLM, so it can serve any task type.
- Supports definition-time and run-time validation between dependent tasks.
- Makes fan-out and fan-in operations easier to manage, since merge steps know the shape of each input.

### Trade-offs and mitigations
- **Workflow creation becomes stricter, since every task needs a schema.** Mitigated by the `text` escape hatch and workflow templates.
- **JSON Schema validation adds a processing step.** Mitigated by validating once per task completion, which is negligible next to LLM latency.
- **Providers such as Gemini may return outputs that do not match the requested schema, or support only part of JSON Schema.** Mitigated by the conservative schema subset, our own validation, and clear validation error messages recorded in the task attempt.

## 5. Open Questions

The decision above is accepted. Only the policy for invalid AI outputs is deferred to **ADR 0002**, which must answer:

1. Is a schema violation a retryable error, or a non-retryable one?
2. Do schema-violation retries count toward `max_attempts`, or have a separate budget?
3. Should AgentFlow retry as-is, send a "repair" prompt, or fail the task? Every retry costs tokens, so how does this interact with per-run budgets?

## 6. Related / Follow-ups

- ADR 0002: Handling invalid AI outputs (to be written).
- The exact shape of the `output_schema` field in the workflow definition spec will be defined in a separate document.

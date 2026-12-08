# ADR 0002: Handling Invalid AI Outputs

* **Status:** Accepted
* **Date:** 2026-12-08

## 1. Context

ADR 0001 establishes that every workflow task must declare an output schema using JSON Schema. AgentFlow validates model outputs against this schema before checkpointing results or passing them to downstream tasks.

However, LLM providers do not guarantee that generated responses will always be valid. Responses may contain malformed JSON, violate the declared schema, get truncated, or contain no usable content.

Treating all these failures identically would lead to unnecessary retries, wasted API costs, and poor failure diagnostics. AgentFlow therefore needs a bounded, cost-aware strategy for handling invalid outputs while keeping model failures separate from infrastructure failures.

## 2. Decision

### 2.1 Classify output failures

Every model response is classified using the following **precedence order**. The first matching class wins:

| Order | Failure class | Example | Handling |
| :--- | :--- | :--- | :--- |
| 1 | **Empty** | No content returned | Fail without repair |
| 2 | **Refusal / filtered** | Safety refusal, content-filter block | Fail without repair |
| 3 | **Truncation** | `finish_reason=length`, response cut off at the output limit | Fail without repair |
| 4 | **Syntactic** | Markdown fences, surrounding prose, malformed JSON | Attempt local normalization, then bounded repair |
| 5 | **Schema violation** | Valid JSON with a missing field or wrong type | Attempt bounded repair |

**Why this order matters:** truncated JSON is also syntactically invalid. Checking syntax first would misclassify truncation as a repairable error and waste a paid call on a problem a better prompt cannot fix.

An **unsatisfiable schema** (invalid or impossible) is a workflow-definition bug. It is rejected at definition time and is not part of the runtime classification.

> **Note:** A schema-valid response does not guarantee factual correctness or semantic accuracy. Schema validation guarantees structure, not truth.

### 2.2 Separate infrastructure retries from output repairs

Output validation failures use a dedicated error class: `OUTPUT_INVALID`.

Infrastructure retries and output repairs have separate counters:
* `max_attempts` controls task re-execution after infrastructure failures, such as worker crashes, lease expiry, rate limits, and server errors.
* `repair_rounds` controls the number of additional LLM calls made to correct invalid output within one attempt.

Repair rounds happen inside a single task attempt. They do not increment the attempt number or change the fencing token.

**Repair state is not checkpointed.** If a worker crashes mid-repair, the next attempt starts from the primary call again. This is intentional: the billed-call ceiling (section 2.4) bounds the total cost, and checkpointing partial repair conversations adds complexity for little gain.

### 2.3 Use a bounded output correction strategy

#### Step 1: Prevention
* Use provider-native structured output when supported.
* Use low-temperature settings where appropriate.
* Follow the conservative JSON Schema subset defined in ADR 0001.

#### Step 2: Local normalization
* Free, deterministic, syntactic fixes only, such as removing Markdown code fences or extracting JSON from surrounding prose.
* Extraction from prose is allowed **only when the text contains exactly one top-level JSON value**. If two or more are found, normalization fails rather than guessing.
* Normalization must not perform semantic edits or silently coerce types (for example `"5"` to `5`). Every normalization is logged.

#### Step 3: LLM-based repair
If validation still fails, AgentFlow may issue a repair request containing:
* The original task prompt.
* The invalid model output, truncated to a configured size limit.
* Concise validation errors, with JSON paths and messages, limited to a configured count.

The repair instruction requests only corrected JSON. The invalid output is treated as **untrusted data**, clearly delimited to reduce prompt-injection risk.

#### Step 4: No-progress detection
* After every validation (including the primary call), AgentFlow computes an **error fingerprint**.
* If a round produces the same fingerprint as the previous round, including the comparison of the primary call against repair 1, further repairs stop early with `OUTPUT_NO_PROGRESS`.

#### Step 5: Exhaustion
* If the repair budget is exhausted, the task transitions to `FAILED` with reason `OUTPUT_INVALID_EXHAUSTED`.
* No automatic fresh task attempt is triggered. Repeated invalid output is largely deterministic for a given prompt and schema.
* Dependent tasks follow the failure-propagation rules in section 2.6.

**Provisional defaults** (to be revisited after the LLM gateway is built):
* Invalid output included in a repair prompt: up to 8,000 characters.
* Validation errors included: up to 10.
* Fingerprint: hash of the sorted `(json_path, validator_keyword)` pairs, ignoring message text.

### 2.4 Repair and cost limits

Repairs are ordinary LLM calls and pass through the same LLM gateway and cost ledger as primary calls.

Before every repair call:
1. Estimate input tokens and reserve the maximum expected output allowance.
2. Check the remaining run and task budgets.
3. Reserve the estimated worst-case cost before making the provider call.
4. Reconcile the reservation against actual usage after the call.

**Reservations are stored in PostgreSQL, not Redis**, and each reservation is tied to the task lease. If a worker crashes mid-call, the reaper releases the reservation when it recovers the expired lease. Without this, a crash would lock budget forever.

Three nested limits apply:
1. Per-run token and cost budget.
2. Per-task share of the run budget.
3. A hard ceiling on **billed LLM calls per task** across all attempts.

The ceiling is enforced from the persistent cost ledger, not from in-memory counters, so crashes and retries cannot reset it.

**Failure reasons are distinct:**
* Not enough money or tokens left: `BUDGET_EXCEEDED`.
* Call ceiling reached: `CALL_CEILING_EXCEEDED`.
* Neither is reported as `OUTPUT_INVALID`.

**Why these numbers:**
* **2 repair rounds:** the first repair fixes most systematic schema errors, the second catches a residual mistake, and a third rarely adds value while its input cost grows (the prompt now carries an invalid output and error list). Nodes may override this within `0-3`; **3 is a system-wide hard cap** that no node override can exceed.
* **Ceiling of 6 billed calls per task:** with the default policy a single attempt can use up to 3 calls (1 primary and 2 repairs). Three attempts could therefore reach 9 calls. A ceiling of 6 deliberately becomes the binding limit, allowing roughly two fully-repaired attempts. The goal is that a crash loop cannot silently triple the cost of one task.

**Known limitation:** a call that completes at the provider but whose worker crashes before the ledger row is written is not counted. The ceiling is therefore a close bound, not an exact one. The reservation mechanism reduces this leak, and it is documented rather than hidden.

### 2.5 Default policy

| Parameter | Default | Notes |
| :--- | :--- | :--- |
| **Error class** | `OUTPUT_INVALID` with subtype | See terminal reasons below |
| **Failure precedence** | Empty, refusal, truncation, syntactic, schema | First match wins |
| **Local normalization** | Enabled | Syntactic only; exactly one JSON value; always logged |
| **Repair rounds per attempt** | `2` | Node override `0-3`; system hard cap `3` |
| **Billed LLM calls per task** | `6` | Across all attempts; enforced through the ledger |
| **Empty, refusal, truncation** | No repair | Fail with a specific reason |
| **No-progress detection** | Enabled | Stop when consecutive fingerprints match |
| **Repair exhaustion** | Terminal task failure | No automatic new attempt |
| **Budget enforcement** | Before every call | Reserve in Postgres, then reconcile |
| **Violation circuit breaker** | Enabled | See section 2.7 |

### Terminal failure reasons

| Reason | Meaning |
| :--- | :--- |
| `OUTPUT_INVALID_EXHAUSTED` | Repair rounds used up and the output is still invalid |
| `OUTPUT_NO_PROGRESS` | Consecutive rounds produced the same error fingerprint |
| `OUTPUT_TRUNCATED` | Response cut off at the output limit |
| `OUTPUT_REFUSED` | Refusal or content-filter block |
| `OUTPUT_EMPTY` | No content returned |
| `BUDGET_EXCEEDED` | Remaining run or task budget insufficient |
| `CALL_CEILING_EXCEEDED` | Billed-call ceiling per task reached |
| `CIRCUIT_OPEN` | Violation circuit breaker blocked the call |

### 2.6 Failure propagation, fan-out and manual retry

**Single tasks:** when a task fails terminally, its dependent tasks become `SKIPPED`.

**Fan-out (map) nodes:** failing an entire map because one of 200 children failed is too harsh for research-style workflows. Map nodes therefore declare a failure tolerance:
* `max_failed_children` (default `0`): the map node fails as soon as more than this many children fail terminally.
* When tolerance is greater than 0, the reduce step receives the successful results plus an explicit list of failed child keys, so it never silently treats missing data as complete.

**Manual retry:** `FAILED` is terminal for automatic processing, but a user may manually retry a failed task. This is recorded as a new state-machine transition (manual only) with an audit event. A manual retry:
* creates a new attempt with a fresh billed-call ceiling window;
* still consumes the run budget, and fails with `BUDGET_EXCEEDED` if it is exhausted;
* reuses existing checkpoints of already-succeeded upstream tasks.

### 2.7 Circuit breaker

AgentFlow implements a windowed violation circuit breaker. If the output-validation failure rate in a window crosses a configured threshold, the breaker opens.

* **Behavior when open:** affected calls fail fast with `CIRCUIT_OPEN`. After a cooldown the breaker goes half-open, allows a small number of probe calls, and closes again if they succeed. Tasks are not left paused indefinitely.
* **Key:** tenant, workflow definition version, node key, provider, model, and schema hash. One tenant's broken prompt must never trip another tenant's tasks, and a shared trivial schema such as `text` must not be a global key.
* **State storage:** Redis. The breaker is a protective optimization and not a correctness mechanism, so it **fails open**: if Redis is unavailable the breaker is treated as closed, and the per-task limits in section 2.4 still apply.

Thresholds and cooldowns are configurable and will be tuned during gateway development.

### 2.8 Observability and privacy

Events: `OUTPUT_INVALID`, `REPAIR_REQUESTED`, `OUTPUT_NORMALIZED`.

Metrics: output violation rate, repair success rate, tokens and cost spent on repairs, and failure rates grouped by provider, model, and node.

Every `llm_calls` ledger entry records:
* `purpose`: `primary` or `repair`.
* `outcome`: `valid`, `empty`, `refused`, `truncated`, `syntactic_invalid`, or `schema_invalid`. These values match the classification in section 2.1.

Failed calls still count toward cost tracking.

Invalid outputs may contain personal information or injected content, so storing full output text is configurable. Where disabled, AgentFlow may retain truncated content or a hash.

### 2.9 Required test scenarios

The Mock LLM must support deterministic scenarios for: invalid then valid output, always-invalid output, repeated identical errors, truncation, refusal, empty output, and budget exhaustion mid-repair.

A chaos test must kill a worker mid-repair and assert that the billed-call ceiling and reservation release behave correctly. This test proves the ledger-based ceiling.

## 3. Alternatives Considered

### Fail immediately
Rejected because a single stochastic formatting or schema error could terminate an otherwise valid workflow.

### Blind retry with the original prompt
Rejected because systematic schema violations are unlikely to be fixed by repeating the same request.

### Count repairs toward `max_attempts`
Rejected because infrastructure reliability and model output quality are different failure categories. Combining them would also distort retry analytics.

### Unbounded repair attempts
Rejected because they can produce uncontrolled token consumption and API costs.

### Automatically start a fresh task attempt after repair exhaustion
Rejected because repeated invalid output is likely related to the prompt or schema. A new attempt could multiply costs without addressing the underlying issue.

## 4. Consequences

### Positive
* Separates infrastructure failures from model output failures.
* Prevents unlimited repair loops and uncontrolled LLM costs.
* Produces predictable, diagnosable failure behavior through distinct terminal reasons.
* Protects large fan-out workflows through failure tolerance and circuit breaking.
* Makes invalid-output scenarios testable through the Mock LLM.
* Preserves attempt-number fencing semantics.

### Negative
* Requires repair-loop, validation, and reservation logic.
* Repair prompts increase token consumption.
* Cost reservation and reconciliation add implementation complexity.
* Fingerprinting and circuit-breaker thresholds require tuning.
* Strict validation may fail workflows whose output is semantically useful.
* Introduces a manual-retry transition that the state machine must support.

### Mitigations
* Local normalization runs before any paid repair call.
* Repair rounds are bounded, and the call ceiling is enforced from the persistent ledger.
* Deterministic Mock LLM scenarios and a chaos test cover the failure paths.
* Full invalid-output storage is configurable.

### Limitations
* The billed-call ceiling is a close bound, not an exact one (section 2.4).
* Long outputs may be truncated, and truncation is currently a terminal failure.
* Schema validation cannot detect output that is valid but wrong.

## 5. Open Questions

1. Should provider-native structured-output capabilities be selected automatically based on schema compatibility?
2. What initial thresholds and cooldowns should the circuit breaker use?
3. Should the provisional size limits and fingerprint strategy in section 2.3 change once real Gemini behavior is observed?

**Deferred (intentionally not decided):**
* Retrying truncated outputs with a higher output-token limit.
* Escalating to a stronger model after failed repairs.

## 6. Related Decisions

* **ADR 0001:** Require Output Schemas for Every Workflow Task
* **Future:** LLM Gateway and Cost Accounting Specification
* **Future:** Workflow Definition Specification (including map-node failure tolerance)
* **Future:** State machine specification (manual-retry transition)

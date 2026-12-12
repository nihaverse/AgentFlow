# AgentFlow Task State Machine

## 1. Purpose and Scope

The task state machine defines the legal lifecycle transitions of an individual workflow task.

It accepts a current state and an event, then returns the resulting state or raises a typed `IllegalTransition` exception.

The engine is pure: it does not interact with databases, message brokers, workers, or external services. Retry decisions, attempt counting, leases, and persistence are outside its responsibility.

The transition function accepts only `(state, event)`. Failure reasons such as `TIMED_OUT`, `SHUTDOWN`, and `OUTPUT_INVALID_EXHAUSTED` are event metadata, not states or events, and are not interpreted by the engine.

## 2. States and Classifications

AgentFlow uses nine task states:

| State | Meaning | Automatic-terminal | Permanent |
|---|---|---|---|
| PENDING | Dependencies are not yet satisfied. | No | No |
| READY | Dependencies satisfied; waiting for dispatch. | No | No |
| QUEUED | Dispatched; waiting for a worker to claim. | No | No |
| RUNNING | Worker claimed the task and holds an active lease. | No | No |
| RETRY_WAIT | Failed attempt waiting for `next_attempt_at`. | No | No |
| SUCCEEDED | Completed and checkpoint persisted. | Yes | Yes |
| FAILED | Terminal failure: retries exhausted, non-retryable error, or another terminal failure condition. The reason is recorded in the event payload. | Yes | No |
| SKIPPED | Could not execute because an upstream dependency failed. | Yes | No |
| CANCELLED | Stopped because its run was cancelled. | Yes | Yes |

The `FAILED` state does not distinguish between failure reasons. These may include budget exhaustion, billed-call ceiling, or exhausted output repair, as defined by the retry policy, gateway, or ADR 0002.

### State and Event Classifications

- **Automatic-terminal:** `SUCCEEDED`, `FAILED`, `SKIPPED`, `CANCELLED`. No automatic event can move these states.
- **Permanent:** `SUCCEEDED`, `CANCELLED`. They have no outgoing transitions of any type.
- **Non-terminal:** `PENDING`, `READY`, `QUEUED`, `RUNNING`, `RETRY_WAIT`.
- **Manual-only events:** `MANUAL_RETRY`, `RESTORE`.

### Task Initialization

Every newly created task starts in `PENDING`. Task creation is not a transition.

Tasks without dependencies must also transition through `PENDING → READY` using `DEPS_SATISFIED`. No task may be initialized directly into a later state.

## 3. Events

| Event | Meaning | Type | Source |
|---|---|---|---|
| DEPS_SATISFIED | All dependencies succeeded. | Automatic | Store / Orchestrator |
| UPSTREAM_FAILED | A dependency failed or was skipped. | Automatic | Store / Failure propagation |
| DISPATCHED | Outbox record created. | Automatic | Dispatcher |
| CLAIMED | Worker claimed the task and acquired its lease. | Automatic | Worker |
| COMPLETED | Validated output checkpointed. | Automatic | Worker |
| RETRY_SCHEDULED | Retry policy decided to retry. | Automatic | Worker / Reaper |
| TASK_FAILED | Task must fail terminally, as decided by the retry policy or another component such as the gateway. | Automatic | Worker / Reaper |
| RETRY_DUE | Scheduled retry time arrived. | Automatic | Retry scheduler |
| CANCEL | Run cancellation requested. | Automatic | API / Store |
| MANUAL_RETRY | User requests retry of a failed task. | Manual-only | API / Store |
| RESTORE | Skipped task becomes eligible after ancestor recovery. | Manual-only | Store |

Manual-only events are the only events legal from automatic-terminal states (`FAILED`, `SKIPPED`). Other events are classified as automatic even if initiated by a user, such as `CANCEL`, because they apply only to non-terminal tasks.

`RESTORE` is emitted by the store during manual retry of an ancestor; it is not directly user-invokable.

## 4. Transition Table

Only these 15 transitions are legal. Every other state-event combination is illegal.

| Current State | Event | Next State |
|---|---|---|
| PENDING | DEPS_SATISFIED | READY |
| PENDING | UPSTREAM_FAILED | SKIPPED |
| PENDING | CANCEL | CANCELLED |
| READY | DISPATCHED | QUEUED |
| READY | CANCEL | CANCELLED |
| QUEUED | CLAIMED | RUNNING |
| QUEUED | CANCEL | CANCELLED |
| RUNNING | COMPLETED | SUCCEEDED |
| RUNNING | RETRY_SCHEDULED | RETRY_WAIT |
| RUNNING | TASK_FAILED | FAILED |
| RUNNING | CANCEL | CANCELLED |
| RETRY_WAIT | RETRY_DUE | READY |
| RETRY_WAIT | CANCEL | CANCELLED |
| FAILED | MANUAL_RETRY | READY |
| SKIPPED | RESTORE | PENDING |

### Transition Cross-Checks

Nine states and eleven events produce 99 possible state-event pairs:

- Legal transitions: 15
- Illegal transitions: 84

**Legal source-state counts per event:**

| Event | Source-state count |
|---|---:|
| CANCEL | 5 |
| Each other event | 1 |

**Outgoing transitions per state:**

| State | Count |
|---|---:|
| PENDING | 3 |
| READY | 2 |
| QUEUED | 2 |
| RUNNING | 4 |
| RETRY_WAIT | 2 |
| FAILED | 1 |
| SKIPPED | 1 |
| SUCCEEDED | 0 |
| CANCELLED | 0 |

**Expected source states for the legal-source helper:**

| Event | Source state(s) |
|---|---|
| DEPS_SATISFIED | PENDING |
| UPSTREAM_FAILED | PENDING |
| DISPATCHED | READY |
| CLAIMED | QUEUED |
| COMPLETED | RUNNING |
| RETRY_SCHEDULED | RUNNING |
| TASK_FAILED | RUNNING |
| RETRY_DUE | RETRY_WAIT |
| CANCEL | PENDING, READY, QUEUED, RUNNING, RETRY_WAIT |
| MANUAL_RETRY | FAILED |
| RESTORE | SKIPPED |

## 5. Design Decisions

### 5.1 Failure Reasons and Timeouts

`TIMED_OUT` is a failure reason, not a state or event. It follows the normal failure flow:

- `RETRY_SCHEDULED` if another attempt is allowed.
- `TASK_FAILED` if retries are exhausted or the error is non-retryable.

Failure reasons are metadata in event payloads. The engine does not distinguish between them.

### 5.2 Cancellation

`CANCEL` is allowed from all five non-terminal states: `PENDING`, `READY`, `QUEUED`, `RUNNING`, and `RETRY_WAIT`. Each transitions directly to `CANCELLED`.

For a running task, the store prevents late completion through a fenced conditional update. The worker detects cancellation when its fenced heartbeat or lease-extension operation returns zero affected rows, or through an explicit cancellation flag.

An in-flight LLM call may still incur cost; its eventual usage must be recorded.

### 5.3 Dependency Failure and SKIPPED

`SKIPPED` can only be reached from `PENDING` through `UPSTREAM_FAILED`.

A task that has reached `READY` or a later state has already satisfied its dependencies. Since successful dependencies are permanent, such tasks cannot become skipped afterward.

### 5.4 Terminal States and Manual Recovery

- `SUCCEEDED` and `CANCELLED` are permanent absorbing states.
- `FAILED` can exit only through `MANUAL_RETRY`, returning to `READY`.
- `SKIPPED` can exit only through `RESTORE`, returning to `PENDING`.

A skipped task must be restored after its failed ancestor is recovered; it cannot be retried directly.

Manual retry preconditions, including run status and budget availability, belong to the store, not the engine.

## 6. Invariants

### 6.1 Transition Determinism and Errors

For every valid state-member and event-member pair, the transition function must return exactly one valid next state or raise `IllegalTransition`.

`IllegalTransition` must:

- Be an ordinary `Exception` subclass, not `KeyError` or `ValueError`.
- Expose `state` and `event` attributes containing the corresponding enum members, not strings.
- Include both state and event names in `str(error)`.

Tests must check that both names appear, without asserting exact message wording.

Unknown strings and objects of incorrect types are programming errors, outside exhaustive state-event tests.

#### Input Contract

The engine accepts only `TaskState` and `TaskEvent` enum members.

- State and event enums use plain `Enum`, not `StrEnum`.
- Enum member values must equal their names (e.g. `TaskState.RUNNING.value == "RUNNING"`).
- String-to-enum conversion is the caller's responsibility at the system boundary.
- Invalid argument types, including strings, `None`, integers, or members of the wrong enum class, raise `TypeError`.
- Type validation must happen before transition lookup.
- Unknown strings converted at the boundary raise Python's standard `ValueError` through enum lookup.
- `IllegalTransition` is an ordinary `Exception` subclass, not a subclass of `TypeError`, `ValueError`, or `KeyError`.

### 6.2 Terminal and Event Rules

- `SUCCEEDED` and `CANCELLED` have no outgoing transitions.
- `FAILED` exits only through `MANUAL_RETRY`.
- `SKIPPED` exits only through `RESTORE`.
- Manual-only events are legal only from their designated source states.
- `CANCEL` is legal exactly from the five non-terminal states.

### 6.3 Transition Structure

Every state's allowed entry sources are:

| State | Entered only from |
|---|---|
| PENDING | SKIPPED (through RESTORE); also the initial state at task creation |
| READY | PENDING, RETRY_WAIT, FAILED |
| QUEUED | READY |
| RUNNING | QUEUED |
| RETRY_WAIT | RUNNING |
| SUCCEEDED | RUNNING |
| FAILED | RUNNING |
| SKIPPED | PENDING |
| CANCELLED | PENDING, READY, QUEUED, RUNNING, RETRY_WAIT |

Task creation is not a transition. No transition may be a self-loop.

### 6.4 Reachability and Retry

- Every state must be reachable from `PENDING` through legal transitions, including manual events where required.
- Every non-terminal state must have a path to an automatic-terminal state using automatic events.
- The retry cycle `RUNNING → RETRY_WAIT → READY → QUEUED → RUNNING` may repeat indefinitely at the state-machine level.
- Retry limits and attempt counting belong to the retry policy and persistence layer.

### 6.5 Store-Level Responsibilities

The following are enforced outside the pure engine:

- Dependency satisfaction and failure propagation.
- Run-level cancellation preconditions.
- Manual retry eligibility and budget checks.
- Attempt-number fencing, lease validation, atomic updates, and concurrency control.
- Filtering stale or duplicate events before they reach the engine. Examples include late `CLAIMED` or `COMPLETED` events for cancelled tasks, and duplicate `CLAIMED` events caused by message redelivery. An `IllegalTransition` reaching the caller after store fencing indicates a bug.
- Sending `CANCEL` only to non-terminal tasks during run cancellation. `FAILED` and `SKIPPED` tasks retain their existing states.

## 7. Deferred Decisions

- **Lost messages and dead-letter queues:** A task may remain `QUEUED` if its RabbitMQ message is lost or dead-lettered. Recovery will be defined during messaging implementation.
- **Graceful worker shutdown:** The proposed approach is to schedule a retry with reason `SHUTDOWN`, using the normal retry and dispatch path. Whether shutdown retries consume the normal retry budget remains undecided.
- **Run-level cancellation:** A separate `CANCELLING` run status may be needed to coordinate cancellation across tasks.
- **Deferred features:** Independent task-level cancellation, rerunning `SUCCEEDED` tasks, human approval states, and dynamic fan-out/fan-in are outside the current scope. Newly created dynamic tasks start in `PENDING`.
- **Retry dispatch:** `RETRY_DUE` transitions `RETRY_WAIT → READY`, not directly to `QUEUED`. Dispatch remains centralized through `READY → QUEUED`.

## 8. Module Structure

| File | Responsibility |
|---|---|
| `states.py` | Immutable task states and events; terminal and manual-only classifications. |
| `errors.py` | Typed `IllegalTransition` exception. |
| `transitions.py` | Transition table, pure transition function, legal source-state helper. |
| `__init__.py` | Public engine interface. |

### Design Constraints

- Framework-independent and deterministic.
- No database, network, broker, clock, or external service access.
- No mutation of shared state.
- Illegal transitions raise `IllegalTransition`.
- Import paths use `engine.*`, consistent with project configuration.

### Public API

`engine.__init__` exports exactly these nine names:

- `TaskState`
- `TaskEvent`
- `AUTOMATIC_TERMINAL_STATES`
- `PERMANENT_STATES`
- `NON_TERMINAL_STATES`
- `MANUAL_ONLY_EVENTS`
- `next_state`
- `legal_sources`
- `IllegalTransition`

No other names are part of the public API.

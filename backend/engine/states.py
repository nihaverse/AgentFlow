from enum import Enum


class TaskState(Enum):
    PENDING = "PENDING"
    READY = "READY"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    RETRY_WAIT = "RETRY_WAIT"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"


class TaskEvent(Enum):
    DEPS_SATISFIED = "DEPS_SATISFIED"
    UPSTREAM_FAILED = "UPSTREAM_FAILED"
    DISPATCHED = "DISPATCHED"
    CLAIMED = "CLAIMED"
    COMPLETED = "COMPLETED"
    RETRY_SCHEDULED = "RETRY_SCHEDULED"
    TASK_FAILED = "TASK_FAILED"
    RETRY_DUE = "RETRY_DUE"
    CANCEL = "CANCEL"
    MANUAL_RETRY = "MANUAL_RETRY"
    RESTORE = "RESTORE"


AUTOMATIC_TERMINAL_STATES = frozenset(
    {
        TaskState.SUCCEEDED,
        TaskState.FAILED,
        TaskState.SKIPPED,
        TaskState.CANCELLED,
    }
)

PERMANENT_STATES = frozenset(
    {
        TaskState.SUCCEEDED,
        TaskState.CANCELLED,
    }
)

# Derived to prevent inconsistency with automatic terminal states.
NON_TERMINAL_STATES = frozenset(TaskState) - AUTOMATIC_TERMINAL_STATES

MANUAL_ONLY_EVENTS = frozenset(
    {
        TaskEvent.MANUAL_RETRY,
        TaskEvent.RESTORE,
    }
)

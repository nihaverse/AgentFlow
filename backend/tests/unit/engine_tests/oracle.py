"""Independent expected data for AgentFlow task state machine tests.

All values are plain strings, intentionally independent of engine enums
and implementation.
"""

STATES = (
    "PENDING",
    "READY",
    "QUEUED",
    "RUNNING",
    "RETRY_WAIT",
    "SUCCEEDED",
    "FAILED",
    "SKIPPED",
    "CANCELLED",
)

EVENTS = (
    "DEPS_SATISFIED",
    "UPSTREAM_FAILED",
    "DISPATCHED",
    "CLAIMED",
    "COMPLETED",
    "RETRY_SCHEDULED",
    "TASK_FAILED",
    "RETRY_DUE",
    "CANCEL",
    "MANUAL_RETRY",
    "RESTORE",
)

EXPECTED_TRANSITIONS = {
    ("PENDING", "DEPS_SATISFIED"): "READY",
    ("PENDING", "UPSTREAM_FAILED"): "SKIPPED",
    ("PENDING", "CANCEL"): "CANCELLED",
    ("READY", "DISPATCHED"): "QUEUED",
    ("READY", "CANCEL"): "CANCELLED",
    ("QUEUED", "CLAIMED"): "RUNNING",
    ("QUEUED", "CANCEL"): "CANCELLED",
    ("RUNNING", "COMPLETED"): "SUCCEEDED",
    ("RUNNING", "RETRY_SCHEDULED"): "RETRY_WAIT",
    ("RUNNING", "TASK_FAILED"): "FAILED",
    ("RUNNING", "CANCEL"): "CANCELLED",
    ("RETRY_WAIT", "RETRY_DUE"): "READY",
    ("RETRY_WAIT", "CANCEL"): "CANCELLED",
    ("FAILED", "MANUAL_RETRY"): "READY",
    ("SKIPPED", "RESTORE"): "PENDING",
}

AUTOMATIC_EVENTS = frozenset(
    {
        "DEPS_SATISFIED",
        "UPSTREAM_FAILED",
        "DISPATCHED",
        "CLAIMED",
        "COMPLETED",
        "RETRY_SCHEDULED",
        "TASK_FAILED",
        "RETRY_DUE",
        "CANCEL",
    }
)

MANUAL_ONLY_EVENTS = frozenset(
    {
        "MANUAL_RETRY",
        "RESTORE",
    }
)

EXPECTED_INCOMING_TRANSITIONS = {
    "PENDING": {
        ("SKIPPED", "RESTORE"),
    },
    "READY": {
        ("PENDING", "DEPS_SATISFIED"),
        ("RETRY_WAIT", "RETRY_DUE"),
        ("FAILED", "MANUAL_RETRY"),
    },
    "QUEUED": {
        ("READY", "DISPATCHED"),
    },
    "RUNNING": {
        ("QUEUED", "CLAIMED"),
    },
    "RETRY_WAIT": {
        ("RUNNING", "RETRY_SCHEDULED"),
    },
    "SUCCEEDED": {
        ("RUNNING", "COMPLETED"),
    },
    "FAILED": {
        ("RUNNING", "TASK_FAILED"),
    },
    "SKIPPED": {
        ("PENDING", "UPSTREAM_FAILED"),
    },
    "CANCELLED": {
        ("PENDING", "CANCEL"),
        ("READY", "CANCEL"),
        ("QUEUED", "CANCEL"),
        ("RUNNING", "CANCEL"),
        ("RETRY_WAIT", "CANCEL"),
    },
}

AUTOMATIC_TERMINAL_STATES = frozenset({"SUCCEEDED", "FAILED", "SKIPPED", "CANCELLED"})

PERMANENT_STATES = frozenset({"SUCCEEDED", "CANCELLED"})

NON_TERMINAL_STATES = frozenset(set(STATES) - AUTOMATIC_TERMINAL_STATES)

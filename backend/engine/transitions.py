from types import MappingProxyType

from engine.errors import IllegalTransition
from engine.states import TaskEvent, TaskState

_TRANSITIONS = MappingProxyType(
    {
        (TaskState.PENDING, TaskEvent.DEPS_SATISFIED): TaskState.READY,
        (TaskState.PENDING, TaskEvent.UPSTREAM_FAILED): TaskState.SKIPPED,
        (TaskState.PENDING, TaskEvent.CANCEL): TaskState.CANCELLED,
        (TaskState.READY, TaskEvent.DISPATCHED): TaskState.QUEUED,
        (TaskState.READY, TaskEvent.CANCEL): TaskState.CANCELLED,
        (TaskState.QUEUED, TaskEvent.CLAIMED): TaskState.RUNNING,
        (TaskState.QUEUED, TaskEvent.CANCEL): TaskState.CANCELLED,
        (TaskState.RUNNING, TaskEvent.COMPLETED): TaskState.SUCCEEDED,
        (TaskState.RUNNING, TaskEvent.RETRY_SCHEDULED): TaskState.RETRY_WAIT,
        (TaskState.RUNNING, TaskEvent.TASK_FAILED): TaskState.FAILED,
        (TaskState.RUNNING, TaskEvent.CANCEL): TaskState.CANCELLED,
        (TaskState.RETRY_WAIT, TaskEvent.RETRY_DUE): TaskState.READY,
        (TaskState.RETRY_WAIT, TaskEvent.CANCEL): TaskState.CANCELLED,
        (TaskState.FAILED, TaskEvent.MANUAL_RETRY): TaskState.READY,
        (TaskState.SKIPPED, TaskEvent.RESTORE): TaskState.PENDING,
    }
)


def next_state(state: TaskState, event: TaskEvent) -> TaskState:
    if not isinstance(state, TaskState):
        raise TypeError("state must be a TaskState")

    if not isinstance(event, TaskEvent):
        raise TypeError("event must be a TaskEvent")

    try:
        return _TRANSITIONS[(state, event)]
    except KeyError:
        raise IllegalTransition(state, event) from None


def legal_sources(event: TaskEvent) -> frozenset[TaskState]:
    if not isinstance(event, TaskEvent):
        raise TypeError("event must be a TaskEvent")

    return frozenset(state for state, transition_event in _TRANSITIONS if transition_event is event)

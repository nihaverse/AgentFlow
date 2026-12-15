from engine.states import TaskEvent, TaskState

from engine_tests.oracle import EVENTS, STATES


def test_engine_state_names_match_oracle():
    assert {state.name for state in TaskState} == set(STATES)


def test_engine_event_names_match_oracle():
    assert {event.name for event in TaskEvent} == set(EVENTS)


def test_engine_state_values_match_names():
    for state in TaskState:
        assert state.value == state.name


def test_engine_event_values_match_names():
    for event in TaskEvent:
        assert event.value == event.name


def test_task_state_is_plain_enum():
    assert not isinstance(TaskState.PENDING, str)
    assert TaskState.PENDING != "PENDING"


def test_task_event_is_plain_enum():
    assert not isinstance(TaskEvent.CANCEL, str)
    assert TaskEvent.CANCEL != "CANCEL"

import pytest
from engine.states import TaskEvent, TaskState
from engine.transitions import legal_sources, next_state


@pytest.mark.parametrize(
    ("state", "event"),
    [
        ("PENDING", TaskEvent.DEPS_SATISFIED),
        (TaskState.PENDING, "DEPS_SATISFIED"),
        (None, TaskEvent.DEPS_SATISFIED),
        (TaskState.PENDING, None),
        (123, TaskEvent.DEPS_SATISFIED),
        (TaskState.PENDING, 123),
        (TaskEvent.CANCEL, TaskEvent.CANCEL),
        (TaskState.PENDING, TaskState.PENDING),
        (TaskState.PENDING, TaskState.READY),
    ],
)
def test_next_state_rejects_invalid_input_types(state, event):
    with pytest.raises(TypeError):
        next_state(state, event)


def test_next_state_checks_types_before_transition_legality():
    with pytest.raises(TypeError):
        next_state("SUCCEEDED", TaskEvent.CANCEL)


@pytest.mark.parametrize(
    "event",
    [
        "CANCEL",
        None,
        123,
        TaskState.PENDING,
    ],
)
def test_legal_sources_rejects_invalid_event_types(event):
    with pytest.raises(TypeError):
        legal_sources(event)


def test_string_to_enum_conversion_happens_at_boundary():
    assert TaskState("PENDING") is TaskState.PENDING

    with pytest.raises(ValueError):
        TaskState("BOGUS")

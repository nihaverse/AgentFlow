import pytest
from engine.errors import IllegalTransition
from engine.states import TaskEvent, TaskState
from engine.transitions import next_state


@pytest.mark.parametrize(
    ("state", "event"),
    [
        (TaskState.SUCCEEDED, TaskEvent.CANCEL),
        (TaskState.CANCELLED, TaskEvent.MANUAL_RETRY),
        (TaskState.READY, TaskEvent.COMPLETED),
    ],
)
def test_illegal_transition_preserves_state_and_event(state, event):
    with pytest.raises(IllegalTransition) as exc_info:
        next_state(state, event)

    error = exc_info.value

    assert error.state is state
    assert error.event is event
    assert state.name in str(error)
    assert event.name in str(error)


def test_illegal_transition_is_an_exception():
    assert issubclass(IllegalTransition, Exception)
    assert not issubclass(IllegalTransition, (TypeError, ValueError, KeyError))

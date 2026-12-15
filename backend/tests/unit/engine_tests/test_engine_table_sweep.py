import pytest
from engine.errors import IllegalTransition
from engine.states import TaskEvent, TaskState
from engine.transitions import next_state

from engine_tests.oracle import EVENTS, EXPECTED_TRANSITIONS, STATES

ALL_STATE_EVENT_PAIRS = [(state, event) for state in STATES for event in EVENTS]

LEGAL_TRANSITION_COUNT = len(EXPECTED_TRANSITIONS)
TOTAL_COMBINATIONS = len(ALL_STATE_EVENT_PAIRS)
ILLEGAL_TRANSITION_COUNT = TOTAL_COMBINATIONS - LEGAL_TRANSITION_COUNT


def test_oracle_covers_exact_transition_space():
    assert TOTAL_COMBINATIONS == 99
    assert LEGAL_TRANSITION_COUNT == 15
    assert ILLEGAL_TRANSITION_COUNT == 84


@pytest.mark.parametrize(
    ("state_name", "event_name"),
    ALL_STATE_EVENT_PAIRS,
    ids=[f"{state}-{event}" for state, event in ALL_STATE_EVENT_PAIRS],
)
def test_all_state_event_combinations(state_name, event_name):
    state = TaskState[state_name]
    event = TaskEvent[event_name]

    expected = EXPECTED_TRANSITIONS.get((state_name, event_name))

    if expected is not None:
        assert next_state(state, event) is TaskState[expected]
    else:
        with pytest.raises(IllegalTransition) as exc_info:
            next_state(state, event)

        assert not isinstance(exc_info.value, TypeError)

from engine.states import (
    AUTOMATIC_TERMINAL_STATES,
    MANUAL_ONLY_EVENTS,
    NON_TERMINAL_STATES,
    PERMANENT_STATES,
    TaskEvent,
    TaskState,
)
from engine.transitions import legal_sources

from engine_tests.oracle import AUTOMATIC_TERMINAL_STATES as ORACLE_AUTOMATIC_TERMINAL_STATES
from engine_tests.oracle import EXPECTED_TRANSITIONS
from engine_tests.oracle import MANUAL_ONLY_EVENTS as ORACLE_MANUAL_EVENTS
from engine_tests.oracle import NON_TERMINAL_STATES as ORACLE_NON_TERMINAL_STATES
from engine_tests.oracle import PERMANENT_STATES as ORACLE_PERMANENT_STATES


def test_automatic_terminal_states():
    expected = {TaskState[name] for name in ORACLE_AUTOMATIC_TERMINAL_STATES}
    assert AUTOMATIC_TERMINAL_STATES == expected


def test_permanent_states():
    expected = {TaskState[name] for name in ORACLE_PERMANENT_STATES}
    assert PERMANENT_STATES == expected


def test_non_terminal_states():
    expected = {TaskState[name] for name in ORACLE_NON_TERMINAL_STATES}
    assert NON_TERMINAL_STATES == expected


def test_manual_only_events():
    expected = {TaskEvent[name] for name in ORACLE_MANUAL_EVENTS}
    assert MANUAL_ONLY_EVENTS == expected


def test_legal_sources_match_oracle():
    for event_name in (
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
    ):
        expected = {
            TaskState[state]
            for (state, event), _ in EXPECTED_TRANSITIONS.items()
            if event == event_name
        }

        actual = legal_sources(TaskEvent[event_name])

        assert isinstance(actual, frozenset)
        assert actual == expected


def test_classification_constants_are_frozensets():
    assert isinstance(AUTOMATIC_TERMINAL_STATES, frozenset)
    assert isinstance(PERMANENT_STATES, frozenset)
    assert isinstance(NON_TERMINAL_STATES, frozenset)
    assert isinstance(MANUAL_ONLY_EVENTS, frozenset)

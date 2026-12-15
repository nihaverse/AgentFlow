from collections import Counter

from engine_tests.oracle import (
    AUTOMATIC_EVENTS,
    EVENTS,
    EXPECTED_INCOMING_TRANSITIONS,
    EXPECTED_TRANSITIONS,
    MANUAL_ONLY_EVENTS,
    STATES,
)


def test_oracle_has_expected_state_and_event_counts():
    assert len(STATES) == 9
    assert len(EVENTS) == 11


def test_oracle_has_expected_transition_counts():
    assert len(EXPECTED_TRANSITIONS) == 15
    assert len(STATES) * len(EVENTS) == 99
    assert len(STATES) * len(EVENTS) - len(EXPECTED_TRANSITIONS) == 84


def test_all_transition_keys_use_known_states_and_events():
    for (state, event), next_state in EXPECTED_TRANSITIONS.items():
        assert state in STATES
        assert event in EVENTS
        assert next_state in STATES


def test_event_classifications_cover_all_events():
    assert AUTOMATIC_EVENTS.isdisjoint(MANUAL_ONLY_EVENTS)
    assert AUTOMATIC_EVENTS | MANUAL_ONLY_EVENTS == set(EVENTS)


def test_legal_transition_count_per_event():
    counts = Counter(event for _, event in EXPECTED_TRANSITIONS)

    assert counts["CANCEL"] == 5

    for event in EVENTS:
        if event != "CANCEL":
            assert counts[event] == 1


def test_outgoing_transition_counts_per_state():
    expected_counts = {
        "PENDING": 3,
        "READY": 2,
        "QUEUED": 2,
        "RUNNING": 4,
        "RETRY_WAIT": 2,
        "SUCCEEDED": 0,
        "FAILED": 1,
        "SKIPPED": 1,
        "CANCELLED": 0,
    }

    actual_counts = Counter(state for state, _ in EXPECTED_TRANSITIONS)

    assert {state: actual_counts[state] for state in STATES} == expected_counts


def test_pending_has_only_skipped_as_incoming_source():
    incoming_sources = {
        state for (state, _), target in EXPECTED_TRANSITIONS.items() if target == "PENDING"
    }

    assert incoming_sources == {"SKIPPED"}


def test_oracle_has_no_self_transitions():
    for (state, _), target in EXPECTED_TRANSITIONS.items():
        assert state != target


def test_incoming_transition_counts_per_state():
    expected_counts = {
        "PENDING": 1,
        "READY": 3,
        "QUEUED": 1,
        "RUNNING": 1,
        "RETRY_WAIT": 1,
        "SUCCEEDED": 1,
        "FAILED": 1,
        "SKIPPED": 1,
        "CANCELLED": 5,
    }

    actual_counts = Counter(target for target in EXPECTED_TRANSITIONS.values())

    assert {state: actual_counts[state] for state in STATES} == expected_counts


def test_incoming_transitions_match_independent_expected_table():
    actual_incoming = {state: set() for state in STATES}

    for (source, event), target in EXPECTED_TRANSITIONS.items():
        actual_incoming[target].add((source, event))

    assert actual_incoming == EXPECTED_INCOMING_TRANSITIONS

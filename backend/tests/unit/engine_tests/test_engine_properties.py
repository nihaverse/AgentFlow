from collections.abc import Iterable

import pytest
from engine.errors import IllegalTransition
from engine.states import NON_TERMINAL_STATES, TaskEvent, TaskState
from engine.transitions import legal_sources, next_state
from hypothesis import event as hypothesis_event
from hypothesis import given
from hypothesis import strategies as st

from engine_tests.oracle import (
    EXPECTED_TRANSITIONS,
    MANUAL_ONLY_EVENTS,
)

# Group A: arbitrary inputs

NON_STATE_INPUTS = st.one_of(
    st.none(),
    st.integers(),
    st.floats(allow_nan=True, allow_infinity=True),
    st.text(),
    st.binary(),
    st.lists(st.integers()),
    st.sampled_from(list(TaskEvent)),
    st.sampled_from([state.name for state in TaskState]),
)

NON_EVENT_INPUTS = st.one_of(
    st.none(),
    st.integers(),
    st.floats(allow_nan=True, allow_infinity=True),
    st.text(),
    st.binary(),
    st.lists(st.integers()),
    st.sampled_from(list(TaskState)),
    st.sampled_from([event.name for event in TaskEvent]),
)

# Group B: random event sequences

EVENT_SEQUENCES = st.lists(
    st.sampled_from(list(TaskEvent)),
    min_size=0,
    max_size=30,
)

ILLEGAL_PAIRS = st.sampled_from(
    [
        (state, event)
        for state in TaskState
        for event in TaskEvent
        if (state.name, event.name) not in EXPECTED_TRANSITIONS
    ]
)


@given(events=EVENT_SEQUENCES)
def test_replay_is_deterministic(events):
    first_trace = replay_walk(events)

    for event in TaskEvent:
        legal_sources(event)
        try:
            next_state(TaskState.PENDING, event)
        except IllegalTransition:
            pass

    second_trace = replay_walk(events)

    assert first_trace == second_trace


@given(pair=ILLEGAL_PAIRS)
def test_illegal_transition_preserves_arguments(pair):
    state, event = pair

    with pytest.raises(IllegalTransition) as exc_info:
        next_state(state, event)

    assert exc_info.value.state is state
    assert exc_info.value.event is event


@given(events=EVENT_SEQUENCES)
def test_succeeded_and_cancelled_are_absorbing(events):
    for terminal in (TaskState.SUCCEEDED, TaskState.CANCELLED):
        for event in events:
            with pytest.raises(IllegalTransition):
                next_state(terminal, event)


@given(events=EVENT_SEQUENCES)
def test_failed_and_skipped_only_exit_through_manual_events(events):
    for state, allowed_event in (
        (TaskState.FAILED, TaskEvent.MANUAL_RETRY),
        (TaskState.SKIPPED, TaskEvent.RESTORE),
    ):
        for event in events:
            if event.name in MANUAL_ONLY_EVENTS:
                if event is allowed_event:
                    assert next_state(state, event) is not None
                else:
                    with pytest.raises(IllegalTransition):
                        next_state(state, event)
            else:
                with pytest.raises(IllegalTransition):
                    next_state(state, event)


@given(events=EVENT_SEQUENCES)
def test_automatic_terminal_states_reject_all_automatic_events(events):
    automatic_events = [event for event in TaskEvent if event.name not in MANUAL_ONLY_EVENTS]

    for terminal in (
        TaskState.SUCCEEDED,
        TaskState.FAILED,
        TaskState.SKIPPED,
        TaskState.CANCELLED,
    ):
        for event in automatic_events:
            with pytest.raises(IllegalTransition):
                next_state(terminal, event)


# Group C: legal-biased walks


def legal_event_names(state: TaskState) -> tuple[str, ...]:
    """Return oracle-defined legal event names for a state."""
    return tuple(
        event_name for (state_name, event_name) in EXPECTED_TRANSITIONS if state_name == state.name
    )


@st.composite
def legal_biased_walks(draw):
    """Generate walks by choosing oracle-defined legal events."""
    data = draw(st.data())
    state = TaskState.PENDING
    events = []
    max_steps = draw(st.integers(min_value=1, max_value=30))

    for step in range(max_steps):
        legal_names = legal_event_names(state)

        if not legal_names:
            break

        event_name = data.draw(
            st.sampled_from(legal_names),
            label=f"event_at_step_{step}_{state.name}",
        )
        event = TaskEvent(event_name)
        events.append(event)

        # Advance the generator's state using the actual engine.
        state = next_state(state, event)

    return events


# Shared walk helper


def replay_walk(
    events: Iterable[TaskEvent],
) -> list[tuple[TaskState, TaskEvent, TaskState | str]]:
    """Replay events and record (state_before, event, outcome)."""
    state = TaskState.PENDING
    trace = []

    for event in events:
        state_before = state

        try:
            outcome = next_state(state, event)
        except IllegalTransition:
            outcome = "illegal"
        else:
            state = outcome

        trace.append((state_before, event, outcome))

    return trace


# Group A: input strictness


@given(non_state=NON_STATE_INPUTS, event=st.sampled_from(list(TaskEvent)))
def test_next_state_rejects_non_state_inputs(non_state, event):
    with pytest.raises(TypeError):
        next_state(non_state, event)


@given(state=st.sampled_from(list(TaskState)), non_event=NON_EVENT_INPUTS)
def test_next_state_rejects_non_event_inputs(state, non_event):
    with pytest.raises(TypeError):
        next_state(state, non_event)


@given(non_state=NON_STATE_INPUTS, non_event=NON_EVENT_INPUTS)
def test_next_state_rejects_both_invalid_inputs(non_state, non_event):
    with pytest.raises(TypeError):
        next_state(non_state, non_event)


@given(non_event=NON_EVENT_INPUTS)
def test_legal_sources_rejects_non_event_inputs(non_event):
    with pytest.raises(TypeError):
        legal_sources(non_event)


# Group C: legal-biased walks


@given(events=legal_biased_walks())
def test_oracle_legal_walks_never_raise_illegal_transition(events):
    trace = replay_walk(events)

    visited_states = {TaskState.PENDING}
    for _, _, outcome in trace:
        if isinstance(outcome, TaskState):
            visited_states.add(outcome)

    for state in visited_states:
        hypothesis_event(state.name)

    assert all(outcome != "illegal" for _, _, outcome in trace)


@given(state=st.sampled_from(sorted(NON_TERMINAL_STATES, key=lambda item: item.name)))
def test_cancel_is_available_from_every_non_terminal_state(state):
    assert next_state(state, TaskEvent.CANCEL) is TaskState.CANCELLED


@given(events=legal_biased_walks())
def test_lifecycle_events_follow_required_order(events):
    trace = replay_walk(events)

    successful_events = [
        (index, event) for index, (_, event, outcome) in enumerate(trace) if outcome != "illegal"
    ]

    claim_indices = [index for index, event in successful_events if event is TaskEvent.CLAIMED]

    for claim_index in claim_indices:
        prior_events = [event for index, event in successful_events if index < claim_index]

        assert TaskEvent.DISPATCHED in prior_events
        assert TaskEvent.DEPS_SATISFIED in prior_events

        assert prior_events.index(TaskEvent.DEPS_SATISFIED) < prior_events.index(
            TaskEvent.DISPATCHED
        )


def test_retry_cycle_can_repeat_fifty_times():
    state = next_state(TaskState.PENDING, TaskEvent.DEPS_SATISFIED)
    state = next_state(state, TaskEvent.DISPATCHED)
    state = next_state(state, TaskEvent.CLAIMED)

    assert state is TaskState.RUNNING

    for _ in range(50):
        state = next_state(state, TaskEvent.RETRY_SCHEDULED)
        assert state is TaskState.RETRY_WAIT

        state = next_state(state, TaskEvent.RETRY_DUE)
        assert state is TaskState.READY

        state = next_state(state, TaskEvent.DISPATCHED)
        assert state is TaskState.QUEUED

        state = next_state(state, TaskEvent.CLAIMED)
        assert state is TaskState.RUNNING

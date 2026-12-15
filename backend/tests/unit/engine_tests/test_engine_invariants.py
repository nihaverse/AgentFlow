from collections import deque

from engine.errors import IllegalTransition
from engine.states import AUTOMATIC_TERMINAL_STATES, TaskEvent, TaskState
from engine.transitions import next_state


def get_actual_graph() -> dict[TaskState, dict[TaskEvent, TaskState]]:
    """Discover legal transitions using only the public engine API."""
    graph = {state: {} for state in TaskState}

    for state in TaskState:
        for event in TaskEvent:
            try:
                target = next_state(state, event)
            except IllegalTransition:
                continue

            graph[state][event] = target

    return graph


def reachable_states(
    graph: dict[TaskState, dict[TaskEvent, TaskState]],
    start: TaskState,
) -> set[TaskState]:
    """Return all states reachable from start using graph traversal."""
    visited = {start}
    queue = deque([start])

    while queue:
        current = queue.popleft()

        for target in graph[current].values():
            if target not in visited:
                visited.add(target)
                queue.append(target)

    return visited


def test_every_state_is_reachable_from_pending():
    graph = get_actual_graph()

    assert reachable_states(graph, TaskState.PENDING) == set(TaskState)


def test_every_non_terminal_state_has_a_path_to_automatic_terminal():
    graph = get_actual_graph()

    for state in TaskState:
        if state in AUTOMATIC_TERMINAL_STATES:
            continue

        reachable = reachable_states(graph, state)

        assert reachable & AUTOMATIC_TERMINAL_STATES, (
            f"{state.name} has no path to an automatic terminal state"
        )


def test_engine_has_no_self_loops():
    graph = get_actual_graph()

    for source, transitions in graph.items():
        for event, target in transitions.items():
            assert source is not target, f"Self-loop found: {source.name} + {event.name}"


def test_failed_can_only_exit_through_manual_retry():
    graph = get_actual_graph()

    assert graph[TaskState.FAILED] == {
        TaskEvent.MANUAL_RETRY: TaskState.READY,
    }


def test_skipped_can_only_exit_through_restore():
    graph = get_actual_graph()

    assert graph[TaskState.SKIPPED] == {
        TaskEvent.RESTORE: TaskState.PENDING,
    }

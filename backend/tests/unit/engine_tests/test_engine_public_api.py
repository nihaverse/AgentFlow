import engine

EXPECTED_PUBLIC_API = {
    "TaskState",
    "TaskEvent",
    "AUTOMATIC_TERMINAL_STATES",
    "PERMANENT_STATES",
    "NON_TERMINAL_STATES",
    "MANUAL_ONLY_EVENTS",
    "next_state",
    "legal_sources",
    "IllegalTransition",
}


def test_engine_exports_exactly_the_public_api():
    assert set(engine.__all__) == EXPECTED_PUBLIC_API
    assert len(engine.__all__) == len(EXPECTED_PUBLIC_API)
    assert all(hasattr(engine, name) for name in EXPECTED_PUBLIC_API)

import ast
from pathlib import Path

FORBIDDEN_IMPORTS = {
    "django",
    "rest_framework",
    "psycopg",
    "pika",
    "redis",
    "requests",
    "httpx",
    "apps",
    "messaging",
    "worker",
    "gateway",
    "observability",
    "config",
}


def get_import_roots(source: str) -> set[str]:
    """Extract root module names from Python import statements."""
    tree = ast.parse(source)
    import_roots = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                import_roots.add(alias.name.split(".")[0])

        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                import_roots.add(node.module.split(".")[0])

    return import_roots


def test_engine_has_no_infrastructure_imports():
    engine_dir = Path(__file__).resolve().parents[2] / "engine"
    source_files = sorted(engine_dir.rglob("*.py"))

    assert source_files, "No Python source files found in backend/engine/"

    violations = []

    for source_file in source_files:
        source = source_file.read_text(encoding="utf-8")
        imported_roots = get_import_roots(source)

        forbidden = imported_roots & FORBIDDEN_IMPORTS

        for module in sorted(forbidden):
            violations.append(f"{source_file}: {module}")

    assert not violations, "Engine contains forbidden infrastructure imports:\n" + "\n".join(
        violations
    )


def test_engine_package_imports():
    from engine import (
        IllegalTransition,
        TaskEvent,
        TaskState,
        legal_sources,
        next_state,
    )

    assert (
        next_state(
            TaskState.PENDING,
            TaskEvent.DEPS_SATISFIED,
        )
        is TaskState.READY
    )

    assert TaskState.PENDING in legal_sources(TaskEvent.DEPS_SATISFIED)
    assert issubclass(IllegalTransition, Exception)

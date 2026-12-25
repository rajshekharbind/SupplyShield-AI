"""Regression checks ensuring backend/Dockerfile bundles all runtime modules."""

from pathlib import Path

DOCKERFILE = Path(__file__).resolve().parent.parent / "backend" / "Dockerfile"
DOCKERIGNORE = Path(__file__).resolve().parent.parent / ".dockerignore"


def test_backend_dockerfile_copies_runtime_modules_and_extras() -> None:
    content = DOCKERFILE.read_text(encoding="utf-8")

    for required in (
        "COPY backend/app ./backend/app",
        "COPY agents ./agents",
        "COPY ml ./ml",
        "COPY rag ./rag",
        "COPY integrations ./integrations",
        'pip install "./backend[ml,agents]"',
        "libgomp1",
        "PYTHONPATH=/app",
        "USER appuser",
    ):
        assert required in content, f"Missing {required!r} in backend/Dockerfile"


def test_root_dockerignore_excludes_secrets_and_build_artifacts() -> None:
    content = DOCKERIGNORE.read_text(encoding="utf-8")

    for entry in (".env", ".git", "apps/web/node_modules", "*.sqlite"):
        assert entry in content, f"Missing {entry!r} in .dockerignore"

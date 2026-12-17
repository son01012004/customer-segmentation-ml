"""Backend entry point: ``python -m backend.app.main`` or ``uvicorn``."""

from __future__ import annotations

import uvicorn

from backend.app.main import app

__all__ = ["app", "main"]


def main() -> None:
    """Serve the API on http://127.0.0.1:8000 (uvicorn)."""
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":  # pragma: no cover
    main()

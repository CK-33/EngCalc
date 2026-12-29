"""Testes de fumaça da aplicação Streamlit (com timeout seguro no Windows)."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).parents[1] / "app" / "streamlit_app.py"


def test_import_engcalc() -> None:
    import engcalc  # noqa: F401


def test_app_abre() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run(timeout=15)
    assert not at.exception

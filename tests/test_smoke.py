from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_imports():
    import engcalc
    import ui

    assert engcalc is not None
    assert ui is not None


def test_app_abre():
    app = Path(__file__).parents[1] / "app" / "streamlit_app.py"
    resultado = AppTest.from_file(str(app)).run()

    assert not resultado.exception
    assert any("n?o implementado" in item.value for item in resultado.markdown)

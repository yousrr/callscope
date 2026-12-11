"""Run each screen without starting a browser or an AI job."""

import os
from pathlib import Path

os.environ["CALLSCOPE_DATA_FOLDER"] = "test-results/ui-unit-data"

from streamlit.testing.v1 import AppTest


def test_empty_pages_and_language_selector():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=30)
    app.run()
    assert not app.exception
    for page in ("analyze","journal","settings","overview"):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception
    app.sidebar.selectbox[0].set_value("fr").run()
    assert not app.exception
    assert any("Chaque conversation" in item.value for item in app.markdown)

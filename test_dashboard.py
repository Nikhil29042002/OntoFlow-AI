from unittest.mock import MagicMock
from streamlit.testing.v1 import AppTest
import advisor
import pytest


@pytest.mark.parametrize(
    "label,expected", [("payroll", "payroll"), ("unknown", None), ("unlisted", "vpn")]
)
def test_groq(monkeypatch, label, expected):
    monkeypatch.setenv("GROQ_API_KEY", "fake")
    factory = MagicMock()
    monkeypatch.setattr(advisor, "Groq", factory)
    client = factory.return_value.__enter__.return_value
    client.chat.completions.create.return_value.choices[0].message.content = label
    assert advisor.suggest("vpn unavailable", True)[0] == expected


def test_dashboard(monkeypatch):
    monkeypatch.setenv("DESK_MODE", "local")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    from tempfile import TemporaryDirectory
    from pathlib import Path

    with TemporaryDirectory(dir=".") as folder:
        monkeypatch.setenv("DESK_DB", str(Path(folder).resolve() / "test.sqlite"))
        page = AppTest.from_file("dashboard.py", default_timeout=30).run()
        assert not page.exception
        page.button[3].click().run()
        assert page.selectbox[0].value == "vpn"
        page.button[4].click().run()
        assert not page.exception
        assert page.session_state["last"]["result"] == "completed"
        page.button[2].click().run()
        page.button[3].click().run()
        assert page.selectbox[0].value is None

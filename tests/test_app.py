import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


def test_app_loads_with_no_uploads():
    at = AppTest.from_file(str(__import__("pathlib").Path(__file__).parents[1] / "app" / "streamlit_app.py"), default_timeout=30).run()
    assert not at.exception
    assert any("at least two" in i.value for i in at.info)


def test_upload_rejects_non_pdf(tmp_path):
    from specmismatch.workflow import analyze_uploads
    with pytest.raises(ValueError):
        analyze_uploads(tmp_path, {"evil.pdf": b"MZ not a pdf"})

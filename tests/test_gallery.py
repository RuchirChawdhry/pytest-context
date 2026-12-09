"""Keep terminal replay and generated indexes aligned with real captures."""

from pathlib import Path

import pytest

BENCH = Path(__file__).resolve().parents[1] / "benchmarks"


# Import the standalone benchmark tools without relying on an installed package.
@pytest.fixture
def gallery_tools(monkeypatch):
    monkeypatch.syspath_prepend(str(BENCH))
    import capture_terminal
    import gallery

    return capture_terminal, gallery


# A single large JSONL record must span pages rather than scroll out of view.
def test_long_record(gallery_tools):
    capture, _ = gallery_tools
    record = "a" * (capture.COLS * capture.MAX_ROWS * 3 + 17)
    pages = capture.paginate([record])
    assert len(pages) > 1
    assert "".join(line for page in pages for line in page) == record
    assert all(
        sum(capture.visual_rows(line) for line in page) <= capture.MAX_ROWS - 4
        for page in pages
    )


# Show portable commands while retaining the exact captured argv in metadata.
def test_display_command(gallery_tools, tmp_path):
    capture, _ = gallery_tools
    suite = tmp_path / "suite"
    command = [
        "/very/long/env/bin/python",
        "-m",
        "pytest",
        f"--context-output=jsonl={tmp_path / 'report.jsonl'}",
        "success_cases.py",
    ]
    record = {"command": command, "cwd": str(suite)}
    assert capture.display_command(record, tmp_path) == (
        "python -m pytest --context-output=jsonl=../report.jsonl success_cases.py"
    )
    assert record["command"][0] == "/very/long/env/bin/python"


# All 16 configurations must have real, consecutive capture paths.
def test_gallery_index(gallery_tools, tmp_path):
    _, gallery = gallery_tools
    for name in gallery.REPORTERS:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "success.png").touch()
        (folder / "failure-01.png").touch()
        (folder / "failure-02.png").touch()
    content = gallery.render(tmp_path, "https://example.com/ci")
    assert "48 actual PNGs" in content
    assert "pytest-context (jsonl stdout)" in content
    assert "pytest-context (native terminal + live)" in content
    assert "pytest-context-text/failure-02.png" in content
    (tmp_path / "pytest-context-text" / "failure-01.png").unlink()
    with pytest.raises(ValueError, match="nonconsecutive"):
        gallery.render(tmp_path, "https://example.com/ci")

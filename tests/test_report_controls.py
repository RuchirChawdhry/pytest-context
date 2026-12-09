"""Exercise report-only controls via real pytest invocations."""
from test_context_v02 import run_suite


# Explicit projection retains the identity and location and removes unwanted evidence.
def test_field_selection(tmp_path):
    (tmp_path / "test_fields.py").write_text("def test_bad():\n    print('visible')\n    assert 1 == 2\n")
    code, records = run_suite(tmp_path, "--context-include", "assertion,stdout", "--context-exclude", "stdout")
    assert code == 1
    failure = records[1]
    assert failure["nodeid"].endswith("::test_bad")
    assert failure["error"]["type"] == "AssertionError"
    assert failure["error"]["frames"][-1]["line"] == 3
    assert "source" not in failure["error"]["frames"][-1]
    assert "assertion" in failure["error"]
    assert "related_calls" not in failure["error"]
    assert "streams" not in failure


# Named profiles configure exports; explicit CLI selection wins.
def test_profiles(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[tool.pytest-context.profiles.agent]\ninclude = ["assertion"]\nverbosity = "minimal"\n')
    (tmp_path / "test_fields.py").write_text("def test_bad():\n    print('visible')\n    assert 1 == 2\n")
    _, records = run_suite(tmp_path, "--context-profile", "agent", "--context-include", "stdout", "--context-verbosity", "full")
    assert "assertion" not in records[1]["error"]
    assert any("visible" in s["text"] for s in records[1]["streams"])

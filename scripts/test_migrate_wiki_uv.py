"""Focused smoke checks for the Wiki migration."""

import unittest

from migrate_wiki_uv import migrate


class MigrationTests(unittest.TestCase):
    def test_commands(self):
        # Check editable installs, shell commands and inline examples.
        source = '    python -m pip install -e .\n    python -m pytest -q\n    pytest-context failures\n    python benchmarks/run.py\n'
        expected = '    uv sync --extra test\n    uv run pytest -q\n    uv run pytest-context failures\n    uv run python benchmarks/run.py\n'
        self.assertEqual(migrate(source), expected)
        self.assertEqual(migrate(expected), expected)
        self.assertEqual(migrate('Run `pytest --context` with `pytest-context`.\n'), 'Run `uv run pytest --context` with `pytest-context`.\n')
        self.assertEqual(migrate('    pip install -e ".[test]"\n'), '    uv sync --extra test\n')

    def test_preservation(self):
        # Do not modify prose, other packages or non-shell fenced code.
        source = 'pytest is a framework.\n    pip install other\n```python\npytest = 1\n```\n'
        self.assertEqual(migrate(source), source)
        self.assertEqual(migrate('```bash\r\n$ pytest -q\r\n```\r\n'), '```bash\r\n$ uv run pytest -q\r\n```\r\n')


if __name__ == "__main__":
    unittest.main()

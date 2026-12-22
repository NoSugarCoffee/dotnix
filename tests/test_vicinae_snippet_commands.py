"""Exercise the snippet command generator against real files in a temp dir."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("snippet_commands", REPO / "apps" / "vicinae" / "snippet_commands.py")
assert _spec is not None and _spec.loader is not None
snippet_commands = importlib.util.module_from_spec(_spec)
sys.modules["snippet_commands"] = snippet_commands
_spec.loader.exec_module(snippet_commands)


def text_snippet(identifier: str, name: str, text: str) -> dict[str, object]:
    return {"id": identifier, "name": name, "data": {"text": text}, "createdAt": 0, "apps": []}


class SnippetCommandsTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.snippets = Path(directory.name) / "snippets.json"
        self.scripts = Path(directory.name) / "scripts"

    def sync(self, *snippets: dict[str, object]) -> None:
        self.snippets.write_text(json.dumps(snippets))
        snippet_commands.main(self.snippets, self.scripts)

    def names(self) -> list[str]:
        return sorted(script.name for script in self.scripts.iterdir())

    def test_command_is_titled_by_name_and_never_holds_the_text(self) -> None:
        self.sync(text_snippet("snp-1", "my\nlogin", "hunter2"))

        script = (self.scripts / "generated-snippet-snp-1.js").read_text()
        self.assertIn("// @vicinae.title my login\n", script)
        self.assertNotIn("hunter2", script)

    def test_removed_snippet_loses_its_command_and_other_scripts_stay(self) -> None:
        self.sync(text_snippet("snp-1", "a", "x"), text_snippet("snp-2", "b", "y"))
        (self.scripts / "snippet-mine.js").write_text("")

        self.sync(text_snippet("snp-2", "b", "y"))

        self.assertEqual(self.names(), ["generated-snippet-snp-2.js", "snippet-mine.js"])

    def test_file_snippets_are_skipped(self) -> None:
        self.sync({"id": "snp-1", "name": "f", "data": {"file": "/tmp/f"}})

        self.assertEqual(self.names(), [])

    def test_missing_snippets_file_changes_nothing(self) -> None:
        snippet_commands.main(self.snippets, self.scripts)

        self.assertFalse(self.scripts.exists())


if __name__ == "__main__":
    unittest.main()

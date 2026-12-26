"""Exercise managed_settings through its sync interface, against real files in a temp dir."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("managed_settings", REPO / "lib" / "managed_settings.py")
assert _spec is not None and _spec.loader is not None
managed_settings = importlib.util.module_from_spec(_spec)
sys.modules["managed_settings"] = managed_settings
_spec.loader.exec_module(managed_settings)

CODEX_MANAGED = (REPO / "apps" / "codex" / "managed.toml").read_text()
CODEX_SEED = (REPO / "apps" / "codex" / "config.toml").read_text()


def render_claude_managed_settings() -> str:
    return subprocess.run(
        [
            "nix-instantiate", "--eval", "--strict", "--json",
            "--expr", f"import {REPO / 'apps' / 'claude-code' / 'settings.nix'} {{ proxyUrl = \"\"; noProxy = \"\"; }}",
        ],
        check=True, capture_output=True, text=True,
    ).stdout


class ManagedSettingsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def test_fresh_codex_config_is_seed_plus_managed_keys(self) -> None:
        target = self.dir / ".codex" / "config.toml"

        self.assertTrue(managed_settings.sync("toml", CODEX_MANAGED, CODEX_SEED, target, 0o600))

        config = tomllib.loads(target.read_text())
        self.assertEqual(config["file_opener"], "cursor")
        for key, value in tomllib.loads(CODEX_MANAGED).items():
            self.assertEqual(config[key], value)
        self.assertEqual(os.stat(target).st_mode & 0o777, 0o600)

    def test_json_with_comment_lines_is_merged(self) -> None:
        target = self.dir / "settings.json"
        target.write_text('// written by the app\n{\n  // note\n  "url": "https://example.com"\n}\n')

        managed_settings.sync("json", '{"alias": "b"}', "{}", target, 0o644)

        self.assertEqual(json.loads(target.read_text()), {"url": "https://example.com", "alias": "b"})

    def test_toml_resets_managed_keys_and_keeps_trust_decisions(self) -> None:
        target = self.dir / "config.toml"
        target.write_text(
            '# mine\nmodel = "old"\nfile_opener = "vscode"\n\n[projects."/work"]\ntrust_level = "trusted"\n'
        )

        managed_settings.sync("toml", 'model = "new"\nsandbox_mode = "read-only"\n', "", target, 0o600)

        self.assertEqual(
            target.read_text(),
            '# mine\nmodel = "new"\nfile_opener = "vscode"\n\nsandbox_mode = "read-only"\n'
            '[projects."/work"]\ntrust_level = "trusted"\n',
        )

    def test_toml_leaves_a_same_named_key_inside_a_table_alone(self) -> None:
        target = self.dir / "config.toml"
        target.write_text('model = "new"\n\n[profiles.fast]\nmodel = "mini"\n')

        changed = managed_settings.sync("toml", 'model = "new"\n', "", target, 0o600)

        self.assertFalse(changed)
        self.assertIn('model = "mini"', target.read_text())

    def test_toml_sets_managed_key_inside_an_existing_table_and_keeps_its_siblings(self) -> None:
        current = 'model = "m"\n\n[features]\nhooks = true\nmemories = true\n\n[tui]\nnotifications = true\n'

        merged = managed_settings.merge_toml(current, "[features]\nmemories = false\n")

        self.assertEqual(
            merged, 'model = "m"\n\n[features]\nhooks = true\nmemories = false\n\n[tui]\nnotifications = true\n'
        )

    def test_toml_adds_managed_key_to_an_existing_table_that_lacks_it(self) -> None:
        merged = managed_settings.merge_toml("[features]\nhooks = true\n", "[features]\nmemories = false\n")

        self.assertEqual(tomllib.loads(merged)["features"], {"hooks": True, "memories": False})

    def test_toml_appends_a_missing_managed_table(self) -> None:
        merged = managed_settings.merge_toml('model = "m"', "[features]\nmemories = false\n")

        self.assertEqual(merged, 'model = "m"\n\n[features]\nmemories = false\n')

    def test_toml_leaves_a_same_named_table_key_in_another_table_alone(self) -> None:
        current = "[profiles.fast.features]\nmemories = true\n"

        merged = managed_settings.merge_toml(current, "[features]\nmemories = false\n")

        config = tomllib.loads(merged)
        self.assertIs(config["profiles"]["fast"]["features"]["memories"], True)
        self.assertIs(config["features"]["memories"], False)

    def test_toml_refuses_a_managed_key_it_cannot_rewrite(self) -> None:
        with self.assertRaises(managed_settings.ManagedSettingsError):
            managed_settings.merge_toml("features.memories = true\n", "[features]\nmemories = false\n")

    def test_managed_toml_with_nested_tables_is_rejected(self) -> None:
        with self.assertRaises(managed_settings.ManagedSettingsError):
            managed_settings.merge_toml("", "[tui.sub]\nnotifications = true\n")

    def test_switch_turns_codex_memories_back_off(self) -> None:
        target = self.dir / "config.toml"
        target.write_text('model = "m"\n\n[features]\nhooks = true\nmemories = true\n')

        managed_settings.sync("toml", CODEX_MANAGED, CODEX_SEED, target, 0o600)

        self.assertEqual(tomllib.loads(target.read_text())["features"], {"hooks": True, "memories": False})

    def test_json_deep_merges_objects_and_replaces_arrays(self) -> None:
        target = self.dir / "settings.json"
        target.write_text(json.dumps({
            "env": {"KEEP": "1", "HTTP_PROXY": "old"},
            "permissions": {"deny": ["Read(a)", "Read(b)"], "allow": ["Bash"]},
            "enabledPlugins": {"x": True},
        }))
        managed = json.dumps({"env": {"HTTP_PROXY": "new"}, "permissions": {"deny": ["Read(.env)"]}})

        managed_settings.sync("json", managed, "{}\n", target, 0o644)

        self.assertEqual(json.loads(target.read_text()), {
            "env": {"KEEP": "1", "HTTP_PROXY": "new"},
            "permissions": {"deny": ["Read(.env)"], "allow": ["Bash"]},
            "enabledPlugins": {"x": True},
        })

    def test_switch_turns_claude_auto_memory_back_off_after_memory_toggle(self) -> None:
        target = self.dir / "settings.json"
        target.write_text(json.dumps({"autoMemoryEnabled": True}))

        managed_settings.sync("json", render_claude_managed_settings(), "{}\n", target, 0o644)

        self.assertIs(json.loads(target.read_text())["autoMemoryEnabled"], False)

    def test_fresh_antigravity_settings_creates_managed_keys_with_mode_600(self) -> None:
        managed = (REPO / "apps" / "antigravity-cli" / "managed.json").read_text()
        target = self.dir / ".gemini" / "antigravity-cli" / "settings.json"

        self.assertTrue(managed_settings.sync("json", managed, "{}\n", target, 0o600))

        self.assertEqual(json.loads(target.read_text()), json.loads(managed))
        self.assertEqual(os.stat(target).st_mode & 0o777, 0o600)

    def test_switch_resets_antigravity_managed_keys_and_keeps_machine_state(self) -> None:
        managed = (REPO / "apps" / "antigravity-cli" / "managed.json").read_text()
        target = self.dir / ".gemini" / "antigravity-cli" / "settings.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({
            "model": "Gemini Neon (High)",
            "trustedWorkspaces": ["/work"],
            "agentMode": "auto",
            "toolPermission": "request-review",
            "enableTerminalSandbox": True,
        }))

        self.assertTrue(managed_settings.sync("json", managed, "{}\n", target, 0o600))

        settings = json.loads(target.read_text())
        self.assertEqual(settings["model"], "Gemini Neon (High)")
        self.assertEqual(settings["trustedWorkspaces"], ["/work"])
        self.assertIs(settings["enableTerminalSandbox"], False)
        for key, value in json.loads(managed).items():
            self.assertEqual(settings[key], value)

    def test_json_keeps_non_ascii_unescaped(self) -> None:
        target = self.dir / "settings.json"
        target.write_text('{"note": "中文"}')

        managed_settings.sync("json", '{"theme": "dark"}', "{}\n", target, 0o644)

        self.assertIn("中文", target.read_text())

    def test_unchanged_file_is_not_rewritten(self) -> None:
        target = self.dir / "settings.json"
        target.write_text('{\n  "theme": "dark"\n}\n')
        os.chmod(target, 0o640)

        self.assertFalse(managed_settings.sync("json", '{"theme": "dark"}', "{}\n", target, 0o644))
        self.assertEqual(os.stat(target).st_mode & 0o777, 0o640)

    def test_malformed_machine_file_fails_without_touching_it(self) -> None:
        for fmt, broken in (("json", "{not json"), ("toml", "model = ")):
            target = self.dir / f"broken.{fmt}"
            target.write_text(broken)
            with self.assertRaises(managed_settings.ManagedSettingsError):
                managed_settings.sync(fmt, "{}" if fmt == "json" else "", "", target, 0o600)
            self.assertEqual(target.read_text(), broken)

    def test_symlinked_target_is_refused(self) -> None:
        real = self.dir / "store.json"
        real.write_text("{}")
        link = self.dir / "settings.json"
        link.symlink_to(real)

        with self.assertRaises(managed_settings.ManagedSettingsError):
            managed_settings.sync("json", '{"theme": "dark"}', "{}\n", link, 0o644)

    def test_cli_reports_a_malformed_file_as_a_clean_exit(self) -> None:
        target = self.dir / "settings.json"
        target.write_text("{not json")
        managed = self.dir / "managed.json"
        managed.write_text("{}")

        with self.assertRaises(SystemExit) as raised:
            managed_settings.main(["--format", "json", "--managed", str(managed), "--mode", "644", str(target)])
        self.assertIn("malformed", str(raised.exception.code))


if __name__ == "__main__":
    unittest.main()

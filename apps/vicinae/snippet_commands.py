"""Give every Vicinae snippet its own script command.

Vicinae lists script commands in root search but not snippets, which otherwise
take a detour through "Manage Snippets". The generated scripts hold a snippet's
id and name, never its text: they read that from snippets.json when run.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

# Files with this prefix are deleted once their snippet is gone, so it must not match a hand-written script.
PREFIX = "generated-snippet-"

TEMPLATE = """\
// @vicinae.schemaVersion 1
// @vicinae.title {title}
// @vicinae.mode silent
// @vicinae.packageName Snippets
// @vicinae.exec ["/usr/bin/osascript", "-l", "JavaScript"]
ObjC.import('AppKit');

function run() {{
  const json = $.NSString.stringWithContentsOfFileEncodingError({path}, $.NSUTF8StringEncoding, null).js;
  const snippet = JSON.parse(json).find((candidate) => candidate.id === {id});
  if (!snippet) throw new Error('This snippet no longer exists in Vicinae');

  const pasteboard = $.NSPasteboard.generalPasteboard;
  pasteboard.clearContents;
  pasteboard.setStringForType(snippet.data.text, 'public.utf8-plain-text');
  // Clipboard managers skip entries carrying this type, which keeps secrets out of their history.
  pasteboard.setStringForType('', 'org.nspasteboard.ConcealedType');
  return 'Copied ' + snippet.name;
}}
"""


@dataclass(frozen=True)
class Snippet:
    id: str
    name: str


def parse_snippets(text: str) -> list[Snippet]:
    """Text snippets only: a file snippet has no text to copy."""
    return [Snippet(id=raw["id"], name=raw["name"]) for raw in json.loads(text) if "text" in raw["data"]]


def render_commands(snippets: list[Snippet], snippets_file: Path) -> dict[str, str]:
    return {
        f"{PREFIX}{snippet.id}.js": TEMPLATE.format(
            title=" ".join(snippet.name.split()),
            path=json.dumps(str(snippets_file)),
            id=json.dumps(snippet.id),
        )
        for snippet in snippets
    }


def sync(snippets_file: Path, scripts: Path) -> None:
    commands = render_commands(parse_snippets(snippets_file.read_text()), snippets_file)
    scripts.mkdir(parents=True, exist_ok=True)
    for stale in scripts.glob(f"{PREFIX}*.js"):
        if stale.name not in commands:
            stale.unlink()
    for name, content in commands.items():
        script = scripts / name
        if not script.exists() or script.read_text() != content:
            script.write_text(content)


def main(snippets_file: Path, scripts: Path) -> None:
    # Vicinae creates the file on first launch, and launchd runs this again then.
    if snippets_file.exists():
        sync(snippets_file, scripts)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))

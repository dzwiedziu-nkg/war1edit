"""Check the release tag and print the outputs used by the release workflow."""
import sys
import tomllib
from pathlib import Path

with open("pyproject.toml", "rb") as project:
    version = tomllib.load(project)["project"]["version"]
tag = sys.argv[1]
if tag != f"v{version}":
    raise SystemExit(f"Expected tag v{version}, got {tag}")

notes = Path(".github/release-notes") / f"{tag}.md"
if not notes.is_file():
    notes = notes.with_name("default.md")
print(f"version={version}")
print(f"notes={notes.as_posix()}")

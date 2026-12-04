import subprocess
import sys
from pathlib import Path

import pytest


def release_metadata(root, tag):
    script = Path(__file__).resolve().parents[1] / ".github" / "release-metadata.py"
    (root / "pyproject.toml").write_text('[project]\nversion = "1.2.3"\n')
    return subprocess.run([sys.executable, script, tag], cwd=root, text=True, capture_output=True)


@pytest.mark.parametrize("custom", [False, True])
def test_release_notes_for_matching_tag(tmp_path, custom):
    notes = tmp_path / ".github/release-notes/v1.2.3.md"
    if custom:
        notes.parent.mkdir(parents=True)
        notes.write_text("Custom notes")
    result = release_metadata(tmp_path, "v1.2.3")
    result.check_returncode()
    filename = "v1.2.3.md" if custom else "default.md"
    assert result.stdout.splitlines() == ["version=1.2.3", f"notes=.github/release-notes/{filename}"]


def test_release_rejects_mismatched_tag(tmp_path):
    result = release_metadata(tmp_path, "v1.2.4")
    assert result.returncode != 0
    assert "Expected tag v1.2.3, got v1.2.4" in result.stderr

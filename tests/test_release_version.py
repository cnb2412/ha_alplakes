"""Tests for the release check that compares the tag with the manifest version."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).parent.parent / ".github" / "scripts" / "check_release_version.py"
)


def run_check(tmp_path: Path, tag: str) -> subprocess.CompletedProcess[str]:
    """Run the check for a tag against a manifest with version 1.2.3."""
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"version": "1.2.3"}), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), tag, str(manifest)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_step_02_matching_tag_passes(tmp_path: Path) -> None:
    """STEP-02 (ADR-007): a tag that matches the manifest version is accepted."""
    result = run_check(tmp_path, "v1.2.3")

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("tag", ["v1.2.4", "1.2.3", "v1.2", "v1.2.3-beta", ""])
def test_step_02_other_tag_fails(tmp_path: Path, tag: str) -> None:
    """STEP-02 (ADR-007): a different version or a wrong tag format is rejected."""
    result = run_check(tmp_path, tag)

    assert result.returncode == 1
    assert "v1.2.3" in result.stderr

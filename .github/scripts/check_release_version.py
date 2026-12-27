"""Check that a release tag matches the version in manifest.json (ADR-007).

Usage: check_release_version.py TAG [MANIFEST]
"""

import json
import re
import sys
from pathlib import Path

DEFAULT_MANIFEST = Path("custom_components/alplakes/manifest.json")


def main() -> int:
    """Return 0 if the tag is vX.Y.Z and X.Y.Z is the manifest version, else 1."""
    tag = sys.argv[1]
    manifest = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_MANIFEST
    version = json.loads(manifest.read_text(encoding="utf-8"))["version"]

    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag) or tag != f"v{version}":
        print(
            f"Release tag {tag!r} does not match: {manifest} has version {version}, "
            f"so the tag must be v{version} (format vX.Y.Z).",
            file=sys.stderr,
        )
        return 1

    print(f"Release tag {tag} matches {manifest}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

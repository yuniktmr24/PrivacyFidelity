"""Prevent publishing a ZIP that opens an older installer or review checklist."""

import json
import tomllib
from pathlib import Path

from privacyfidelity import __version__

ROOT = Path(__file__).resolve().parents[2]


def test_preview_version_consistency():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    assert version == __version__
    assert f'VERSION = "{version}"' in (ROOT / "install.py").read_text()
    assert f'version: "{version}"' in (ROOT / "CITATION.cff").read_text()
    assert version in (ROOT / "docs/START_HERE.md").read_text().splitlines()[0]
    web = ROOT / "apps/web"
    assert json.loads((web / "package.json").read_text())["version"] == version.replace(
        "a", "-alpha."
    )
    for name in ("review-center.html", "review-center.js", "review-center.css"):
        original = (web / "public/assets" / name).read_bytes()
        assert original == (ROOT / "packages/core/privacyfidelity/web/assets" / name).read_bytes()
        if not name.endswith(".css"):
            assert version.encode() in original

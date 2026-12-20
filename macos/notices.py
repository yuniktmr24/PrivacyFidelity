"""Collect notices for the local Apple Silicon preview before code signing."""

import os
import shutil
import sys
from importlib.metadata import distribution
from pathlib import Path

root = Path(os.environ.get("PF_SOURCE", Path(__file__).resolve().parents[1]))
dest = Path(sys.argv[1]) / "Licenses"
dest.mkdir(exist_ok=True)
shutil.copy2(root / "LICENSE", dest / "PrivacyFidelity.txt")
shutil.copy2(root / "apps/web/public/assets/Vue-LICENSE.txt", dest / "Vue.txt")
shutil.copy2(Path(os.__file__).with_name("LICENSE.txt"), dest / "Python.txt")
versions = [f"Python {sys.version.split()[0]}"]
for name in (
    "annotated-types anyio certifi click fastapi greenlet h11 httpcore httpx idna "
    "playwright publicsuffixlist pydantic pydantic_core pyee starlette typing_extensions "
    "typing-inspection uvicorn pyinstaller"
).split():
    dist = distribution(name)
    versions.append(f"{dist.name} {dist.version}")
    notices = [
        p for p in dist.files
        if "dist-info" in str(p) and p.name.lower().startswith(("licen", "copyi", "notice"))
    ]
    if not notices:
        raise ValueError("Missing license for " + name)
    for f in notices:
        shutil.copy2(dist.locate_file(f), dest / f"{name}-{f.name}")

(dest / "Versions.txt").write_text(
    "\n".join(versions) + "\n\nSee also the licenses in Resources/Browsers and "
    "Resources/Runtime/_internal/playwright/driver and its package folder.\n"
)

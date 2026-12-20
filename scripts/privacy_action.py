"""Load only the package from the pinned Action checkout, even in a foreign workspace."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages/core"))
from privacyfidelity.privacy_action import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())

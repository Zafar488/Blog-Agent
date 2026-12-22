from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402


def main() -> int:
    get_settings.cache_clear()
    settings = get_settings()
    report = settings.validate_integrations()
    print(json.dumps(report, indent=2))
    missing_any = any(bool(v.get("missing")) for v in report.values())
    return 1 if missing_any else 0


if __name__ == "__main__":
    raise SystemExit(main())

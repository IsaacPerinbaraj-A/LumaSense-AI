"""Write the API's OpenAPI schema to a file.

The web client's types are generated from this, so it is committed rather than
fetched from a running service: generating types must not require a database, a
server, or someone remembering to start one.

    python services/api/scripts/export_openapi.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
for _root in (_REPO_ROOT / "services" / "api", _REPO_ROOT / "packages" / "shared" / "python"):
    if str(_root) not in sys.path:
        sys.path.insert(0, str(_root))

from lumasense_api.main import create_app
from lumasense_api.settings import Settings

DESTINATION = _REPO_ROOT / "packages" / "shared" / "openapi" / "lumasense-api.json"


def export() -> Path:
    """Write the schema.

    Built from a throwaway Settings rather than the environment, so the output
    is identical on every machine and a developer's `.env` cannot leak a host
    name into a committed file.

    Returns:
        The path written.
    """
    app = create_app(Settings(database_url="sqlite+aiosqlite://", db_schema=""))
    schema = app.openapi()
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    DESTINATION.write_text(
        json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return DESTINATION


if __name__ == "__main__":
    path = export()
    print(f"wrote {path.relative_to(_REPO_ROOT)}")

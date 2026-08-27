"""Write the API's OpenAPI schema to a file.

The web client's types are generated from this, so it is committed rather than
fetched from a running service: generating types must not require a database, a
server, or someone remembering to start one.

    python backend/scripts/export_openapi.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# backend/scripts/export_openapi.py -> backend/scripts -> backend -> repo root.
_REPO_ROOT = Path(__file__).resolve().parents[2]

# `lumasense_api` and `lumasense_shared` both live under backend/ in the flat
# layout. Added here so the script runs from a bare `python backend/scripts/...`
# without PYTHONPATH set — a schema that can only be exported from one shell
# configuration is a schema that silently goes stale.
_BACKEND = _REPO_ROOT / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from lumasense_api.main import create_app
from lumasense_api.settings import Settings

DESTINATION = _REPO_ROOT / "shared" / "openapi" / "lumasense-api.json"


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
    # newline="" so Python does not translate "\n" to "\r\n" on Windows. The
    # file is committed and .gitattributes stores it as LF, so a CRLF copy is
    # dirty in the working tree from the moment it is written - and an export
    # that always reports drift is an export nobody reads.
    with DESTINATION.open("w", encoding="utf-8", newline="") as handle:
        handle.write(json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return DESTINATION


if __name__ == "__main__":
    path = export()
    print(f"wrote {path.relative_to(_REPO_ROOT)}")

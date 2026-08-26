"""Reading the generated clinical string catalogues.

The catalogues are produced by the codegen from ``packages/shared/spec`` and
bundled into this package, so anything that installs ``lumasense_shared`` can
read the reviewed wording without knowing where the repository is.

**Nothing here invents text.** A key that is missing raises rather than falling
back to something readable. Clinical wording on a report a family keeps is
reviewed, translated and signed off; a plausible substitute generated at render
time would be none of those things, and would be indistinguishable on the page
from wording that was.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType

from lumasense_shared.generated.constants import DEFAULT_LOCALE

#: Where the bundled catalogues live inside this package.
CATALOGUE_DIR = Path(__file__).resolve().parent / "generated" / "i18n"


class CatalogueError(KeyError):
    """A requested catalogue or key does not exist."""


@lru_cache(maxsize=8)
def catalogue(locale: str) -> Mapping[str, str]:
    """Load one locale's clinical string catalogue.

    Args:
        locale: the locale code, for example ``en`` or ``ta``.

    Returns:
        A read-only mapping of key to reviewed string.

    Raises:
        CatalogueError: if no catalogue exists for the locale. Not silently
            substituted with English: a Tamil report that rendered half in
            English would look finished.
    """
    path = CATALOGUE_DIR / f"{locale}.json"
    if not path.is_file():
        message = f"no clinical string catalogue for locale {locale!r}"
        raise CatalogueError(message)
    loaded: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))
    return MappingProxyType(loaded)


def clinical_text(key: str, locale: str = DEFAULT_LOCALE) -> str:
    """Look up one reviewed clinical string.

    Args:
        key: the catalogue key, for example ``domain.rja.report_label``.
        locale: which locale.

    Returns:
        The reviewed string.

    Raises:
        CatalogueError: if the key is absent.
    """
    try:
        return catalogue(locale)[key]
    except KeyError as error:
        message = f"{key!r} is not in the {locale!r} clinical string catalogue"
        raise CatalogueError(message) from error


def available_locales() -> tuple[str, ...]:
    """Which catalogues are bundled.

    Returns:
        The locale codes, sorted.
    """
    return tuple(sorted(path.stem for path in CATALOGUE_DIR.glob("*.json")))

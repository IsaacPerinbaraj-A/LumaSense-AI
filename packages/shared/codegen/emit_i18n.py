"""Emit flat message catalogues, one per locale.

Output: ``packages/shared/generated/i18n/<locale>.json``.

English is derived from the spec documents themselves - it is the clinical source
of truth, so it is never restated in a translation file. Every other locale comes
from ``spec/i18n/<locale>.json``, which the loader has already checked covers the
translatable inventory exactly.

These catalogues are consumed directly by ``next-intl`` in ``apps/web`` (P8) and
converted to ARB for ``apps/mobile`` (P11).
"""

from __future__ import annotations

import json

from .loader import Spec, translatable_keys


def emit_catalogues(spec: Spec) -> dict[str, str]:
    """Return ``{locale: json_text}`` for every supported locale.

    Keys are sorted so the output is byte-stable across machines and runs.
    """
    english = translatable_keys(spec)
    catalogues: dict[str, str] = {"en": _dump(english)}
    for locale in spec.meta["locales"]:
        if locale == "en":
            continue
        messages = spec.translations.get(locale)
        if messages is None:  # pragma: no cover - the loader rejects this first
            raise KeyError(f"locale {locale!r} is declared in meta.json but has no catalogue")
        catalogues[locale] = _dump(messages)
    return catalogues


def _dump(messages: dict[str, str]) -> str:
    """Serialise a catalogue: sorted keys, real UTF-8, trailing newline."""
    return json.dumps(dict(sorted(messages.items())), ensure_ascii=False, indent=2) + "\n"

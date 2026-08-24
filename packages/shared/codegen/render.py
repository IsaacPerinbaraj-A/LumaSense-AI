"""Small deterministic literal renderers shared by the three code emitters.

Everything here is intentionally boring: given the same specification, the
emitters must produce byte-identical output on every machine, so that CI can
detect a stale generated file simply by regenerating and diffing.
"""

from __future__ import annotations

import re
from typing import Any

_NON_WORD = re.compile(r"[^0-9a-zA-Z]+")
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def pascal(key: str) -> str:
    """Convert a snake_case spec key to PascalCase.

    >>> pascal("upper_limb_functional_status")
    'UpperLimbFunctionalStatus'
    """
    return "".join(part[:1].upper() + part[1:] for part in _NON_WORD.split(key) if part)


def camel(key: str) -> str:
    """Convert a snake_case spec key to camelCase.

    >>> camel("report_label")
    'reportLabel'
    """
    text = pascal(key)
    return text[:1].lower() + text[1:]


def screaming(key: str) -> str:
    """Convert a spec key or a PascalCase type name to SCREAMING_SNAKE_CASE.

    >>> screaming("qc_pending")
    'QC_PENDING'
    >>> screaming("DomainKey")
    'DOMAIN_KEY'
    """
    words: list[str] = []
    for part in _NON_WORD.split(key):
        if part:
            words.extend(word for word in _CAMEL_BOUNDARY.split(part) if word)
    return "_".join(word.upper() for word in words)


def dart_enum_member(key: str) -> str:
    """Convert a spec key to a lowerCamelCase Dart enum member name.

    Dart members may not start with a digit, so a numeric leading character is
    prefixed. No current spec key needs that, but the guard keeps the emitter
    correct if one is added.

    >>> dart_enum_member("qc_failed")
    'qcFailed'
    """
    name = camel(key)
    return f"v{name}" if name[:1].isdigit() else name


def py_str(value: str) -> str:
    """Render a Python string literal with stable escaping."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def ts_str(value: str) -> str:
    """Render a TypeScript single-quoted string literal (Prettier's preference)."""
    escaped = value.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def dart_str(value: str) -> str:
    """Render a Dart single-quoted string literal.

    ``$`` must be escaped because Dart interpolates it inside string literals.
    """
    escaped = value.replace("\\", "\\\\").replace("'", "\\'").replace("$", "\\$")
    return f"'{escaped}'"


def py_value(value: Any) -> str:
    """Render an arbitrary JSON-derived value as a Python literal."""
    if value is None:
        return "None"
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, str):
        return py_str(value)
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, list | tuple):
        if not value:
            return "()"
        return "(" + ", ".join(py_value(item) for item in value) + ",)"
    raise TypeError(f"cannot render {type(value).__name__} as a Python literal")


def ts_value(value: Any) -> str:
    """Render an arbitrary JSON-derived value as a TypeScript literal."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return ts_str(value)
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, list | tuple):
        return "[" + ", ".join(ts_value(item) for item in value) + "]"
    raise TypeError(f"cannot render {type(value).__name__} as a TypeScript literal")


def dart_value(value: Any) -> str:
    """Render an arbitrary JSON-derived value as a Dart literal."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return dart_str(value)
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, list | tuple):
        return "[" + ", ".join(dart_value(item) for item in value) + "]"
    raise TypeError(f"cannot render {type(value).__name__} as a Dart literal")


def banner(comment: str, spec_digest: str, generator: str) -> list[str]:
    """Return the do-not-edit header every generated file carries."""
    return [
        f"{comment} ---------------------------------------------------------------------------",
        f"{comment} GENERATED FILE - DO NOT EDIT.",
        f"{comment}",
        f"{comment} Source of truth : packages/shared/spec/*.json",
        f"{comment} Generator       : {generator}",
        f"{comment} Spec digest     : {spec_digest}",
        f"{comment}",
        f"{comment} Regenerate with : python packages/shared/codegen/generate.py",
        f"{comment} Verify in CI    : python packages/shared/codegen/generate.py --check",
        f"{comment} ---------------------------------------------------------------------------",
    ]

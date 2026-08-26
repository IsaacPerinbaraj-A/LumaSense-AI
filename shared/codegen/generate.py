"""Generate the Python, TypeScript, Dart and i18n mirrors of the clinical spec.

The clinical model of build spec Section 2 is defined exactly once, in
``shared/spec/*.json``. This script projects it into every language the
system is written in, so no constant, label, scale or enum is ever hand-copied.

Usage::

    python shared/codegen/generate.py            # write the generated files
    python shared/codegen/generate.py --check    # fail if any is stale

``--check`` is what CI runs: it regenerates in memory and compares, so a spec edit
that was not followed by a regeneration cannot reach main.

Standard library only, so it runs on the dev laptop, in CI and in any container.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):  # pragma: no cover - direct-script invocation
    # codegen -> shared -> repository root. One level shallower than before
    # the flat layout, when this lived under packages/shared/.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
    from shared.codegen import emit_dart, emit_i18n, emit_python, emit_typescript
    from shared.codegen.loader import SPEC_DIR, SpecError, load_spec
else:  # pragma: no cover - imported as a package
    from . import emit_dart, emit_i18n, emit_python, emit_typescript
    from .loader import SPEC_DIR, SpecError, load_spec

SHARED_ROOT = Path(__file__).resolve().parent.parent

#: Where the Python package lives. It sits under `backend/` with the other
#: first-party packages rather than beside the spec, so the generated mirror is
#: written across rather than down.
REPO_ROOT = SHARED_ROOT.parent
PYTHON_PACKAGE = REPO_ROOT / "backend" / "lumasense_shared"

PYTHON_TARGET = PYTHON_PACKAGE / "generated" / "constants.py"
TYPESCRIPT_TARGET = SHARED_ROOT / "typescript" / "src" / "generated" / "constants.ts"
DART_TARGET = SHARED_ROOT / "dart" / "lib" / "src" / "generated" / "constants.dart"
I18N_DIR = SHARED_ROOT / "generated" / "i18n"

#: The same catalogues, bundled into the Dart package as Flutter assets.
#:
#: Flutter cannot read files outside a package root, so the parent app loads
#: them through `packages/lumasense_shared/assets/i18n/<locale>.json`. Without
#: this the app would have the clinical constants but none of the reviewed
#: wording, and would end up restating activity instructions in app code.
DART_I18N_DIR = SHARED_ROOT / "dart" / "assets" / "i18n"

#: The same catalogues again, inside the Python package.
#:
#: The worker renders the PDF report server-side and needs the reviewed clinical
#: wording to do it. A container ships an installed package, not the repository,
#: so a path pointing at `shared/generated/` resolves to nothing there.
#: Bundling the catalogues into the package is what makes the report readable
#: from wherever the worker happens to be running.
PYTHON_I18N_DIR = PYTHON_PACKAGE / "generated" / "i18n"


def build_outputs() -> dict[Path, str]:
    """Render every generated artefact in memory.

    Returns:
        A mapping of output path to the exact text it should contain.

    Raises:
        SpecError: if the specification does not validate.
    """
    spec = load_spec(SPEC_DIR)
    outputs: dict[Path, str] = {
        PYTHON_TARGET: emit_python.emit(spec),
        TYPESCRIPT_TARGET: emit_typescript.emit(spec),
        DART_TARGET: emit_dart.emit(spec),
    }
    for locale, text in emit_i18n.emit_catalogues(spec).items():
        outputs[I18N_DIR / f"{locale}.json"] = text
        outputs[DART_I18N_DIR / f"{locale}.json"] = text
        outputs[PYTHON_I18N_DIR / f"{locale}.json"] = text
    return outputs


def main(argv: list[str] | None = None) -> int:
    """Run the generator.

    Returns:
        0 on success; 1 if a generated file is stale under ``--check``; 2 if the
        specification itself is invalid.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="do not write; exit non-zero if any generated file differs from the spec",
    )
    args = parser.parse_args(argv)

    try:
        outputs = build_outputs()
    except SpecError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.check:
        stale = [
            path
            for path, text in outputs.items()
            if not path.is_file() or path.read_text(encoding="utf-8") != text
        ]
        if stale:
            print("error: generated files are stale:", file=sys.stderr)
            for path in stale:
                print(f"  - {path.relative_to(SHARED_ROOT.parent.parent)}", file=sys.stderr)
            print(
                "\nrun: python shared/codegen/generate.py",
                file=sys.stderr,
            )
            return 1
        print(f"generated files are up to date ({len(outputs)} artefacts)")
        return 0

    written = 0
    for path, text in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            continue
        path.write_text(text, encoding="utf-8", newline="\n")
        written += 1
    print(f"generated {len(outputs)} artefacts ({written} changed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Code generation for the LumaSense AI clinical specification.

``packages/shared/spec/*.json`` is the single source of truth for build spec
Section 2. This package projects it into Python, TypeScript, Dart and message
catalogues so that no clinical constant is ever hand-duplicated.

Standard library only: it must run on the dev laptop, in CI and in any container
without installing anything.
"""

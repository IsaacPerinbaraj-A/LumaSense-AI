"""Worker tests.

A package rather than a loose directory so that sibling imports resolve to
one module name for both pytest and mypy. Without it, ``factories`` is a
top-level module at runtime and ``tests.factories`` to the type checker, and
only one of the two can be right.
"""

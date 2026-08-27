"""Parity tests for the two hand-written copies of the pre-upload recording rules.

Laptop-safe: pure text parsing, no database, no GPU, no network, no toolchain.

``shared/dart/lib/src/recording_rules.dart`` and
``shared/typescript/src/recording-rules.ts`` are not generated. They hold the same
clinical thresholds written twice, once for the parent app and once for the
browser recorder, and two copies drift. When they drift, a parent recording on a
phone and a parent recording on a laptop are told different things about the same
footage - one is sent away to record again, the other is not - and nothing else
in the build would notice, because neither file has a compiler in common with the
other.

These tests read both files as text, because pytest cannot run Dart, and assert
that the thresholds, the issue vocabulary and the order of the checks still
agree. The single intended difference - the browser cannot measure the face
ratio, so it skips that rule rather than passing it - is asserted explicitly, so
it stays a deliberate degradation rather than becoming an excuse for the next
one.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from shared.codegen.render import screaming

from lumasense_shared import QcDimension

REPO_ROOT = Path(__file__).resolve().parents[3]
DART_PATH = REPO_ROOT / "shared" / "dart" / "lib" / "src" / "recording_rules.dart"
TS_PATH = REPO_ROOT / "shared" / "typescript" / "src" / "recording-rules.ts"

DART_SOURCE = DART_PATH.read_text(encoding="utf-8")
TS_SOURCE = TS_PATH.read_text(encoding="utf-8")

#: ``  tooShort('duration'),`` - one Dart enum member and the QC dimension it maps to.
_DART_ISSUE = re.compile(r"^  (\w+)\('([a-z_]+)'\),$", re.MULTILINE)
#: ``  tooShort: 'duration',`` - the same pair in the TypeScript lookup.
_TS_ISSUE = re.compile(r"^  (\w+): '([a-z_]+)',$", re.MULTILINE)

_DART_THRESHOLD = re.compile(r"^const double (\w+) = ([0-9.]+);$", re.MULTILINE)
_TS_THRESHOLD = re.compile(r"^export const ([A-Z_]+) = ([0-9.]+);$", re.MULTILINE)

_DART_RAISED = re.compile(r"issues\.add\(PreUploadIssue\.(\w+)\)")
_TS_RAISED = re.compile(r"issues\.push\('(\w+)'\)")

_TS_UNMEASURED = re.compile(r"export const WEB_UNMEASURED_QC_DIMENSIONS = \[([^\]]*)\]")

_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_LINE_COMMENT = re.compile(r"^[ \t]*//.*$", re.MULTILINE)


def _code_only(source: str) -> str:
    """Return ``source`` with its comments removed.

    Args:
        source: Dart or TypeScript source text.

    Returns:
        The same text without block or line comments, so a number quoted in prose
        - "below the 1080p minimum" - is not mistaken for a hardcoded literal.
    """
    return _LINE_COMMENT.sub("", _BLOCK_COMMENT.sub("", source))


def _between(text: str, start: str, end: str) -> str:
    """Return the slice of ``text`` between two anchors.

    Args:
        text: The source file.
        start: Literal opening anchor; the slice begins after it.
        end: Literal closing anchor, searched for after ``start``.

    Returns:
        The text between the two anchors.

    Raises:
        ValueError: if either anchor is absent. A renamed block is itself a
            parity failure, so this is reported rather than skipped.
    """
    head = text.index(start) + len(start)
    return text[head : text.index(end, head)]


def _dart_issues() -> list[tuple[str, str]]:
    """Return the Dart ``PreUploadIssue`` members and their QC dimensions, in order."""
    body = _between(DART_SOURCE, "enum PreUploadIssue {", "\n  ;")
    return [(match[1], match[2]) for match in _DART_ISSUE.finditer(body)]


def _ts_issues() -> list[tuple[str, str]]:
    """Return the TypeScript ``PRE_UPLOAD_ISSUES`` entries and their QC dimensions, in order."""
    body = _between(TS_SOURCE, "export const PRE_UPLOAD_ISSUES = {", "\n}")
    return [(match[1], match[2]) for match in _TS_ISSUE.finditer(body)]


def _dart_thresholds() -> dict[str, float]:
    """Return the Dart numeric thresholds, keyed by SCREAMING_SNAKE_CASE name."""
    return {screaming(name): float(value) for name, value in _DART_THRESHOLD.findall(DART_SOURCE)}


def _ts_thresholds() -> dict[str, float]:
    """Return the TypeScript numeric thresholds, keyed by their exported name."""
    return {name: float(value) for name, value in _TS_THRESHOLD.findall(TS_SOURCE)}


def _dart_check_body() -> str:
    """Return the body of the Dart ``checkRecording`` function."""
    return _between(DART_SOURCE, "List<PreUploadIssue> checkRecording(", "\nbool canUpload")


def _ts_check_body() -> str:
    """Return the body of the TypeScript ``checkRecording`` function."""
    return _between(TS_SOURCE, "export function checkRecording(", "export function canUpload")


# --- the vocabulary ----------------------------------------------------------


@pytest.mark.laptop_safe
def test_issue_vocabulary_and_qc_mapping_agree() -> None:
    """Both copies declare the same issues, in the same order, on the same dimensions."""
    dart = _dart_issues()
    assert dart, "no PreUploadIssue members parsed from the Dart source"
    assert _ts_issues() == dart


@pytest.mark.laptop_safe
def test_every_issue_maps_to_a_real_qc_dimension() -> None:
    """A pre-upload issue explains itself with a server-side QC dimension or not at all.

    An issue pointing at a dimension the spec does not declare would render with
    no parent hint, leaving a parent told to fix something with no explanation.
    """
    declared = {dimension.value for dimension in QcDimension}
    for name, dimension in _dart_issues() + _ts_issues():
        assert dimension in declared, f"{name} maps to unknown QC dimension {dimension!r}"


@pytest.mark.laptop_safe
def test_every_declared_issue_is_reachable() -> None:
    """No copy carries an issue its checks can never raise."""
    declared = {name for name, _ in _dart_issues()}
    assert set(_DART_RAISED.findall(_dart_check_body())) == declared
    assert set(_TS_RAISED.findall(_ts_check_body())) == declared


# --- the numbers -------------------------------------------------------------


@pytest.mark.laptop_safe
def test_thresholds_agree() -> None:
    """Both copies use the same numeric thresholds, and neither has one the other lacks."""
    dart = _dart_thresholds()
    assert dart, "no thresholds parsed from the Dart source"
    assert _ts_thresholds() == dart


@pytest.mark.laptop_safe
def test_thresholds_are_the_documented_values() -> None:
    """The thresholds are the reviewed ones (build spec 2.9).

    Deliberately blunt. These decide whether a family is asked to record a child
    again, so a change to either number is a clinical decision and must be made
    knowingly, not carried in as a side effect of tuning something else.
    """
    assert _dart_thresholds() == {"MIN_FACE_VISIBLE_RATIO": 0.35, "MIN_LIGHTING_SCORE": 0.25}


@pytest.mark.laptop_safe
def test_neither_copy_hardcodes_a_generated_constant() -> None:
    """Resolution and duration limits come from the spec, not from a retyped literal.

    ``1080`` and the per-activity duration window live in ``shared/spec``; a copy
    that inlines them would keep passing this file's parity tests while silently
    disagreeing with the pipeline that actually fails the video.
    """
    for path, source, constant in (
        (DART_PATH, _code_only(DART_SOURCE), "recordingMinHeightPx"),
        (TS_PATH, _code_only(TS_SOURCE), "RECORDING_MIN_HEIGHT_PX"),
    ):
        assert constant in source, f"{path.name} does not use the generated {constant}"
        assert "1080" not in source, f"{path.name} hardcodes the minimum frame height"
        assert (
            "minDurationS" in source and "maxDurationS" in source
        ), f"{path.name} does not read the duration window from the activity"


# --- the order and the verdict ----------------------------------------------


@pytest.mark.laptop_safe
def test_checks_run_in_the_same_order() -> None:
    """The review screen presents the same issues in the same order on both clients."""
    assert _TS_RAISED.findall(_ts_check_body()) == _DART_RAISED.findall(_dart_check_body())


@pytest.mark.laptop_safe
def test_only_blocking_issues_prevent_upload() -> None:
    """``canUpload`` is a negated any-blocking test in both copies.

    An advisory issue that blocked upload would strand a family with footage they
    cannot send; a blocking issue that did not would send the pipeline a
    recording it is going to reject anyway.
    """
    dart = _between(DART_SOURCE, "bool canUpload(", ";")
    assert "isBlocking" in dart and "!issues.any" in dart

    ts = _between(TS_SOURCE, "export function canUpload(", "\n}")
    assert "return !issues.some(isBlockingIssue);" in ts


# --- the one intended difference ---------------------------------------------


@pytest.mark.laptop_safe
def test_the_browser_declares_the_checks_it_cannot_run() -> None:
    """Every dimension the browser skips is named, and is a real QC dimension.

    Skipping is not passing. The web review screen has to be able to tell the
    parent which checks only happen after upload, or it reports a measurement
    that was never taken as one that passed.
    """
    match = _TS_UNMEASURED.search(TS_SOURCE)
    assert match is not None, "recording-rules.ts must export WEB_UNMEASURED_QC_DIMENSIONS"
    unmeasured = set(re.findall(r"'([a-z_]+)'", match[1]))

    assert unmeasured == {"face_visible"}
    assert unmeasured <= {dimension.value for dimension in QcDimension}
    assert unmeasured <= {dimension for _, dimension in _ts_issues()}


@pytest.mark.laptop_safe
def test_the_browser_skips_the_face_check_rather_than_passing_it() -> None:
    """The web face ratio is nullable and null-guarded; the mobile one is not nullable.

    This is the only permitted divergence between the two copies, and it is a
    degradation: the phone measures the face ratio, the browser cannot without
    shipping a detection model. If the null guard disappears, the browser starts
    comparing ``null`` against a threshold; if the Dart field becomes nullable,
    the parent app has quietly lost a check it can actually run.
    """
    assert "readonly faceVisibleRatio: number | null;" in TS_SOURCE
    assert "faceRatio !== null && faceRatio < MIN_FACE_VISIBLE_RATIO" in _ts_check_body()

    assert "final double faceVisibleRatio;" in DART_SOURCE
    assert "double? faceVisibleRatio" not in DART_SOURCE

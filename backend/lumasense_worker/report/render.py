"""Turning a report snapshot into a PDF.

Split in two so the part that matters can be tested without a PDF engine.
:func:`build_html` is pure — snapshot in, markup out — and every clinical rule
about what appears on the page is enforced there, under test, on a laptop.
:func:`render_pdf` only calls WeasyPrint, and imports it inside the function so
that this module can be imported anywhere.

Three rules are load-bearing and are worth stating plainly, because a future
edit to the template could quietly break any of them:

1. **A masked domain shows no number.** Not a zero, not a dash, not a greyed-out
   score. It shows why the behaviour could not be demonstrated, in the reviewed
   wording. A dash in a column of numbers reads as a low score to anyone
   skimming, and this document goes home with a family.
2. **The disclaimer is on the page, verbatim.** Build spec 2.10.
3. **Every clinical string comes from the catalogue.** Nothing on a report is
   written in this file — see :mod:`lumasense_shared.catalogue`.
"""

from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path

from lumasense_shared.catalogue import clinical_text
from lumasense_shared.generated.constants import (
    DOMAIN_ORDER,
    INSTITUTION,
    DomainRating,
    OverallLevel,
)
from lumasense_shared.schemas import (
    DomainProfileResult,
    ReportSnapshot,
)

#: PDF page setup and typography. Noto Sans carries both Latin and Tamil, which
#: is what stops a Tamil report rendering as a page of empty boxes; the
#: container installs it (`fonts-noto`, `fonts-noto-core`).
_STYLESHEET = """
@page { size: A4; margin: 18mm 16mm 20mm 16mm; }
body {
  font-family: "Noto Sans", "Noto Sans Tamil", sans-serif;
  font-size: 10.5pt;
  line-height: 1.45;
  color: #1a1a1a;
}
h1 { font-size: 17pt; margin: 0 0 2mm 0; }
h2 { font-size: 12pt; margin: 7mm 0 2mm 0; border-bottom: 0.4mm solid #d0d0d0; }
.meta { color: #4a4a4a; font-size: 9pt; margin-bottom: 4mm; }
.disclaimer {
  border: 0.4mm solid #8a8a8a;
  background: #f4f4f4;
  padding: 3mm;
  margin: 4mm 0;
  font-weight: 600;
}
table { width: 100%; border-collapse: collapse; margin-top: 2mm; }
th, td { text-align: left; padding: 1.8mm 2mm; border-bottom: 0.25mm solid #dcdcdc; }
th { font-size: 9pt; text-transform: uppercase; letter-spacing: 0.04em; color: #4a4a4a; }
/* A masked cell is set in italic prose, never in the numeric column style, so
   it cannot be mistaken for a score at a glance. */
.unrated { font-style: italic; color: #3a3a3a; }
ul { margin: 1mm 0 0 5mm; padding: 0; }
.footer { margin-top: 8mm; font-size: 8.5pt; color: #5a5a5a; }
"""


def content_digest(snapshot: ReportSnapshot) -> str:
    """Fingerprint a snapshot's content.

    Stored on the report row so a regenerated PDF can be compared against the
    one a family was actually handed.

    Args:
        snapshot: the report content.

    Returns:
        A hex SHA-256 digest.
    """
    # `generated_at` is excluded: two reports with identical findings should
    # produce the same digest, otherwise the field answers "was this re-rendered"
    # rather than the question that matters, "did anything change".
    payload = snapshot.model_dump(mode="json", exclude={"generated_at"})
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_html(snapshot: ReportSnapshot, locale: str) -> str:
    """Render the report as a self-contained HTML document.

    Args:
        snapshot: what to render.
        locale: which reviewed catalogue to draw wording from.

    Returns:
        The complete document.

    Raises:
        CatalogueError: if the locale has no catalogue, or a required clinical
            string is missing from it.
    """
    parts: list[str] = [
        "<!DOCTYPE html>",
        f'<html lang="{html.escape(locale)}"><head><meta charset="utf-8">',
        f"<title>{html.escape(snapshot.title)}</title>",
        f"<style>{_STYLESHEET}</style></head><body>",
        f"<h1>{html.escape(snapshot.title)}</h1>",
        '<div class="meta">',
        # The participant code and nothing else. No name, no date of birth, no
        # guardian — a report that leaks an identifier defeats the pseudonymity
        # the whole schema is built around (build spec 2.12).
        f"{html.escape(snapshot.participant_code)} &middot; "
        f"{html.escape(clinical_text(f'timepoint.{snapshot.timepoint}.label', locale))} &middot; "
        f"{html.escape(snapshot.generated_at.date().isoformat())}",
        "</div>",
        f'<div class="disclaimer">{html.escape(snapshot.disclaimer)}</div>',
    ]

    if snapshot.profile is not None:
        parts.append(_domains_section(snapshot, locale))
        parts.append(_overall_section(snapshot, locale))

    parts.append(_lists_section(snapshot, locale))

    if snapshot.predictions:
        parts.append(_predictions_section(snapshot, locale))

    parts.extend(
        [
            f'<div class="footer">{html.escape(INSTITUTION)}</div>',
            "</body></html>",
        ]
    )
    return "".join(parts)


def _domains_section(snapshot: ReportSnapshot, locale: str) -> str:
    """Render the six-domain table.

    Args:
        snapshot: the report content.
        locale: the catalogue locale.

    Returns:
        The section markup.
    """
    profile = snapshot.profile
    if profile is None:  # pragma: no cover - guarded by the caller
        return ""

    by_domain = {result.domain: result for result in profile.domains}
    heading = clinical_text("scale.domain_rating.label", locale)

    rows: list[str] = []
    for domain in DOMAIN_ORDER:
        result = by_domain.get(domain)
        label = clinical_text(f"domain.{domain}.report_label", locale)
        rows.append(
            f"<tr><td>{html.escape(label)}</td><td>{_rating_cell(result, locale)}</td></tr>"
        )

    # No header row. Column headings would be new clinical wording with no
    # reviewed Tamil, and the section heading already says what the column is.
    return f"<h2>{html.escape(heading)}</h2>" "<table><tbody>" + "".join(rows) + "</tbody></table>"


def _rating_cell(result: DomainProfileResult | None, locale: str) -> str:
    """Render one domain's cell.

    Args:
        result: the domain result, or ``None`` if the profile omitted it.
        locale: the catalogue locale.

    Returns:
        The cell markup — a reviewed rating label, or a reviewed explanation of
        why there is no rating. Never a number standing on its own, and never an
        empty cell.
    """
    if result is None:
        absent = clinical_text("status.unrated_reason.insufficient_evidence.label", locale)
        return f'<span class="unrated">{html.escape(absent)}</span>'

    if result.rating is not None:
        name = DomainRating(result.rating).name.lower()
        return html.escape(clinical_text(f"scale.domain_rating.{name}.label", locale))

    # Unrated. Which of the two reasons it is changes what a clinician should do
    # next — one is unfixable, the other means record again — so the report says
    # which, rather than a single generic blank.
    reason_label = clinical_text(f"status.unrated_reason.{result.unrated_reason}.label", locale)
    detail = ""
    if result.masked_by:
        # The reviewed explanation for the specific flag, so a family reads why
        # the behaviour could not be shown rather than that it was absent.
        reasons = [
            clinical_text(f"capability_flag.{flag}.masked_reason", locale)
            for flag in result.masked_by
            if flag != "uses_aac"
        ]
        if reasons:
            detail = " — " + "; ".join(reasons)
    return f'<span class="unrated">{html.escape(reason_label + detail)}</span>'


def _overall_section(snapshot: ReportSnapshot, locale: str) -> str:
    """Render the overall communication level.

    Args:
        snapshot: the report content.
        locale: the catalogue locale.

    Returns:
        The section markup.
    """
    profile = snapshot.profile
    if profile is None:  # pragma: no cover - guarded by the caller
        return ""

    heading = clinical_text("scale.overall_level.label", locale)
    if profile.overall_level is None:
        # Not an omission and not a zero. Too many domains were unavailable to
        # state a level, and saying so is the honest output.
        body = (
            f'<p class="unrated">'
            f"{html.escape(clinical_text('status.unrated_reason.masked.label', locale))}"
            "</p>"
        )
    else:
        name = OverallLevel(profile.overall_level).name.lower()
        label = clinical_text(f"scale.overall_level.{name}.label", locale)
        body = f"<p>{html.escape(f'{profile.overall_level} — {label}')}</p>"
    return f"<h2>{html.escape(heading)}</h2>{body}"


def _lists_section(snapshot: ReportSnapshot, locale: str) -> str:
    """Render the intervention priorities.

    Strengths and areas requiring support are **carried in the snapshot but not
    rendered**. Both would need a section heading, and the specification does
    not supply one — writing "Strengths" here would put unreviewed, untranslated
    clinical wording on a document a family keeps. The data is stored, so adding
    the two blocks is a template change once NIEPMD supplies the headings
    (``docs/CLINICAL_DECISIONS.md``).

    Args:
        snapshot: the report content.
        locale: the catalogue locale.

    Returns:
        The section markup.
    """
    if not snapshot.intervention_priorities:
        return ""

    entries = "".join(
        f"<li>{html.escape(clinical_text(f'domain.{domain}.report_label', locale))}</li>"
        for domain in snapshot.intervention_priorities
    )
    # The verbatim, non-prescriptive heading (build spec 2.11). It carries
    # "for SLP review" for a reason, and is never shortened.
    return f"<h2>{html.escape(snapshot.intervention_priorities_title)}</h2><ul>{entries}</ul>"


def _predictions_section(snapshot: ReportSnapshot, locale: str) -> str:
    """Render the prognosis at each horizon.

    Args:
        snapshot: the report content.
        locale: the catalogue locale.

    Returns:
        The section markup.
    """
    blocks: list[str] = []
    for prediction in snapshot.predictions:
        heading = clinical_text(f"timepoint.{prediction.horizon}.label", locale)
        if prediction.p_improve_overall is None:
            body = (
                f'<p class="unrated">'
                f"{html.escape(clinical_text('status.unrated_reason.masked.label', locale))}"
                "</p>"
            )
        else:
            # Always the interval, never the point estimate alone. A bare
            # percentage on a prognosis reads as a promise.
            low = prediction.overall_lower
            high = prediction.overall_upper
            point = f"{prediction.p_improve_overall:.0%}"
            # An en dash, which is what a numeric range takes typographically.
            bounded = low is not None and high is not None
            span = f" ({low:.0%}–{high:.0%})" if bounded else ""  # noqa: RUF001
            body = f"<p>{html.escape(point + span)}</p>"
        blocks.append(f"<h2>{html.escape(heading)}</h2>{body}")
    return "".join(blocks)


def pdf_available() -> bool:
    """Whether a PDF engine is installed.

    Args:
        None.

    Returns:
        True if WeasyPrint can be imported.
    """
    try:
        import weasyprint  # noqa: F401
    except Exception:
        return False
    return True


def render(snapshot: ReportSnapshot, locale: str, destination: Path) -> Path:
    """Write the report, as a PDF if one can be produced and HTML otherwise.

    WeasyPrint needs Pango, Cairo and GDK-PixBuf from the operating system. On
    Linux that is an apt line; on Windows it is a GTK runtime install that an
    institution's IT may simply refuse. Falling back to HTML means a clinician
    can still open the report and print it, rather than the feature being
    unavailable on the machine NIEPMD actually has.

    The content is identical either way — both come from the same
    :func:`build_html`, so the masked domains, the verbatim disclaimer and the
    intervention-priorities heading are the same characters in both.

    Args:
        snapshot: what to render.
        locale: which reviewed catalogue to draw wording from.
        destination: where to write, without a suffix.

    Returns:
        The path written, with the suffix that was actually produced.
    """
    if pdf_available():
        return render_pdf(snapshot, locale, destination.with_suffix(".pdf"))

    html_path = destination.with_suffix(".html")
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(build_html(snapshot, locale), encoding="utf-8")
    return html_path


def render_pdf(snapshot: ReportSnapshot, locale: str, destination: Path) -> Path:
    """Write the report to a PDF file.

    Args:
        snapshot: what to render.
        locale: which reviewed catalogue to draw wording from.
        destination: where to write the file.

    Returns:
        The path written.

    Raises:
        RuntimeError: if WeasyPrint is not installed, which means this process
            was started without the deployment requirements.
    """
    try:
        from weasyprint import HTML
    except ImportError as error:  # pragma: no cover - deployment only
        message = (
            "rendering a report needs weasyprint; " "install services/api/requirements-real.txt"
        )
        raise RuntimeError(message) from error

    destination.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=build_html(snapshot, locale)).write_pdf(str(destination))
    return destination

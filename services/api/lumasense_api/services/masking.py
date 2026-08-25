"""Per-domain evidence, derived from a participant's capability flags.

The rule itself lives in ``lumasense_shared.masking`` and is not reimplemented
here. This module answers the question the *API* has to answer, which the shared
module deliberately does not: **how much evidence is left for each domain once
masking has been applied, and is that enough to rate it?**

Two states, and conflating them is the mistake this whole module exists to
prevent:

``masked``
    Every feature for the domain is unavailable. The behaviour is not physically
    demonstrable, so the domain is not assessable *for this child*. No score, at
    any confidence, from anyone.

``insufficient_evidence``
    Features remain, but too few to support a rating. The behaviour may well be
    there; the recording did not capture enough of it. A re-record can fix this;
    nothing can "fix" masking.

A domain at one surviving feature out of eleven is, in practice, not assessable
by a model — but it is not *masked*, and calling it masked would tell a family
their child cannot do something when the truth is that the camera did not see it.
"""

from __future__ import annotations

from dataclasses import dataclass

from lumasense_shared import CapabilityProfile, UnratedReason, summarise_masking
from lumasense_shared.generated.constants import DOMAIN_ORDER, FEATURES, Domain

#: Fraction of a domain's features that must survive masking before an
#: **automatic** rating is offered.
#:
#: PROVISIONAL — needs SLP sign-off (docs/CLINICAL_DECISIONS.md §2.10). Set to a
#: third because a domain reduced below that is dominated by whichever few
#: features happen to remain, and a confidence computed from them would be
#: precise about very little. It binds only the AI path: an SLP's own judgement
#: is never overridden by a threshold.
MIN_EVIDENCE_FRACTION = 1 / 3


@dataclass(frozen=True, slots=True)
class DomainEvidence:
    """What is left of one domain after masking."""

    domain: Domain
    total_features: int
    masked_features: int

    @property
    def available_features(self) -> int:
        """Features still usable.

        Returns:
            The count that survived masking.
        """
        return self.total_features - self.masked_features

    @property
    def coverage(self) -> float:
        """Fraction of the domain's features that survived.

        Returns:
            0.0 to 1.0. A domain with no declared features returns 0.0 rather
            than dividing by zero.
        """
        if self.total_features == 0:
            return 0.0
        return self.available_features / self.total_features

    @property
    def fully_masked(self) -> bool:
        """Whether nothing at all is left.

        Returns:
            True if every feature is masked — the domain is not physically
            demonstrable for this child.
        """
        return self.total_features > 0 and self.available_features == 0

    @property
    def sufficient_for_automatic_rating(self) -> bool:
        """Whether enough evidence survives for the model to offer a rating.

        Returns:
            True if coverage meets :data:`MIN_EVIDENCE_FRACTION`.
        """
        return not self.fully_masked and self.coverage >= MIN_EVIDENCE_FRACTION

    @property
    def unrated_reason(self) -> UnratedReason | None:
        """Why an automatic rating would be declined, if it would be.

        Returns:
            ``masked`` when nothing is demonstrable, ``insufficient_evidence``
            when too little survived, otherwise ``None``.
        """
        if self.fully_masked:
            return UnratedReason.MASKED
        if not self.sufficient_for_automatic_rating:
            return UnratedReason.INSUFFICIENT_EVIDENCE
        return None


#: Feature counts per domain, computed once from the spec.
_DOMAIN_FEATURE_TOTALS: dict[Domain, int] = {
    domain: sum(1 for info in FEATURES.values() if domain in info.domains)
    for domain in DOMAIN_ORDER
}


def evidence_for(profile: CapabilityProfile) -> dict[Domain, DomainEvidence]:
    """Compute per-domain evidence for a participant.

    Args:
        profile: the participant's capability flags.

    Returns:
        One :class:`DomainEvidence` per domain, in the spec's fixed order.
    """
    masked = summarise_masking(profile)
    return {
        domain: DomainEvidence(
            domain=domain,
            total_features=_DOMAIN_FEATURE_TOTALS[domain],
            masked_features=len(masked.get(domain, ())),
        )
        for domain in DOMAIN_ORDER
    }


def profile_from_flags(flags: dict[str, bool] | None) -> CapabilityProfile:
    """Build a capability profile from stored flags.

    Args:
        flags: the six flags, or ``None`` when no baseline exists yet.

    Returns:
        The profile. With no baseline, the permissive profile — nothing is
        masked, because nothing has been assessed. Assuming a limitation that
        has not been established would be its own kind of error.
    """
    if not flags:
        return CapabilityProfile.permissive()
    return CapabilityProfile.from_mapping(flags)

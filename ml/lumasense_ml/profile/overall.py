"""The overall communication level (build spec 2.3, research protocol section 15).

The protocol is explicit that the overall level **must not be the average of the
six domain scores**:

    A child may have strong requesting, weak declarative communication, strong
    social engagement, limited imitation and emerging RJA. An average could
    obscure the clinically meaningful pattern.

and it leaves the mechanism open, offering two options to be decided during
development:

* **Option A** - a validated clinical decision rule;
* **Option B** - an ordinal ML classification model.

Both are implemented here behind one interface, selectable at runtime, so the
choice can be made from validation evidence rather than settled now by whichever
was easier to build. The rule is the default until there is enough real data to
validate the model against it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from lumasense_shared import Domain, DomainRating, OverallLevel

from ..contracts import FeatureVector, OverallPrediction
from ..ordinal import OrdinalModel


class OverallLevelStrategy(Protocol):
    """How the overall communication level is decided."""

    @property
    def name(self) -> str:
        """Identifier recorded on the result, so a stored level is traceable."""
        ...

    def decide(
        self,
        domain_ratings: Mapping[Domain, DomainRating | None],
        vector: FeatureVector,
    ) -> OverallPrediction:
        """Decide the level from the domain profile and the behavioural evidence."""
        ...


@dataclass(frozen=True, slots=True)
class ClinicalDecisionRule:
    """Option A - a transparent clinical decision rule.

    The rule reads the *pattern*, not the mean. Each level is defined by what the
    child must be doing, in the order the framework develops:

    * **1 Pre-intentional** - no domain has reached Emerging. Communication is not
      yet directed at a partner.
    * **2 Intentional pre-symbolic** - intentionality or requesting has emerged.
      The child communicates on purpose, without conventional or symbolic form.
    * **3 Conventional gesture** - requesting is Developing or better *and* a
      partner-directed domain (sharing, RJA or social engagement) has emerged.
      Conventional gesture requires both a message and a partner.
    * **4 Symbolic/AAC** - imitation and symbolic foundations are Developing or
      better, or the child is an active AAC user with established intentionality.
      Symbolic communication rests on symbolic foundations, and AAC use is a
      symbolic route that gesture-based criteria would miss.
    * **5 Emerging spoken** - the level 4 criteria plus established
      intentionality and sharing. Spoken communication emerges from a broad,
      consolidated base, not from vocalization alone.

    Masked domains are skipped, never counted as zero. A child assessed on four
    scoreable domains is levelled on those four.

    Every threshold here is **provisional** and registered in
    docs/CLINICAL_DECISIONS.md for SLP sign-off. This is the part of the system
    most in need of clinical review, because it is the number that goes at the top
    of the report.
    """

    uses_aac: bool = False

    @property
    def name(self) -> str:
        """Identifier recorded on the result."""
        return "clinical_decision_rule_v1"

    def decide(
        self,
        domain_ratings: Mapping[Domain, DomainRating | None],
        vector: FeatureVector,
    ) -> OverallPrediction:
        """Apply the rule.

        Args:
            domain_ratings: the six domain ratings; ``None`` means masked.
            vector: the behavioural evidence, used only for the confidence.

        Returns:
            The decided level, with a confidence reflecting how much of the
            profile was scoreable.
        """
        scoreable = {
            domain: rating for domain, rating in domain_ratings.items() if rating is not None
        }
        if not scoreable:
            return OverallPrediction(level=None, decided_by=self.name)

        def at_least(domain: Domain, minimum: DomainRating) -> bool:
            """Whether a scoreable domain reached a rating. Masked domains are skipped."""
            rating = scoreable.get(domain)
            return rating is not None and int(rating) >= int(minimum)

        intentional = at_least(Domain.INTENTIONALITY, DomainRating.EMERGING) or at_least(
            Domain.REQUESTING, DomainRating.EMERGING
        )
        partner_directed = any(
            at_least(domain, DomainRating.EMERGING)
            for domain in (Domain.SHARING, Domain.RJA, Domain.SOCIAL_ENGAGEMENT)
        )
        conventional = at_least(Domain.REQUESTING, DomainRating.DEVELOPING) and partner_directed
        symbolic = at_least(Domain.IMITATION, DomainRating.DEVELOPING) or (
            self.uses_aac and at_least(Domain.INTENTIONALITY, DomainRating.ESTABLISHED)
        )
        consolidated = at_least(Domain.INTENTIONALITY, DomainRating.ESTABLISHED) and at_least(
            Domain.SHARING, DomainRating.ESTABLISHED
        )

        if symbolic and consolidated:
            level = OverallLevel.EMERGING_SPOKEN
        elif symbolic:
            level = OverallLevel.SYMBOLIC_AAC
        elif conventional:
            level = OverallLevel.CONVENTIONAL_GESTURE
        elif intentional:
            level = OverallLevel.INTENTIONAL_PRE_SYMBOLIC
        else:
            level = OverallLevel.PRE_INTENTIONAL

        # Confidence reflects how much of the profile the rule could actually see.
        # A level decided from three of six domains is stated less firmly.
        #
        # The constants are tuned so mean reported confidence tracks the rule's
        # observed accuracy on held-out synthetic data (~73% exact, ~94% within
        # one level). An earlier formula reported 0.87 against the same 73%, which
        # is the kind of quiet overconfidence a clinician has no way to detect.
        completeness = len(scoreable) / len(domain_ratings)
        confidence = round(min(0.90, 0.32 + 0.48 * completeness * max(0.2, vector.coverage)), 3)

        neighbours = _neighbouring_levels(level, len(scoreable), len(domain_ratings))
        return OverallPrediction(
            level=level,
            confidence=confidence,
            lower=neighbours[0],
            upper=neighbours[1],
            decided_by=self.name,
        )


def _neighbouring_levels(
    level: OverallLevel,
    scoreable_domains: int,
    total_domains: int,
) -> tuple[OverallLevel, OverallLevel]:
    """Widen the band by one level when part of the profile was masked.

    A rule applied to an incomplete profile should say so, rather than presenting
    the same certainty as one applied to all six domains.
    """
    values = [int(v) for v in OverallLevel]
    index = values.index(int(level))
    if scoreable_domains == total_domains:
        return level, level
    low = OverallLevel(values[max(0, index - 1)])
    high = OverallLevel(values[min(len(values) - 1, index + 1)])
    return low, high


@dataclass(frozen=True, slots=True)
class OrdinalOverallLevelModel:
    """Option B - a learned ordinal classifier over levels 1 to 5.

    Reads the six domain ratings *and* the behavioural evidence, so it can respond
    to patterns a rule would have to enumerate. Falls back to the decision rule
    when too much of its weight mass was masked, which keeps a child with
    substantial motor or sensory limitations from dropping out of the report.
    """

    model: OrdinalModel
    fallback: ClinicalDecisionRule

    @property
    def name(self) -> str:
        """Identifier recorded on the result."""
        return f"ordinal_overall_{self.model.version}"

    def decide(
        self,
        domain_ratings: Mapping[Domain, DomainRating | None],
        vector: FeatureVector,
    ) -> OverallPrediction:
        """Predict the level, falling back to the rule when evidence is thin."""
        values = dict(vector.values)
        for domain, rating in domain_ratings.items():
            values[f"rating.{domain.value}"] = None if rating is None else float(int(rating))

        predicted, confidence, probabilities = self.model.predict(values)
        if predicted is None:
            return self.fallback.decide(domain_ratings, vector)

        band = self.model.interval(values, coverage=0.8)
        lower = OverallLevel(band[0]) if band else None
        upper = OverallLevel(band[1]) if band else None

        return OverallPrediction(
            level=OverallLevel(predicted),
            confidence=round(confidence, 3),
            class_probabilities=tuple(round(p, 4) for p in probabilities),
            lower=lower,
            upper=upper,
            decided_by=self.name,
        )


def mean_of_domains(domain_ratings: Mapping[Domain, DomainRating | None]) -> float | None:
    """The arithmetic mean of the scoreable domain ratings.

    Provided **only** so tests can assert that neither strategy returns it. Build
    spec 2.3 forbids using an average as the overall level; having the quantity
    named makes that prohibition testable rather than aspirational.
    """
    scoreable = [int(r) for r in domain_ratings.values() if r is not None]
    if not scoreable:
        return None
    return sum(scoreable) / len(scoreable)

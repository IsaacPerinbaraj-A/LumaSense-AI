"""Behavioural feature schemas - the LumaSense Detect output contract.

The pipeline emits one :class:`BehaviouralFeatureSet` per video. The ML layer
consumes it. Both sides validate against feature schema v1, so the pipeline cannot
invent a feature and the ML layer cannot read one that was never declared.

Masked features are ``None``, never ``0`` (build spec 2.6). The set carries the
list of masked keys and the flags responsible, so the UI can render
"Not physically demonstrable" with an explanation instead of a score.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, model_validator

from ..generated.constants import FEATURE_SCHEMA_VERSION, FEATURES, Activity, CapabilityFlag, Domain
from ..masking import CapabilityProfile, FeatureValue, apply_masking
from .base import LumaSenseModel, VersionString


class BehaviouralFeatureSet(LumaSenseModel):
    """Every behavioural feature extracted from one video.

    Attributes:
        activity: which of the five protocol activities this video is.
        schema_version: the feature schema the values conform to.
        values: feature key to value; ``None`` means masked, not zero.
        masked_keys: feature keys excluded by the capability flags.
        masked_reasons: for each masked key, the responsible capability flags.
        extractor_version: the pipeline build that produced the values.
        mode: ``mock`` or ``real`` - recorded so a demo result is never mistaken
            for a real one.
    """

    activity: Activity
    schema_version: VersionString = FEATURE_SCHEMA_VERSION
    values: dict[str, FeatureValue]
    masked_keys: tuple[str, ...] = ()
    masked_reasons: dict[str, tuple[CapabilityFlag, ...]] = Field(default_factory=dict)
    extractor_version: VersionString = "detect-v1"
    mode: str = Field(default="mock", pattern="^(mock|real)$")
    extracted_at: datetime | None = None

    @model_validator(mode="after")
    def _values_are_declared_and_activity_scoped(self) -> BehaviouralFeatureSet:
        """Reject undeclared feature keys and features from another activity."""
        undeclared = sorted(set(self.values) - set(FEATURES))
        if undeclared:
            raise ValueError(
                f"undeclared feature keys for schema {self.schema_version}: {undeclared[:10]}"
            )
        wrong_activity = sorted(
            key for key in self.values if FEATURES[key].activity not in (self.activity.value, "any")
        )
        if wrong_activity:
            raise ValueError(
                f"features do not belong to activity {self.activity.value}: {wrong_activity[:10]}"
            )
        return self

    @model_validator(mode="after")
    def _masked_features_are_null(self) -> BehaviouralFeatureSet:
        """Enforce the core safeguard: a masked feature is null, never a number."""
        offenders = sorted(
            key for key in self.masked_keys if self.values.get(key, None) is not None
        )
        if offenders:
            raise ValueError(
                "masked features must be null, never 0 or any other value "
                f"(build spec 2.6); offending keys: {offenders[:10]}"
            )
        unknown_masked = sorted(set(self.masked_keys) - set(self.values))
        if unknown_masked:
            raise ValueError(f"masked keys are not present in values: {unknown_masked[:10]}")
        return self

    @property
    def scoreable_keys(self) -> tuple[str, ...]:
        """Feature keys that were not masked."""
        masked = set(self.masked_keys)
        return tuple(key for key in self.values if key not in masked)

    def values_for_domain(self, domain: Domain) -> dict[str, FeatureValue]:
        """Return the features contributing to ``domain``, masked entries included as ``None``."""
        return {key: value for key, value in self.values.items() if domain in FEATURES[key].domains}

    @classmethod
    def from_raw(
        cls,
        activity: Activity,
        raw_values: dict[str, FeatureValue],
        profile: CapabilityProfile,
        *,
        extractor_version: str = "detect-v1",
        mode: str = "mock",
        extracted_at: datetime | None = None,
    ) -> BehaviouralFeatureSet:
        """Build a validated feature set by applying capability masking to raw values.

        This is the only supported way to construct a feature set from pipeline
        output: it guarantees the masking rule has been applied rather than
        trusting the caller to have done it.

        Args:
            activity: the activity the video belongs to.
            raw_values: unmasked feature values from the extractor.
            profile: the participant's capability flags.
            extractor_version: pipeline build identifier.
            mode: ``mock`` or ``real``.
            extracted_at: extraction timestamp.

        Returns:
            The masked, validated feature set.
        """
        masked = apply_masking(raw_values, profile)
        return cls(
            activity=activity,
            values=dict(masked.values),
            masked_keys=masked.masked_keys,
            masked_reasons={key: tuple(flags) for key, flags in masked.masked_reasons.items()},
            extractor_version=extractor_version,
            mode=mode,
            extracted_at=extracted_at,
        )

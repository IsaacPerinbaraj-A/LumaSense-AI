"""Model outputs: LumaSense Profile, LumaSense Predict, and generated reports.

Domain results are child rows rather than a JSON blob. Researchers query across
participants by domain, and a blob would make every such question a full scan
and every domain key a spelling risk.

Each result stores the disclaimer text it was shown with. That is deliberate
duplication: the record of what a clinician actually saw must not change when
the wording is revised.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lumasense_api.db.base import Base, JsonB, TimestampMixin, enum_column, fk, uuid_pk
from lumasense_shared import AnalysisMode, Domain, PredictionHorizon, UnratedReason

if TYPE_CHECKING:
    from lumasense_api.db.models.participant import Participant
    from lumasense_api.db.models.user import User


class ProfileResult(TimestampMixin, Base):
    """One run of LumaSense Profile over a session."""

    __tablename__ = "profile_results"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        fk("recording_sessions.id", ondelete="SET NULL"),
    )

    #: NULL when too many domains were masked to justify an overall level. Not
    #: a failure — a correct refusal to state one.
    overall_level: Mapped[int | None] = mapped_column(sa.SmallInteger)
    overall_confidence: Mapped[float | None] = mapped_column(sa.Float)
    overall_lower: Mapped[int | None] = mapped_column(sa.SmallInteger)
    overall_upper: Mapped[int | None] = mapped_column(sa.SmallInteger)

    #: The flags as they stood when this ran. A later baseline revision must not
    #: retroactively change what this result was computed against.
    capability_flags: Mapped[dict[str, bool]] = mapped_column(JsonB, nullable=False, default=dict)

    model_version: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    mode: Mapped[AnalysisMode] = mapped_column(enum_column(AnalysisMode, length=8), nullable=False)
    disclaimer: Mapped[str] = mapped_column(sa.Text, nullable=False)

    participant: Mapped[Participant] = relationship()
    domains: Mapped[list[ProfileDomainResult]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        sa.CheckConstraint(
            "overall_level IS NULL OR overall_level BETWEEN 1 AND 5",
            name="overall_level_range",
        ),
        sa.CheckConstraint(
            "overall_confidence IS NULL OR overall_confidence BETWEEN 0 AND 1",
            name="overall_confidence_range",
        ),
        sa.Index("ix_profile_results_participant_created", "participant_id", "created_at"),
    )


class ProfileDomainResult(Base):
    """One domain's inferred rating within a profile run."""

    __tablename__ = "profile_domain_results"

    id: Mapped[uuid.UUID] = uuid_pk()
    profile_id: Mapped[uuid.UUID] = mapped_column(
        fk("profile_results.id", ondelete="CASCADE"),
        nullable=False,
    )
    domain: Mapped[Domain] = mapped_column(enum_column(Domain, length=24), nullable=False)

    rating: Mapped[int | None] = mapped_column(sa.SmallInteger)
    confidence: Mapped[float | None] = mapped_column(sa.Float)
    unrated_reason: Mapped[UnratedReason | None] = mapped_column(
        enum_column(UnratedReason, length=32),
    )

    #: Which capability flags caused the mask. Empty when nothing masked it.
    masked_by: Mapped[list[str]] = mapped_column(JsonB, nullable=False, default=list)
    masked_feature_keys: Mapped[list[str]] = mapped_column(JsonB, nullable=False, default=list)
    #: Plain-language factors behind the rating, for the explanation panel.
    explanation: Mapped[list[dict[str, object]]] = mapped_column(
        JsonB, nullable=False, default=list
    )

    profile: Mapped[ProfileResult] = relationship(back_populates="domains")

    __table_args__ = (
        sa.UniqueConstraint("profile_id", "domain", name="uq_profile_domain"),
        sa.CheckConstraint("rating IS NULL OR rating BETWEEN 0 AND 3", name="rating_range"),
        sa.CheckConstraint(
            "confidence IS NULL OR confidence BETWEEN 0 AND 1",
            name="confidence_range",
        ),
        # The masking safeguard again: a masked domain has no rating and no
        # confidence, so nothing downstream can read one off it.
        sa.CheckConstraint(
            "(rating IS NULL) <> (unrated_reason IS NULL)",
            name="rated_xor_unrated",
        ),
        sa.CheckConstraint(
            "unrated_reason IS NULL OR confidence IS NULL",
            name="unrated_has_no_confidence",
        ),
    )


class PredictionResult(TimestampMixin, Base):
    """One run of LumaSense Predict at a horizon."""

    __tablename__ = "prediction_results"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )
    horizon: Mapped[PredictionHorizon] = mapped_column(
        enum_column(PredictionHorizon, length=8),
        nullable=False,
    )

    p_improve_overall: Mapped[float | None] = mapped_column(sa.Float)
    overall_lower: Mapped[float | None] = mapped_column(sa.Float)
    overall_upper: Mapped[float | None] = mapped_column(sa.Float)

    model_version: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    mode: Mapped[AnalysisMode] = mapped_column(enum_column(AnalysisMode, length=8), nullable=False)
    disclaimer: Mapped[str] = mapped_column(sa.Text, nullable=False)

    participant: Mapped[Participant] = relationship()
    domains: Mapped[list[PredictionDomainResult]] = relationship(
        back_populates="prediction",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        sa.CheckConstraint(
            "p_improve_overall IS NULL OR p_improve_overall BETWEEN 0 AND 1",
            name="probability_range",
        ),
        sa.CheckConstraint(
            "overall_lower IS NULL OR overall_upper IS NULL OR overall_lower <= overall_upper",
            name="interval_ordered",
        ),
        sa.Index("ix_prediction_results_participant_horizon", "participant_id", "horizon"),
    )


class PredictionDomainResult(Base):
    """One domain's improvement probability within a prediction run."""

    __tablename__ = "prediction_domain_results"

    id: Mapped[uuid.UUID] = uuid_pk()
    prediction_id: Mapped[uuid.UUID] = mapped_column(
        fk("prediction_results.id", ondelete="CASCADE"),
        nullable=False,
    )
    domain: Mapped[Domain] = mapped_column(enum_column(Domain, length=24), nullable=False)

    probability: Mapped[float | None] = mapped_column(sa.Float)
    lower: Mapped[float | None] = mapped_column(sa.Float)
    upper: Mapped[float | None] = mapped_column(sa.Float)

    masked_by: Mapped[list[str]] = mapped_column(JsonB, nullable=False, default=list)
    #: Already at the top of the scale, so "will it improve" has no meaning.
    #: Distinct from masked, and distinct from a low probability.
    at_ceiling: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)

    prediction: Mapped[PredictionResult] = relationship(back_populates="domains")

    __table_args__ = (
        sa.UniqueConstraint("prediction_id", "domain", name="uq_prediction_domain"),
        sa.CheckConstraint(
            "probability IS NULL OR probability BETWEEN 0 AND 1",
            name="probability_range",
        ),
        sa.CheckConstraint(
            "lower IS NULL OR upper IS NULL OR lower <= upper",
            name="interval_ordered",
        ),
    )


class Report(TimestampMixin, Base):
    """A generated PDF report."""

    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )
    generated_by_id: Mapped[uuid.UUID | None] = mapped_column(fk("users.id", ondelete="SET NULL"))

    #: Key in MinIO. As with video, never a URL.
    object_key: Mapped[str | None] = mapped_column(sa.String(512))
    locale: Mapped[str] = mapped_column(sa.String(8), nullable=False, default="en")

    #: Snapshot of what the report contained, so a regenerated PDF can be
    #: compared against the one a family was actually given.
    content_digest: Mapped[str | None] = mapped_column(sa.String(64))

    participant: Mapped[Participant] = relationship()
    generated_by: Mapped[User | None] = relationship()

    __table_args__ = (sa.Index("ix_reports_participant_created", "participant_id", "created_at"),)

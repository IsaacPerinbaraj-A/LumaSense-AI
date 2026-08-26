"""Recording sessions, videos, quality control, jobs, and extracted features.

Video bytes are never stored here. Rows carry an **object key** into MinIO, and
playback happens through a short-lived signed URL issued per request (P5). A
stored URL would outlive its signature, be copied into logs and exports, and
turn a row into a link to a child's face.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lumasense_api.db.base import Base, JsonB, TimestampMixin, enum_column, fk, uuid_pk
from lumasense_shared import Activity, AnalysisMode, VideoStatus
from lumasense_shared.generated.constants import JobStage, JobStatus, Timepoint, UploadedVia

if TYPE_CHECKING:
    from lumasense_api.db.models.participant import Participant
    from lumasense_api.db.models.user import User


class RecordingSession(TimestampMixin, Base):
    """One visit's worth of recordings: the five activities, A1-A5."""

    __tablename__ = "recording_sessions"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )
    timepoint: Mapped[Timepoint] = mapped_column(enum_column(Timepoint, length=16), nullable=False)
    session_date: Mapped[date] = mapped_column(sa.Date, nullable=False)
    uploaded_via: Mapped[UploadedVia] = mapped_column(
        enum_column(UploadedVia, length=16),
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(sa.Text)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(fk("users.id", ondelete="SET NULL"))

    participant: Mapped[Participant] = relationship(back_populates="sessions")
    created_by: Mapped[User | None] = relationship()
    videos: Mapped[list[Video]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        sa.Index("ix_recording_sessions_participant_date", "participant_id", "session_date"),
    )


class Video(TimestampMixin, Base):
    """One activity recording.

    Several takes of the same activity are allowed — a re-record request is
    normal after a QC failure — so ``(session, activity)`` is indexed but not
    unique. Which take counts is decided by status, not by row order.
    """

    __tablename__ = "videos"

    id: Mapped[uuid.UUID] = uuid_pk()
    session_id: Mapped[uuid.UUID] = mapped_column(
        fk("recording_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    activity: Mapped[Activity] = mapped_column(enum_column(Activity, length=8), nullable=False)
    status: Mapped[VideoStatus] = mapped_column(
        enum_column(VideoStatus, length=16),
        nullable=False,
        default=VideoStatus.UPLOADED,
    )

    rerecord_requested: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    rerecord_reason: Mapped[str | None] = mapped_column(sa.Text)

    #: Key in MinIO. Never a URL — see the module docstring.
    object_key: Mapped[str | None] = mapped_column(sa.String(512))
    checksum_sha256: Mapped[str | None] = mapped_column(sa.String(64))
    size_bytes: Mapped[int | None] = mapped_column(sa.BigInteger)

    duration_s: Mapped[float | None] = mapped_column(sa.Float)
    resolution: Mapped[str | None] = mapped_column(sa.String(16))
    fps: Mapped[float | None] = mapped_column(sa.Float)

    uploaded_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )

    session: Mapped[RecordingSession] = relationship(back_populates="videos")
    qc_result: Mapped[QcResult | None] = relationship(
        back_populates="video",
        cascade="all, delete-orphan",
        uselist=False,
    )
    jobs: Mapped[list[AnalysisJob]] = relationship(
        back_populates="video",
        cascade="all, delete-orphan",
    )
    features: Mapped[list[FeatureVector]] = relationship(
        back_populates="video",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        sa.CheckConstraint("duration_s IS NULL OR duration_s > 0", name="duration_positive"),
        sa.CheckConstraint("size_bytes IS NULL OR size_bytes > 0", name="size_positive"),
        sa.Index("ix_videos_session_activity", "session_id", "activity"),
        sa.Index("ix_videos_status", "status"),
    )

    def __repr__(self) -> str:
        """Return a debug representation."""
        return f"<Video {self.activity} {self.status}>"


class QcResult(TimestampMixin, Base):
    """Automatic quality control for one video.

    Every declared QC dimension appears in ``dimensions``, including the ones
    that passed and the ones that did not apply. A missing dimension would read
    as "not checked", which is the same shape as "checked and fine" but means
    something very different to a clinician deciding whether to re-record.
    """

    __tablename__ = "qc_results"

    id: Mapped[uuid.UUID] = uuid_pk()
    video_id: Mapped[uuid.UUID] = mapped_column(
        fk("videos.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    overall_pass: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)

    #: One entry per QC dimension: outcome, measured value, detail.
    dimensions: Mapped[list[dict[str, object]]] = mapped_column(JsonB, nullable=False, default=list)
    #: Machine-readable failure codes from the spec.
    failure_reasons: Mapped[list[str]] = mapped_column(JsonB, nullable=False, default=list)
    #: Plain-language guidance shown to a parent asked to record again.
    parent_hints: Mapped[list[str]] = mapped_column(JsonB, nullable=False, default=list)

    mode: Mapped[AnalysisMode] = mapped_column(enum_column(AnalysisMode, length=8), nullable=False)
    analysed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    video: Mapped[Video] = relationship(back_populates="qc_result")


class AnalysisJob(TimestampMixin, Base):
    """One stage of processing for one video: QC, detect, profile, predict."""

    __tablename__ = "analysis_jobs"

    id: Mapped[uuid.UUID] = uuid_pk()
    video_id: Mapped[uuid.UUID | None] = mapped_column(fk("videos.id", ondelete="CASCADE"))
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        fk("recording_sessions.id", ondelete="CASCADE"),
    )

    stage: Mapped[JobStage] = mapped_column(enum_column(JobStage, length=24), nullable=False)
    status: Mapped[JobStatus] = mapped_column(
        enum_column(JobStatus, length=16),
        nullable=False,
        default=JobStatus.QUEUED,
    )

    celery_task_id: Mapped[str | None] = mapped_column(sa.String(64))
    attempts: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False, default=0)

    queued_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(sa.Text)

    video: Mapped[Video | None] = relationship(back_populates="jobs")

    __table_args__ = (
        # A job belongs to exactly one thing. A stage that targets neither, or
        # both, is a bug in whatever enqueued it.
        sa.CheckConstraint(
            "(video_id IS NULL) <> (session_id IS NULL)",
            name="job_targets_one_subject",
        ),
        sa.Index("ix_analysis_jobs_status_stage", "status", "stage"),
    )


class FeatureVector(TimestampMixin, Base):
    """Features extracted from one video by LumaSense Detect.

    The handoff from the pipeline (P6) to the models (P7). Versioned by feature
    set, so re-running an older model against the features it was trained on
    stays possible after the extractor changes.
    """

    __tablename__ = "feature_vectors"

    id: Mapped[uuid.UUID] = uuid_pk()
    video_id: Mapped[uuid.UUID] = mapped_column(
        fk("videos.id", ondelete="CASCADE"),
        nullable=False,
    )

    feature_set_version: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    #: Feature key to value. Absent keys are meaningful: a feature masked by a
    #: capability flag is omitted, never defaulted to zero.
    values: Mapped[dict[str, object]] = mapped_column(JsonB, nullable=False, default=dict)
    #: Feature keys withheld because a capability flag was unsatisfied.
    masked_feature_keys: Mapped[list[str]] = mapped_column(JsonB, nullable=False, default=list)

    mode: Mapped[AnalysisMode] = mapped_column(enum_column(AnalysisMode, length=8), nullable=False)
    computed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    video: Mapped[Video] = relationship(back_populates="features")

    __table_args__ = (
        sa.UniqueConstraint("video_id", "feature_set_version", name="uq_features_per_version"),
    )

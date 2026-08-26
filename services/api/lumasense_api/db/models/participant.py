"""Participants, their identifiers, consent, and the clinical baseline.

The split between :class:`Participant` and :class:`IdentityVault` is the
privacy design of the whole system. Everything clinical hangs off the
pseudonymous row; nothing that names a child is stored outside the vault, and
the vault's columns are encrypted before they reach the database.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lumasense_api.db.base import Base, JsonB, TimestampMixin, enum_column, fk, uuid_pk
from lumasense_api.db.crypto import EncryptedString
from lumasense_shared import CapabilityFlag, ParticipantGroup, ParticipantStatus
from lumasense_shared.generated.constants import (
    AacUseAccess,
    DevelopmentalLevel,
    HearingStatus,
    MotorStatus,
    UpperLimbFunctionalStatus,
    VisionStatus,
)

if TYPE_CHECKING:
    from lumasense_api.db.models.clinical import DomainRatingRecord, FollowUp, OverallLevelRecord
    from lumasense_api.db.models.media import RecordingSession
    from lumasense_api.db.models.user import ParticipantGuardian, User

#: Participant codes are ``MUL-0001``. The research protocol names the study
#: MULCOM, and the code appears on paper records, so the format is fixed.
PARTICIPANT_CODE_PATTERN = r"^MUL-[0-9]{4}$"

#: Month-precision date of birth. Full dates live in the vault, encrypted; this
#: is what clinical screens and exports use, because a birth month is enough to
#: compute an age band and is far less identifying than an exact date.
DOB_MONTH_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"


class Participant(TimestampMixin, Base):
    """A child enrolled in the study, identified only by a code."""

    __tablename__ = "participants"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_code: Mapped[str] = mapped_column(sa.String(12), nullable=False, unique=True)
    group: Mapped[ParticipantGroup] = mapped_column(
        enum_column(ParticipantGroup, length=8),
        nullable=False,
    )
    status: Mapped[ParticipantStatus] = mapped_column(
        enum_column(ParticipantStatus, length=16),
        nullable=False,
        default=ParticipantStatus.ACTIVE,
    )
    dob_month_year: Mapped[str] = mapped_column(sa.String(7), nullable=False)

    enrolled_on: Mapped[date] = mapped_column(sa.Date, nullable=False)
    withdrawn_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    identity: Mapped[IdentityVault | None] = relationship(
        back_populates="participant",
        cascade="all, delete-orphan",
        uselist=False,
    )
    baseline: Mapped[ClinicalBaseline | None] = relationship(
        back_populates="participant",
        cascade="all, delete-orphan",
        uselist=False,
    )
    consents: Mapped[list[Consent]] = relationship(
        back_populates="participant",
        cascade="all, delete-orphan",
    )
    sessions: Mapped[list[RecordingSession]] = relationship(
        back_populates="participant",
        cascade="all, delete-orphan",
    )
    domain_ratings: Mapped[list[DomainRatingRecord]] = relationship(
        back_populates="participant",
        cascade="all, delete-orphan",
    )
    overall_levels: Mapped[list[OverallLevelRecord]] = relationship(
        back_populates="participant",
        cascade="all, delete-orphan",
    )
    follow_ups: Mapped[list[FollowUp]] = relationship(
        back_populates="participant",
        cascade="all, delete-orphan",
    )
    guardian_links: Mapped[list[ParticipantGuardian]] = relationship(
        back_populates="participant",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        # POSIX regex is PostgreSQL syntax. SQLite reads `~` as bitwise NOT and
        # would fail at DDL time, so these are emitted only where they parse.
        # The same rules are enforced in Pydantic, which covers both.
        sa.CheckConstraint(
            f"participant_code ~ '{PARTICIPANT_CODE_PATTERN}'",
            name="participant_code_format",
        ).ddl_if(dialect="postgresql"),
        sa.CheckConstraint(
            f"dob_month_year ~ '{DOB_MONTH_PATTERN}'",
            name="dob_month_year_format",
        ).ddl_if(dialect="postgresql"),
        sa.CheckConstraint(
            "(status = 'withdrawn') = (withdrawn_at IS NOT NULL)",
            name="withdrawal_consistency",
        ),
        sa.Index("ix_participants_group_status", "group", "status"),
    )

    def __repr__(self) -> str:
        """Return a debug representation carrying no identifiers."""
        return f"<Participant {self.participant_code} {self.group}/{self.status}>"


class IdentityVault(TimestampMixin, Base):
    """Direct identifiers, encrypted at the application layer.

    Read only by an administrator, and every read is audited (P3). Ciphertext is
    not searchable — Fernet randomises the IV — which is why lookup is by
    ``participant_id`` and never by name.
    """

    __tablename__ = "identity_vault"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    child_name: Mapped[str] = mapped_column(EncryptedString, nullable=False)
    guardian_name: Mapped[str] = mapped_column(EncryptedString, nullable=False)
    guardian_phone: Mapped[str | None] = mapped_column(EncryptedString)
    guardian_email: Mapped[str | None] = mapped_column(EncryptedString)
    date_of_birth: Mapped[str | None] = mapped_column(EncryptedString)
    address: Mapped[str | None] = mapped_column(EncryptedString)

    participant: Mapped[Participant] = relationship(back_populates="identity")

    def __repr__(self) -> str:
        """Return a debug representation that never decrypts anything."""
        return f"<IdentityVault participant={self.participant_id}>"


class Consent(TimestampMixin, Base):
    """A consent record, and its withdrawal if one happened.

    Kept as a history rather than a flag: re-consent at a new protocol version
    is a new row, and a withdrawal must remain visible afterwards.
    """

    __tablename__ = "consents"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
    )

    consent_version: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    given_by: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    given_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    withdrawn_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    withdrawal_reason: Mapped[str | None] = mapped_column(sa.Text)

    #: Object key of the signed form in MinIO (P5). Not a URL: the bucket and
    #: signing key are deployment concerns and must not be frozen into a row.
    document_object_key: Mapped[str | None] = mapped_column(sa.String(512))

    participant: Mapped[Participant] = relationship(back_populates="consents")

    __table_args__ = (
        sa.CheckConstraint(
            "withdrawn_at IS NULL OR withdrawn_at >= given_at",
            name="withdrawal_after_consent",
        ),
        sa.Index("ix_consents_participant_given", "participant_id", "given_at"),
    )


class ClinicalBaseline(TimestampMixin, Base):
    """The SLP's baseline assessment, including the capability flags.

    The six capability flags are separate boolean columns rather than a JSON
    blob because masking depends on them: they are queried, indexed, and must be
    impossible to misspell. ``upper_limb_restricted`` is the one with inverted
    polarity — it masks when **true** — which the masking helper in
    ``lumasense_shared`` owns rather than any caller.
    """

    __tablename__ = "clinical_baselines"

    id: Mapped[uuid.UUID] = uuid_pk()
    participant_id: Mapped[uuid.UUID] = mapped_column(
        fk("participants.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    age_months: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    diagnosis_group: Mapped[ParticipantGroup] = mapped_column(
        enum_column(ParticipantGroup, length=8),
        nullable=False,
    )
    developmental_level: Mapped[DevelopmentalLevel] = mapped_column(
        enum_column(DevelopmentalLevel),
        nullable=False,
    )
    motor_status: Mapped[MotorStatus] = mapped_column(enum_column(MotorStatus), nullable=False)
    upper_limb_functional_status: Mapped[UpperLimbFunctionalStatus] = mapped_column(
        enum_column(UpperLimbFunctionalStatus),
        nullable=False,
    )
    hearing_status: Mapped[HearingStatus] = mapped_column(
        enum_column(HearingStatus), nullable=False
    )
    vision_status: Mapped[VisionStatus] = mapped_column(enum_column(VisionStatus), nullable=False)

    #: Multi-select, so a list rather than a column. Values are validated
    #: against ``CurrentCommunicationMode`` in Pydantic (P3); a JSON array
    #: cannot carry a CHECK constraint that would do it here.
    current_communication_mode: Mapped[list[str]] = mapped_column(
        JsonB,
        nullable=False,
        default=list,
    )
    aac_use_access: Mapped[AacUseAccess] = mapped_column(enum_column(AacUseAccess), nullable=False)

    # --- capability flags (build spec 2.6) ---------------------------------
    pointing_possible: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)
    reaching_possible: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)
    upper_limb_restricted: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)
    vision_adequate: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)
    hearing_adequate: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)
    uses_aac: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)

    assessed_by_id: Mapped[uuid.UUID | None] = mapped_column(fk("users.id", ondelete="SET NULL"))
    assessed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    participant: Mapped[Participant] = relationship(back_populates="baseline")
    assessed_by: Mapped[User | None] = relationship()

    __table_args__ = (sa.CheckConstraint("age_months BETWEEN 0 AND 300", name="age_months_range"),)

    def capability_flags(self) -> dict[str, bool]:
        """Return the flags keyed by their spec names.

        Returns:
            A mapping from every :class:`~lumasense_shared.CapabilityFlag` value
            to this baseline's setting, in the spec's order.
        """
        return {flag.value: bool(getattr(self, flag.value)) for flag in CapabilityFlag}

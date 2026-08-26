"""Participant, baseline, consent and identity shapes."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import EmailStr, Field, field_validator

from lumasense_api.db.models.participant import DOB_MONTH_PATTERN, PARTICIPANT_CODE_PATTERN
from lumasense_api.schemas.common import ApiModel
from lumasense_shared import CapabilityFlag, ParticipantGroup, ParticipantStatus, Timepoint
from lumasense_shared.generated.constants import (
    AacUseAccess,
    CurrentCommunicationMode,
    DevelopmentalLevel,
    HearingStatus,
    MotorStatus,
    UpperLimbFunctionalStatus,
    VisionStatus,
)


class CapabilityFlags(ApiModel):
    """The six capability flags (build spec 2.6).

    ``upper_limb_restricted`` is the one with inverted polarity: it masks when
    **true**, where the others mask when false. ``uses_aac`` never masks — it is
    context for interpretation only.
    """

    pointing_possible: bool
    reaching_possible: bool
    upper_limb_restricted: bool
    vision_adequate: bool
    hearing_adequate: bool
    uses_aac: bool

    @classmethod
    def spec_order(cls) -> tuple[str, ...]:
        """Return the flag names in the spec's order.

        Returns:
            The six flag keys.
        """
        return tuple(flag.value for flag in CapabilityFlag)


class ParticipantSummary(ApiModel):
    """A participant as the list and dashboard show them.

    Carries no identifier. A name reaches a screen only through the identity
    vault, which is administrator-only and audited.
    """

    id: str
    participant_code: str
    group: ParticipantGroup
    status: ParticipantStatus
    dob_month_year: str
    consent_given: bool
    baseline_complete: bool
    followup_due: Timepoint | None
    followup_overdue: bool
    last_session_at: datetime | None
    videos_awaiting_qc: int = Field(ge=0)
    rerecord_requested: int = Field(ge=0)


class ClinicalBaselineIn(ApiModel):
    """A baseline assessment being recorded."""

    age_months: int = Field(ge=0, le=300)
    developmental_level: DevelopmentalLevel
    motor_status: MotorStatus
    upper_limb_functional_status: UpperLimbFunctionalStatus
    hearing_status: HearingStatus
    vision_status: VisionStatus
    current_communication_mode: list[CurrentCommunicationMode]
    aac_use_access: AacUseAccess
    capability_flags: CapabilityFlags


class ClinicalBaseline(ClinicalBaselineIn):
    """A recorded baseline."""

    diagnosis_group: ParticipantGroup
    assessed_by: str | None
    assessed_at: datetime | None


class ConsentRecord(ApiModel):
    """A consent record and its withdrawal, if one happened."""

    consent_version: str
    given_by: str
    given_at: datetime
    withdrawn_at: datetime | None
    withdrawal_reason: str | None


class ConsentIn(ApiModel):
    """Consent being recorded."""

    consent_version: str = Field(min_length=1, max_length=32)
    given_by: str = Field(min_length=1, max_length=200)
    given_at: datetime | None = None


class ConsentWithdrawal(ApiModel):
    """A consent withdrawal.

    A reason is required. Withdrawal starts a retention clock that destroys a
    child's recordings, so the record of why must not be optional.
    """

    reason: str = Field(min_length=1, max_length=2000)


class IdentityIn(ApiModel):
    """Direct identifiers being written to the vault.

    Encrypted before they reach the database. Never logged, never returned to a
    role other than administrator, and every read is audited.
    """

    child_name: str = Field(min_length=1, max_length=200)
    guardian_name: str = Field(min_length=1, max_length=200)
    guardian_phone: str | None = Field(default=None, max_length=32)
    guardian_email: EmailStr | None = None
    date_of_birth: date | None = None
    address: str | None = Field(default=None, max_length=500)


class IdentityRecord(ApiModel):
    """The vault contents, decrypted for an administrator."""

    participant_code: str
    child_name: str
    guardian_name: str
    guardian_phone: str | None
    guardian_email: str | None
    date_of_birth: str | None
    address: str | None


class ParticipantCreate(ApiModel):
    """A new enrolment.

    Identity, baseline and consent all arrive together because a participant
    without consent recorded is not enrolled — they are a data-protection
    incident waiting to be found.
    """

    participant_code: str = Field(pattern=PARTICIPANT_CODE_PATTERN)
    group: ParticipantGroup
    dob_month_year: str = Field(pattern=DOB_MONTH_PATTERN)
    enrolled_on: date | None = None
    identity: IdentityIn
    consent: ConsentIn
    baseline: ClinicalBaselineIn | None = None

    @field_validator("participant_code")
    @classmethod
    def _upper(cls, value: str) -> str:
        """Normalise the code to upper case.

        Args:
            value: the submitted code.

        Returns:
            The code as it will be stored.
        """
        return value.upper()


class WithdrawalRequest(ApiModel):
    """A participant being withdrawn from the study."""

    reason: str = Field(min_length=1, max_length=2000)


class ParticipantDetail(ApiModel):
    """One participant's full record.

    P3 fills in what it owns. Sessions, ratings and model results are added by
    P4 and P5; the fields exist now so the web client's shape never changes.
    """

    participant: ParticipantSummary
    baseline: ClinicalBaseline | None
    consent: ConsentRecord | None

"""Initial schema.

Every table the clinical model needs, created in one revision because there is
no deployed database to migrate from — this is the starting point, not a change
to something already running.

Three things in here are not incidental:

* **Tables live in a configured schema, not ``public``.** A hosted PostgreSQL
  provider may expose ``public`` through an automatic REST API, which would put
  clinical tables on the internet by configuration. ``alembic/env.py`` creates
  the schema before this runs.

* **Enums are VARCHAR + CHECK, not native PostgreSQL types.** The clinical
  vocabularies come from a versioned spec and will gain entries; adding one is
  then an ordinary migration rather than ``ALTER TYPE``, which cannot run inside
  a transaction.

* **``domain_ratings`` and ``profile_domain_results`` each carry a
  ``rated_xor_unrated`` constraint.** A behaviour a child cannot physically
  perform is never scored zero — it is left unrated with a reason. That is the
  central safeguard of the clinical model, so the database enforces it rather
  than trusting the caller.

Revision ID: 0001
Revises:
Created: 2026-08-25
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# Imported for the dotted reference the identity-vault columns render as. The
# type is part of the schema: those columns hold ciphertext, and a migration
# that created them as plain text would silently store identifiers in the clear.
import lumasense_api.db.crypto
from alembic import op
from lumasense_api.settings import get_settings

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: Resolved once. ``None`` disables schema qualification, which is what SQLite
#: needs and what a self-hosted server may prefer.
SCHEMA: str | None = get_settings().db_schema


def upgrade() -> None:
    """Create the full schema."""
    op.create_table('participants',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_code', sa.String(length=12), nullable=False),
    sa.Column('group', sa.Enum('g1', 'g2', 'g3', name='participantgroup', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('status', sa.Enum('active', 'withdrawn', name='participantstatus', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('dob_month_year', sa.String(length=7), nullable=False),
    sa.Column('enrolled_on', sa.Date(), nullable=False),
    sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(status = 'withdrawn') = (withdrawn_at IS NOT NULL)", name=op.f('ck_participants_withdrawal_consistency')),
    sa.CheckConstraint("dob_month_year ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'", name=op.f('ck_participants_dob_month_year_format')),
    sa.CheckConstraint("participant_code ~ '^MUL-[0-9]{4}$'", name=op.f('ck_participants_participant_code_format')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_participants')),
    sa.UniqueConstraint('participant_code', name=op.f('uq_participants_participant_code')),
    schema=SCHEMA
    )
    op.create_index('ix_participants_group_status', 'participants', ['group', 'status'], unique=False, schema=SCHEMA)
    op.create_table('users',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('email', sa.String(length=320), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('role', sa.Enum('parent', 'slp', 'researcher', 'admin', name='role', native_enum=False, create_constraint=True, length=48), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('email', name=op.f('uq_users_email')),
    schema=SCHEMA
    )
    op.create_index('ix_users_email_lower', 'users', [sa.literal_column('lower(email)')], unique=True, schema=SCHEMA)
    op.create_index('ix_users_role_active', 'users', ['role', 'active'], unique=False, schema=SCHEMA)
    op.create_table('audit_log',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=True),
    sa.Column('user_email', sa.String(length=320), nullable=False),
    sa.Column('action', sa.Enum('login', 'login_failed', 'identity_read', 'identity_write', 'video_view', 'video_download', 'report_generate', 'report_view', 'consent_give', 'consent_withdraw', 'participant_withdraw', 'rating_create', 'rating_edit', 'overall_level_create', 'overall_level_edit', 'baseline_create', 'baseline_edit', 'rerecord_request', 'analysis_trigger', 'user_create', 'user_update', 'user_deactivate', 'password_reset', 'retention_purge', 'settings_change', name='auditaction', native_enum=False, create_constraint=True, length=32), nullable=False),
    sa.Column('entity_type', sa.String(length=64), nullable=False),
    sa.Column('entity_id', sa.String(length=64), nullable=True),
    sa.Column('ip', sa.String(length=45), nullable=True),
    sa.Column('user_agent', sa.String(length=400), nullable=True),
    sa.Column('detail', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['lumasense.users.id'], name=op.f('fk_audit_log_user_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_log')),
    schema=SCHEMA
    )
    op.create_index('ix_audit_log_action_at', 'audit_log', ['action', 'at'], unique=False, schema=SCHEMA)
    op.create_index('ix_audit_log_at', 'audit_log', ['at'], unique=False, schema=SCHEMA)
    op.create_index('ix_audit_log_entity', 'audit_log', ['entity_type', 'entity_id'], unique=False, schema=SCHEMA)
    op.create_table('clinical_baselines',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('age_months', sa.SmallInteger(), nullable=False),
    sa.Column('diagnosis_group', sa.Enum('g1', 'g2', 'g3', name='participantgroup', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('developmental_level', sa.Enum('mild', 'moderate', 'severe', 'profound', 'not_assessed', name='developmentallevel', native_enum=False, create_constraint=True, length=48), nullable=False),
    sa.Column('motor_status', sa.Enum('independent', 'minimal_support', 'moderate_support', 'dependent', 'not_assessed', name='motorstatus', native_enum=False, create_constraint=True, length=48), nullable=False),
    sa.Column('upper_limb_functional_status', sa.Enum('functional_both_hands', 'functional_one_hand', 'limited_function', 'no_functional_use', 'not_assessed', name='upperlimbfunctionalstatus', native_enum=False, create_constraint=True, length=48), nullable=False),
    sa.Column('hearing_status', sa.Enum('adequate', 'impaired_aided', 'impaired_unaided', 'profound_loss', 'not_assessed', name='hearingstatus', native_enum=False, create_constraint=True, length=48), nullable=False),
    sa.Column('vision_status', sa.Enum('adequate', 'impaired_corrected', 'impaired_uncorrected', 'profound_loss', 'not_assessed', name='visionstatus', native_enum=False, create_constraint=True, length=48), nullable=False),
    sa.Column('current_communication_mode', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('aac_use_access', sa.Enum('none', 'assessed_not_provided', 'provided_not_used', 'in_active_use', 'not_assessed', name='aacuseaccess', native_enum=False, create_constraint=True, length=48), nullable=False),
    sa.Column('pointing_possible', sa.Boolean(), nullable=False),
    sa.Column('reaching_possible', sa.Boolean(), nullable=False),
    sa.Column('upper_limb_restricted', sa.Boolean(), nullable=False),
    sa.Column('vision_adequate', sa.Boolean(), nullable=False),
    sa.Column('hearing_adequate', sa.Boolean(), nullable=False),
    sa.Column('uses_aac', sa.Boolean(), nullable=False),
    sa.Column('assessed_by_id', sa.Uuid(), nullable=True),
    sa.Column('assessed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('age_months BETWEEN 0 AND 300', name=op.f('ck_clinical_baselines_age_months_range')),
    sa.ForeignKeyConstraint(['assessed_by_id'], ['lumasense.users.id'], name=op.f('fk_clinical_baselines_assessed_by_id_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_clinical_baselines_participant_id_participants'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_clinical_baselines')),
    sa.UniqueConstraint('participant_id', name=op.f('uq_clinical_baselines_participant_id')),
    schema=SCHEMA
    )
    op.create_table('consents',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('consent_version', sa.String(length=32), nullable=False),
    sa.Column('given_by', sa.String(length=200), nullable=False),
    sa.Column('given_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('withdrawal_reason', sa.Text(), nullable=True),
    sa.Column('document_object_key', sa.String(length=512), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('withdrawn_at IS NULL OR withdrawn_at >= given_at', name=op.f('ck_consents_withdrawal_after_consent')),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_consents_participant_id_participants'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_consents')),
    schema=SCHEMA
    )
    op.create_index('ix_consents_participant_given', 'consents', ['participant_id', 'given_at'], unique=False, schema=SCHEMA)
    op.create_table('domain_ratings',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('timepoint', sa.Enum('baseline', 'm6', 'm12', name='timepoint', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('domain', sa.Enum('requesting', 'sharing', 'rja', 'intentionality', 'imitation', 'social_engagement', name='domain', native_enum=False, create_constraint=True, length=24), nullable=False),
    sa.Column('rating', sa.SmallInteger(), nullable=True),
    sa.Column('unrated_reason', sa.Enum('masked', 'insufficient_evidence', name='unratedreason', native_enum=False, create_constraint=True, length=32), nullable=True),
    sa.Column('source', sa.Enum('slp', 'ai', name='ratingsource', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('rated_by_id', sa.Uuid(), nullable=True),
    sa.Column('rated_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('(rating IS NULL) <> (unrated_reason IS NULL)', name=op.f('ck_domain_ratings_rated_xor_unrated')),
    sa.CheckConstraint('rating IS NULL OR rating BETWEEN 0 AND 3', name=op.f('ck_domain_ratings_rating_range')),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_domain_ratings_participant_id_participants'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['rated_by_id'], ['lumasense.users.id'], name=op.f('fk_domain_ratings_rated_by_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_domain_ratings')),
    sa.UniqueConstraint('participant_id', 'timepoint', 'domain', 'source', name='uq_domain_rating_per_timepoint'),
    schema=SCHEMA
    )
    op.create_index('ix_domain_ratings_participant_timepoint', 'domain_ratings', ['participant_id', 'timepoint'], unique=False, schema=SCHEMA)
    op.create_table('follow_ups',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('timepoint', sa.Enum('baseline', 'm6', 'm12', name='timepoint', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('due_on', sa.Date(), nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('notified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_follow_ups_participant_id_participants'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_follow_ups')),
    sa.UniqueConstraint('participant_id', 'timepoint', name='uq_follow_up_per_timepoint'),
    schema=SCHEMA
    )
    op.create_index('ix_follow_ups_due', 'follow_ups', ['due_on', 'completed_at'], unique=False, schema=SCHEMA)
    op.create_table('identity_vault',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('child_name', lumasense_api.db.crypto.EncryptedString(), nullable=False),
    sa.Column('guardian_name', lumasense_api.db.crypto.EncryptedString(), nullable=False),
    sa.Column('guardian_phone', lumasense_api.db.crypto.EncryptedString(), nullable=True),
    sa.Column('guardian_email', lumasense_api.db.crypto.EncryptedString(), nullable=True),
    sa.Column('date_of_birth', lumasense_api.db.crypto.EncryptedString(), nullable=True),
    sa.Column('address', lumasense_api.db.crypto.EncryptedString(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_identity_vault_participant_id_participants'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_identity_vault')),
    sa.UniqueConstraint('participant_id', name=op.f('uq_identity_vault_participant_id')),
    schema=SCHEMA
    )
    op.create_table('notifications',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('type', sa.Enum('rerecord', 'followup_due', 'report_ready', 'upload_received', name='notificationtype', native_enum=False, create_constraint=True, length=32), nullable=False),
    sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['lumasense.users.id'], name=op.f('fk_notifications_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_notifications')),
    schema=SCHEMA
    )
    op.create_index('ix_notifications_user_unread', 'notifications', ['user_id', 'read_at'], unique=False, schema=SCHEMA)
    op.create_table('overall_levels',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('timepoint', sa.Enum('baseline', 'm6', 'm12', name='timepoint', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('level', sa.SmallInteger(), nullable=False),
    sa.Column('source', sa.Enum('slp', 'ai', name='ratingsource', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('rated_by_id', sa.Uuid(), nullable=True),
    sa.Column('rated_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('rationale', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('level BETWEEN 1 AND 5', name=op.f('ck_overall_levels_level_range')),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_overall_levels_participant_id_participants'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['rated_by_id'], ['lumasense.users.id'], name=op.f('fk_overall_levels_rated_by_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_overall_levels')),
    sa.UniqueConstraint('participant_id', 'timepoint', 'source', name='uq_overall_level_per_timepoint'),
    schema=SCHEMA
    )
    op.create_table('participant_guardians',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('relationship_to_child', sa.String(length=80), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_participant_guardians_participant_id_participants'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['lumasense.users.id'], name=op.f('fk_participant_guardians_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_participant_guardians')),
    sa.UniqueConstraint('user_id', 'participant_id', name='uq_guardian_link'),
    schema=SCHEMA
    )
    op.create_table('prediction_results',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('horizon', sa.Enum('m6', 'm12', name='predictionhorizon', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('p_improve_overall', sa.Float(), nullable=True),
    sa.Column('overall_lower', sa.Float(), nullable=True),
    sa.Column('overall_upper', sa.Float(), nullable=True),
    sa.Column('model_version', sa.String(length=64), nullable=False),
    sa.Column('mode', sa.Enum('mock', 'real', name='analysismode', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('disclaimer', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('overall_lower IS NULL OR overall_upper IS NULL OR overall_lower <= overall_upper', name=op.f('ck_prediction_results_interval_ordered')),
    sa.CheckConstraint('p_improve_overall IS NULL OR p_improve_overall BETWEEN 0 AND 1', name=op.f('ck_prediction_results_probability_range')),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_prediction_results_participant_id_participants'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_prediction_results')),
    schema=SCHEMA
    )
    op.create_index('ix_prediction_results_participant_horizon', 'prediction_results', ['participant_id', 'horizon'], unique=False, schema=SCHEMA)
    op.create_table('recording_sessions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('timepoint', sa.Enum('baseline', 'm6', 'm12', name='timepoint', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('session_date', sa.Date(), nullable=False),
    sa.Column('uploaded_via', sa.Enum('mobile', 'web', name='uploadedvia', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_by_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['created_by_id'], ['lumasense.users.id'], name=op.f('fk_recording_sessions_created_by_id_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_recording_sessions_participant_id_participants'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_recording_sessions')),
    schema=SCHEMA
    )
    op.create_index('ix_recording_sessions_participant_date', 'recording_sessions', ['participant_id', 'session_date'], unique=False, schema=SCHEMA)
    op.create_table('reports',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('generated_by_id', sa.Uuid(), nullable=True),
    sa.Column('object_key', sa.String(length=512), nullable=True),
    sa.Column('locale', sa.String(length=8), nullable=False),
    sa.Column('content_digest', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['generated_by_id'], ['lumasense.users.id'], name=op.f('fk_reports_generated_by_id_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_reports_participant_id_participants'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reports')),
    schema=SCHEMA
    )
    op.create_index('ix_reports_participant_created', 'reports', ['participant_id', 'created_at'], unique=False, schema=SCHEMA)
    op.create_table('retention_jobs',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('scheduled_purge_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('executed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('executed_by_id', sa.Uuid(), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['executed_by_id'], ['lumasense.users.id'], name=op.f('fk_retention_jobs_executed_by_id_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_retention_jobs_participant_id_participants'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_retention_jobs')),
    schema=SCHEMA
    )
    op.create_index('ix_retention_jobs_due', 'retention_jobs', ['scheduled_purge_at', 'executed_at'], unique=False, schema=SCHEMA)
    op.create_table('prediction_domain_results',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('prediction_id', sa.Uuid(), nullable=False),
    sa.Column('domain', sa.Enum('requesting', 'sharing', 'rja', 'intentionality', 'imitation', 'social_engagement', name='domain', native_enum=False, create_constraint=True, length=24), nullable=False),
    sa.Column('probability', sa.Float(), nullable=True),
    sa.Column('lower', sa.Float(), nullable=True),
    sa.Column('upper', sa.Float(), nullable=True),
    sa.Column('masked_by', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('at_ceiling', sa.Boolean(), nullable=False),
    sa.CheckConstraint('lower IS NULL OR upper IS NULL OR lower <= upper', name=op.f('ck_prediction_domain_results_interval_ordered')),
    sa.CheckConstraint('probability IS NULL OR probability BETWEEN 0 AND 1', name=op.f('ck_prediction_domain_results_probability_range')),
    sa.ForeignKeyConstraint(['prediction_id'], ['lumasense.prediction_results.id'], name=op.f('fk_prediction_domain_results_prediction_id_prediction_results'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_prediction_domain_results')),
    sa.UniqueConstraint('prediction_id', 'domain', name='uq_prediction_domain'),
    schema=SCHEMA
    )
    op.create_table('profile_results',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('session_id', sa.Uuid(), nullable=True),
    sa.Column('overall_level', sa.SmallInteger(), nullable=True),
    sa.Column('overall_confidence', sa.Float(), nullable=True),
    sa.Column('overall_lower', sa.SmallInteger(), nullable=True),
    sa.Column('overall_upper', sa.SmallInteger(), nullable=True),
    sa.Column('capability_flags', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('model_version', sa.String(length=64), nullable=False),
    sa.Column('mode', sa.Enum('mock', 'real', name='analysismode', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('disclaimer', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('overall_confidence IS NULL OR overall_confidence BETWEEN 0 AND 1', name=op.f('ck_profile_results_overall_confidence_range')),
    sa.CheckConstraint('overall_level IS NULL OR overall_level BETWEEN 1 AND 5', name=op.f('ck_profile_results_overall_level_range')),
    sa.ForeignKeyConstraint(['participant_id'], ['lumasense.participants.id'], name=op.f('fk_profile_results_participant_id_participants'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['session_id'], ['lumasense.recording_sessions.id'], name=op.f('fk_profile_results_session_id_recording_sessions'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_profile_results')),
    schema=SCHEMA
    )
    op.create_index('ix_profile_results_participant_created', 'profile_results', ['participant_id', 'created_at'], unique=False, schema=SCHEMA)
    op.create_table('videos',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('session_id', sa.Uuid(), nullable=False),
    sa.Column('activity', sa.Enum('a1', 'a2', 'a3', 'a4', 'a5', name='activity', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('status', sa.Enum('uploaded', 'qc_pending', 'qc_failed', 'processing', 'processed', 'error', name='videostatus', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('rerecord_requested', sa.Boolean(), nullable=False),
    sa.Column('rerecord_reason', sa.Text(), nullable=True),
    sa.Column('object_key', sa.String(length=512), nullable=True),
    sa.Column('checksum_sha256', sa.String(length=64), nullable=True),
    sa.Column('size_bytes', sa.BigInteger(), nullable=True),
    sa.Column('duration_s', sa.Float(), nullable=True),
    sa.Column('resolution', sa.String(length=16), nullable=True),
    sa.Column('fps', sa.Float(), nullable=True),
    sa.Column('uploaded_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('duration_s IS NULL OR duration_s > 0', name=op.f('ck_videos_duration_positive')),
    sa.CheckConstraint('size_bytes IS NULL OR size_bytes > 0', name=op.f('ck_videos_size_positive')),
    sa.ForeignKeyConstraint(['session_id'], ['lumasense.recording_sessions.id'], name=op.f('fk_videos_session_id_recording_sessions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_videos')),
    schema=SCHEMA
    )
    op.create_index('ix_videos_session_activity', 'videos', ['session_id', 'activity'], unique=False, schema=SCHEMA)
    op.create_index('ix_videos_status', 'videos', ['status'], unique=False, schema=SCHEMA)
    op.create_table('analysis_jobs',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('video_id', sa.Uuid(), nullable=True),
    sa.Column('session_id', sa.Uuid(), nullable=True),
    sa.Column('stage', sa.Enum('qc', 'detect', 'profile', 'report_refresh', name='jobstage', native_enum=False, create_constraint=True, length=24), nullable=False),
    sa.Column('status', sa.Enum('queued', 'running', 'succeeded', 'failed', 'cancelled', name='jobstatus', native_enum=False, create_constraint=True, length=16), nullable=False),
    sa.Column('celery_task_id', sa.String(length=64), nullable=True),
    sa.Column('attempts', sa.SmallInteger(), nullable=False),
    sa.Column('queued_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('error', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('(video_id IS NULL) <> (session_id IS NULL)', name=op.f('ck_analysis_jobs_job_targets_one_subject')),
    sa.ForeignKeyConstraint(['session_id'], ['lumasense.recording_sessions.id'], name=op.f('fk_analysis_jobs_session_id_recording_sessions'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['video_id'], ['lumasense.videos.id'], name=op.f('fk_analysis_jobs_video_id_videos'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_analysis_jobs')),
    schema=SCHEMA
    )
    op.create_index('ix_analysis_jobs_status_stage', 'analysis_jobs', ['status', 'stage'], unique=False, schema=SCHEMA)
    op.create_table('feature_vectors',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('video_id', sa.Uuid(), nullable=False),
    sa.Column('feature_set_version', sa.String(length=32), nullable=False),
    sa.Column('values', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('masked_feature_keys', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('mode', sa.Enum('mock', 'real', name='analysismode', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('computed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['video_id'], ['lumasense.videos.id'], name=op.f('fk_feature_vectors_video_id_videos'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_feature_vectors')),
    sa.UniqueConstraint('video_id', 'feature_set_version', name='uq_features_per_version'),
    schema=SCHEMA
    )
    op.create_table('profile_domain_results',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('profile_id', sa.Uuid(), nullable=False),
    sa.Column('domain', sa.Enum('requesting', 'sharing', 'rja', 'intentionality', 'imitation', 'social_engagement', name='domain', native_enum=False, create_constraint=True, length=24), nullable=False),
    sa.Column('rating', sa.SmallInteger(), nullable=True),
    sa.Column('confidence', sa.Float(), nullable=True),
    sa.Column('unrated_reason', sa.Enum('masked', 'insufficient_evidence', name='unratedreason', native_enum=False, create_constraint=True, length=32), nullable=True),
    sa.Column('masked_by', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('masked_feature_keys', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('explanation', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.CheckConstraint('(rating IS NULL) <> (unrated_reason IS NULL)', name=op.f('ck_profile_domain_results_rated_xor_unrated')),
    sa.CheckConstraint('confidence IS NULL OR confidence BETWEEN 0 AND 1', name=op.f('ck_profile_domain_results_confidence_range')),
    sa.CheckConstraint('rating IS NULL OR rating BETWEEN 0 AND 3', name=op.f('ck_profile_domain_results_rating_range')),
    sa.CheckConstraint('unrated_reason IS NULL OR confidence IS NULL', name=op.f('ck_profile_domain_results_unrated_has_no_confidence')),
    sa.ForeignKeyConstraint(['profile_id'], ['lumasense.profile_results.id'], name=op.f('fk_profile_domain_results_profile_id_profile_results'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_profile_domain_results')),
    sa.UniqueConstraint('profile_id', 'domain', name='uq_profile_domain'),
    schema=SCHEMA
    )
    op.create_table('qc_results',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('video_id', sa.Uuid(), nullable=False),
    sa.Column('overall_pass', sa.Boolean(), nullable=False),
    sa.Column('dimensions', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('failure_reasons', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('parent_hints', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('mode', sa.Enum('mock', 'real', name='analysismode', native_enum=False, create_constraint=True, length=8), nullable=False),
    sa.Column('analysed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['video_id'], ['lumasense.videos.id'], name=op.f('fk_qc_results_video_id_videos'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_qc_results')),
    sa.UniqueConstraint('video_id', name=op.f('uq_qc_results_video_id')),
    schema=SCHEMA
    )


def downgrade() -> None:
    """Drop everything this revision created."""
    op.drop_table('qc_results', schema=SCHEMA)
    op.drop_table('profile_domain_results', schema=SCHEMA)
    op.drop_table('feature_vectors', schema=SCHEMA)
    op.drop_index('ix_analysis_jobs_status_stage', table_name='analysis_jobs', schema=SCHEMA)
    op.drop_table('analysis_jobs', schema=SCHEMA)
    op.drop_index('ix_videos_session_activity', table_name='videos', schema=SCHEMA)
    op.drop_index('ix_videos_status', table_name='videos', schema=SCHEMA)
    op.drop_table('videos', schema=SCHEMA)
    op.drop_index('ix_profile_results_participant_created', table_name='profile_results', schema=SCHEMA)
    op.drop_table('profile_results', schema=SCHEMA)
    op.drop_table('prediction_domain_results', schema=SCHEMA)
    op.drop_index('ix_retention_jobs_due', table_name='retention_jobs', schema=SCHEMA)
    op.drop_table('retention_jobs', schema=SCHEMA)
    op.drop_index('ix_reports_participant_created', table_name='reports', schema=SCHEMA)
    op.drop_table('reports', schema=SCHEMA)
    op.drop_index('ix_recording_sessions_participant_date', table_name='recording_sessions', schema=SCHEMA)
    op.drop_table('recording_sessions', schema=SCHEMA)
    op.drop_index('ix_prediction_results_participant_horizon', table_name='prediction_results', schema=SCHEMA)
    op.drop_table('prediction_results', schema=SCHEMA)
    op.drop_table('participant_guardians', schema=SCHEMA)
    op.drop_table('overall_levels', schema=SCHEMA)
    op.drop_index('ix_notifications_user_unread', table_name='notifications', schema=SCHEMA)
    op.drop_table('notifications', schema=SCHEMA)
    op.drop_table('identity_vault', schema=SCHEMA)
    op.drop_index('ix_follow_ups_due', table_name='follow_ups', schema=SCHEMA)
    op.drop_table('follow_ups', schema=SCHEMA)
    op.drop_index('ix_domain_ratings_participant_timepoint', table_name='domain_ratings', schema=SCHEMA)
    op.drop_table('domain_ratings', schema=SCHEMA)
    op.drop_index('ix_consents_participant_given', table_name='consents', schema=SCHEMA)
    op.drop_table('consents', schema=SCHEMA)
    op.drop_table('clinical_baselines', schema=SCHEMA)
    op.drop_index('ix_audit_log_action_at', table_name='audit_log', schema=SCHEMA)
    op.drop_index('ix_audit_log_at', table_name='audit_log', schema=SCHEMA)
    op.drop_index('ix_audit_log_entity', table_name='audit_log', schema=SCHEMA)
    op.drop_table('audit_log', schema=SCHEMA)
    op.drop_index('ix_users_email_lower', table_name='users', schema=SCHEMA)
    op.drop_index('ix_users_role_active', table_name='users', schema=SCHEMA)
    op.drop_table('users', schema=SCHEMA)
    op.drop_index('ix_participants_group_status', table_name='participants', schema=SCHEMA)
    op.drop_table('participants', schema=SCHEMA)

'use client';

/**
 * The Overview tab: enrolment, consent, and withdrawal.
 *
 * Shows no identifying detail, and says so. A clinician who does not know the
 * names are deliberately absent will assume the record is incomplete.
 */
import { useTranslations } from 'next-intl';
import { useState } from 'react';

import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { useWithdrawParticipant } from '@/lib/api/queries';
import type { ParticipantDetail } from '@/lib/api/types';
import { useSession } from '@/lib/auth/session';

export function OverviewTab({ detail }: { detail: ParticipantDetail }): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();
  const canWrite = session.user?.role === 'slp' || session.user?.role === 'admin';
  const withdrawn = detail.participant.status === 'withdrawn';

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t('ui.workspace.tabOverview')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <Field label={t('ui.workspace.birthMonth')} value={detail.participant.dob_month_year} />
          <Field
            label={t('ui.participants.colBaseline')}
            value={
              detail.participant.baseline_complete
                ? t('ui.participants.baselineDone')
                : t('ui.participants.baselineMissing')
            }
          />
          <Field
            label={t('ui.participants.colFollowUp')}
            value={
              detail.participant.followup_due === null
                ? t('ui.participants.noFollowUp')
                : t(`timepoint.${detail.participant.followup_due}.label`)
            }
          />
          <Alert tone="info" className="mt-4">
            {t('ui.workspace.identityLocked')}
          </Alert>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t('ui.workspace.consentVersion')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          {detail.consent === null ? (
            <p className="text-muted-foreground">{t('ui.workspace.noConsent')}</p>
          ) : (
            <>
              <Field
                label={t('ui.workspace.consentVersion')}
                value={detail.consent.consent_version}
              />
              <Field label={t('ui.workspace.consentGivenBy')} value={detail.consent.given_by} />
              <Field
                label={t('ui.workspace.consentGivenAt')}
                value={new Date(detail.consent.given_at).toLocaleDateString()}
              />
              {detail.consent.withdrawn_at !== null && (
                <Alert tone="warning" title={t('ui.workspace.consentWithdrawn')}>
                  {detail.consent.withdrawal_reason}
                </Alert>
              )}
            </>
          )}

          {canWrite && !withdrawn && <WithdrawForm code={detail.participant.participant_code} />}
        </CardContent>
      </Card>
    </div>
  );
}

function Field({ label, value }: { label: string; value: string }): React.JSX.Element {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b pb-2 last:border-0">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value}</span>
    </div>
  );
}

/**
 * Withdrawal.
 *
 * Behind a disclosure and requiring a typed reason. Withdrawal starts a clock
 * that destroys a child's recordings; a single button would make that one
 * mis-click away, and the reason is what the ethics committee reads later.
 */
function WithdrawForm({ code }: { code: string }): React.JSX.Element {
  const t = useTranslations();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const withdraw = useWithdrawParticipant(code);

  if (!open) {
    return (
      <Button
        variant="outline"
        size="sm"
        className="mt-4"
        onClick={() => {
          setOpen(true);
        }}
      >
        {t('ui.workspace.withdraw')}
      </Button>
    );
  }

  return (
    <div className="mt-4 space-y-3 rounded-md border border-destructive/40 p-3">
      <p className="text-sm font-medium">{t('ui.workspace.withdrawTitle')}</p>
      <p className="text-xs text-muted-foreground">{t('ui.workspace.withdrawBody')}</p>

      <div className="space-y-1.5">
        <Label htmlFor="withdraw-reason">{t('ui.workspace.withdrawReason')}</Label>
        <Textarea
          id="withdraw-reason"
          value={reason}
          onChange={(event) => {
            setReason(event.target.value);
          }}
        />
      </div>

      <div className="flex gap-2">
        <Button
          variant="destructive"
          size="sm"
          disabled={reason.trim() === '' || withdraw.isPending}
          onClick={() => {
            withdraw.mutate(reason.trim());
          }}
        >
          {t('ui.workspace.withdrawConfirm')}
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            setOpen(false);
          }}
        >
          {t('ui.action.cancel')}
        </Button>
      </div>
    </div>
  );
}

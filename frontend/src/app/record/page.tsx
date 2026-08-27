'use client';

/**
 * The children a guardian is linked to.
 *
 * The whole screen is one decision — which child am I recording for — so it is
 * the only thing on it. Everything a parent cannot act on is absent rather than
 * disabled: there is no way to open a session from here, because a family cannot
 * open one, and a greyed-out control invites a phone call asking why.
 *
 * A withdrawn child stays on the list. Removing them would answer "where has my
 * child gone" with silence; the card says recording has stopped and points at
 * the clinic.
 */
import { useTranslations } from 'next-intl';
import Link from 'next/link';

import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { useMyChildren } from '@/lib/api/queries';
import type { LinkedChild } from '@/lib/api/types';

export default function MyChildrenPage(): React.JSX.Element {
  const t = useTranslations();
  const { data, isPending, isError } = useMyChildren();

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{t('ui.parent.childrenTitle')}</h1>
        <p className="text-sm text-muted-foreground">{t('ui.parent.childrenSubtitle')}</p>
      </header>

      {isError ? (
        <Alert tone="danger" title={t('ui.state.errorTitle')}>
          {t('ui.parent.loadFailed')}
        </Alert>
      ) : isPending ? (
        <Skeleton className="h-48" />
      ) : data.length === 0 ? (
        <Alert tone="info">{t('ui.parent.noChildren')}</Alert>
      ) : (
        <ul className="space-y-4">
          {data.map((child) => (
            <li key={child.participant_code}>
              <ChildCard child={child} />
            </li>
          ))}
        </ul>
      )}

      <Alert tone="info" title={t('ui.parent.privacyTitle')}>
        {t('ui.parent.privacyBody')}
      </Alert>
    </div>
  );
}

/**
 * One child, and what is owed for them.
 *
 * Three mutually exclusive states, in the order they matter to a family:
 * withdrawn, a session waiting, or nothing to do yet. The last of those says who
 * schedules the next one, because a parent who does not know that reads an empty
 * screen as a fault.
 */
function ChildCard({ child }: { child: LinkedChild }): React.JSX.Element {
  const t = useTranslations();
  const complete = child.activities_recorded >= child.activities_total;

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="font-mono text-lg">{child.participant_code}</CardTitle>
        <p className="text-xs text-muted-foreground">{t('ui.parent.childCodeHelp')}</p>
      </CardHeader>

      <CardContent className="space-y-4">
        {child.relationship_to_child !== null && (
          <p className="text-sm">
            <span className="text-muted-foreground">{t('ui.parent.relationshipLabel')} </span>
            {child.relationship_to_child}
          </p>
        )}

        {child.withdrawn ? (
          <Alert tone="warning" title={t('ui.parent.withdrawnTitle')}>
            {t('ui.parent.withdrawnBody')}
          </Alert>
        ) : child.has_open_session ? (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="info">{t('ui.parent.sessionOpen')}</Badge>
              {child.open_session_timepoint !== null && (
                <span className="text-sm text-muted-foreground">
                  {t('ui.parent.sessionTimepoint', {
                    timepoint: t(`timepoint.${child.open_session_timepoint}.label`),
                  })}
                </span>
              )}
            </div>

            <p className="text-sm tabular-nums">
              {t('ui.parent.progress', {
                recorded: child.activities_recorded,
                total: child.activities_total,
              })}
            </p>

            {child.rerecord_requested > 0 && (
              <Alert tone="warning" className="py-2">
                <span className="text-sm">
                  {t('ui.parent.needsAgain', { count: child.rerecord_requested })}
                </span>
              </Alert>
            )}

            <Button asChild size="lg" className="w-full sm:w-auto">
              <Link href={`/record/${child.participant_code}`}>
                {child.activities_recorded === 0
                  ? t('ui.parent.startRecording')
                  : t('ui.parent.continueRecording')}
              </Link>
            </Button>
          </div>
        ) : complete ? (
          <Alert tone="info" title={t('ui.record.allDoneTitle')}>
            {t('ui.record.allDoneBody')}
          </Alert>
        ) : (
          <div className="space-y-1 text-sm">
            <p>{t('ui.parent.nothingToRecord')}</p>
            <p className="text-muted-foreground">{t('ui.parent.nextSessionScheduled')}</p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

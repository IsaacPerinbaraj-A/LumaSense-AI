'use client';

/**
 * One child's session: the five activities and where each one stands.
 *
 * The list is the protocol, not the uploads — every activity appears whether or
 * not anything has been sent for it, because a parent needs to see what is left
 * as much as what is done. The order is the catalogue's order, and the count in
 * the wording is interpolated from it, so a protocol change never leaves the
 * screen saying "five".
 *
 * A parent cannot open a session and nothing here pretends otherwise. When there
 * is nothing to record the screen says so and says who schedules the next one.
 *
 * `/participants/{code}/sessions` is reachable by a guardian for their own child
 * (`SessionViewDep` in backend deps.py). Quality control is not: `/videos/{id}/qc`
 * is clinical, so nothing on this page reads a QC outcome.
 */
import { ACTIVITIES, ACTIVITY_KEYS } from '@lumasense/shared';
import { ArrowLeft, ChevronRight } from 'lucide-react';
import { useTranslations } from 'next-intl';
import Link from 'next/link';
import { useParams } from 'next/navigation';

import {
  activityState,
  recordedActivityCount,
  newestRecording,
} from '@/components/record/activity-status';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { useMyChildren, useSessions } from '@/lib/api/queries';
import type { VideoSummary } from '@/lib/api/types';
import type { ActivityKey } from '@lumasense/shared';

/** Badge wording for each state. The chips describe the activity, not the video. */
const STATE_LABEL_KEYS: Readonly<Record<ReturnType<typeof activityState>, string>> = {
  todo: 'ui.record.activityTodo',
  recorded: 'ui.record.activityDone',
  again: 'ui.record.activityAgain',
};

export default function SessionPage(): React.JSX.Element {
  const t = useTranslations();
  const params = useParams<{ code: string }>();
  const code = params.code.toUpperCase();

  const children = useMyChildren();
  const sessions = useSessions(code);

  if (children.isError || sessions.isError) {
    return (
      <Alert tone="danger" title={t('ui.state.errorTitle')}>
        {t('ui.parent.loadFailed')}
      </Alert>
    );
  }
  if (children.isPending || sessions.isPending) {
    return <Skeleton className="h-96" />;
  }

  // Absent from `/me/children` means this account is not this child's guardian,
  // which is the same answer the API gives: not found, never "not allowed". A
  // 403 here would confirm the participant exists.
  const child = children.data.find((candidate) => candidate.participant_code === code);
  if (child === undefined) {
    return (
      <Alert tone="danger" title={t('ui.state.notFoundTitle')}>
        {t('ui.state.notFoundBody')}
      </Alert>
    );
  }

  // The open session when there is one, otherwise the most recent — the list
  // arrives newest first — so a finished session can still be looked at.
  const session =
    sessions.data.find((candidate) => candidate.id === child.open_session_id) ?? sessions.data[0];
  const videos: readonly VideoSummary[] = session?.videos ?? [];
  const recorded = recordedActivityCount(videos);
  const total = child.activities_total;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      {/* Absent for a guardian with one child, because /record redirects
          straight back here for them - a control that returns you to the page
          you are on is worse than no control. */}
      {children.data.length > 1 && (
        <Button asChild variant="ghost" size="sm" className="-ml-2">
          <Link href="/record">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            {t('ui.parent.back')}
          </Link>
        </Button>
      )}

      <header className="space-y-1">
        <h1 className="text-2xl font-semibold">{t('ui.record.sessionTitle')}</h1>
        <p className="font-mono text-sm text-muted-foreground">
          {t('ui.record.forChild', { code: child.participant_code })}
        </p>
        <p className="text-sm text-muted-foreground">{t('ui.record.sessionSubtitle', { total })}</p>
      </header>

      {/* Here rather than on the child list, because a guardian with one child
          never sees that list - the fast path replaces the route before it
          renders - and this is the one screen that tells a family who can see
          video of their child. It belongs beside the decision to record, not
          behind an extra tap that most parents will never take. */}
      <Alert tone="info" title={t('ui.parent.privacyTitle')}>
        {t('ui.parent.privacyBody')}
      </Alert>

      {child.withdrawn ? (
        <Alert tone="warning" title={t('ui.parent.withdrawnTitle')}>
          {t('ui.parent.withdrawnBody')}
        </Alert>
      ) : session === undefined ? (
        <Alert tone="info" title={t('ui.parent.nothingToRecord')}>
          {t('ui.parent.nextSessionScheduled')}
        </Alert>
      ) : (
        <>
          <SessionProgress recorded={recorded} total={total} />

          {!child.has_open_session && (
            <Alert tone="info" title={t('ui.record.allDoneTitle')}>
              {t('ui.record.allDoneBody')}
            </Alert>
          )}

          <ul className="space-y-3">
            {ACTIVITY_KEYS.map((activity) => (
              <li key={activity}>
                <ActivityCard
                  code={child.participant_code}
                  activity={activity}
                  videos={videos}
                  openForRecording={child.has_open_session}
                />
              </li>
            ))}
          </ul>

          <p className="text-xs text-muted-foreground">{t('ui.record.sentCannotWatch')}</p>
        </>
      )}
    </div>
  );
}

/**
 * How far through the session the family is.
 *
 * A bar and the same fact in words: a bar alone is unreadable to a screen reader
 * and to anyone who cannot judge a length by eye.
 */
function SessionProgress({
  recorded,
  total,
}: {
  recorded: number;
  total: number;
}): React.JSX.Element {
  const t = useTranslations();
  const percent = total === 0 ? 0 : Math.round((recorded / total) * 100);

  return (
    <div className="space-y-1">
      <div
        role="progressbar"
        aria-label={t('ui.record.progressLabel')}
        aria-valuenow={recorded}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuetext={t('ui.record.progress', { recorded, total })}
        className="h-2 w-full overflow-hidden rounded-full bg-muted"
      >
        <div className="h-full rounded-full bg-primary" style={{ width: `${String(percent)}%` }} />
      </div>
      <p className="text-sm tabular-nums text-muted-foreground">
        {t('ui.record.progress', { recorded, total })}
      </p>
    </div>
  );
}

/**
 * One activity, its state, and the way into it.
 *
 * The button is absent rather than disabled once an activity is done: a family
 * cannot replace a recording on their own — the clinic asks for a new one — and
 * a control that looks available but is not invites a phone call.
 */
function ActivityCard({
  code,
  activity,
  videos,
  openForRecording,
}: {
  code: string;
  activity: ActivityKey;
  videos: readonly VideoSummary[];
  openForRecording: boolean;
}): React.JSX.Element {
  const t = useTranslations();
  const state = activityState(videos, activity);
  const newest = newestRecording(videos, activity);
  const info = ACTIVITIES[activity];

  return (
    <Card>
      <CardHeader className="gap-2 pb-3">
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          {t('ui.record.activityNumber', { number: info.number })}
        </p>
        <CardTitle className="text-base leading-snug">{t(`activity.${activity}.title`)}</CardTitle>
        <div className="flex flex-wrap items-center gap-2">
          <Badge
            tone={state === 'recorded' ? 'success' : state === 'again' ? 'warning' : 'neutral'}
          >
            {t(STATE_LABEL_KEYS[state])}
          </Badge>
          <span className="text-xs text-muted-foreground">
            {t('ui.record.lengthLabel')}: {t(`activity.${activity}.approx_duration_label`)}
          </span>
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        {/* The clinic's own sentence, from the catalogue. The chip above is only
            a label; this is what the family was actually asked to do. */}
        {state === 'again' && (
          <Alert tone="warning" className="py-2">
            <span className="text-sm">{t('wording.rerecord_message')}</span>
          </Alert>
        )}

        {newest !== null && (
          <p className="text-xs text-muted-foreground">
            {t(`status.video_status.${newest.status}.label`)}
          </p>
        )}

        {openForRecording && state !== 'recorded' && (
          <Button asChild size="lg" className="w-full">
            <Link href={`/record/${code}/${activity}`}>
              {t('ui.record.openActivity')}
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

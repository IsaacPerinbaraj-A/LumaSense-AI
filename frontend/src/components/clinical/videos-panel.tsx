'use client';

/**
 * Recording sessions, quality control and playback.
 *
 * The boundary this panel enforces on screen: **a researcher sees that
 * recordings exist and what state they are in, and never gets a way to watch
 * one.** The API refuses them regardless — the button is absent rather than
 * disabled so nobody has to discover that by clicking.
 *
 * A playback URL is requested per view and never held. It is dropped from state
 * as soon as the player is closed, because a URL kept in a component outlives
 * the moment it was authorised for.
 *
 * **Analysis is shown, not merely triggered.** Pressing Analyse queues a chain
 * of four stages that takes minutes on a GPU the browser never talks to, so the
 * only thing the screen can honestly do is read the job rows back and say where
 * the chain is. Until it did, a clinician pressed the button and nothing on the
 * page changed. Three things are now legible for every recording being
 * processed: which stage it is on, what quality control found, and what happens
 * next — including a stage that correctly declined to run, which the API records
 * as `cancelled` and which must never be read as a failure.
 */
import {
  QC_DIMENSIONS,
  QC_OUTCOME_KEYS,
  TIMEPOINT_KEYS,
  type QcOutcome,
  type TimepointKey,
} from '@lumasense/shared';
import { useQueryClient } from '@tanstack/react-query';
import { CalendarPlus, CircleCheck, CircleX, Play, RefreshCw, Sparkles } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useEffect, useRef, useState } from 'react';

import { StatusChip, VideoStatusChip } from './chips';
import { Alert } from '@/components/ui/alert';
import { Badge, type BadgeTone } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { Select } from '@/components/ui/select';
import { Skeleton } from '@/components/ui/skeleton';
import { Textarea } from '@/components/ui/textarea';
import { ApiError } from '@/lib/api/client';
import {
  analysisInFlight,
  keys,
  useCreateSession,
  useJobs,
  useParticipant,
  useQcResult,
  useRequestAnalysis,
  useRequestPlayback,
  useRequestRerecord,
  useSessions,
} from '@/lib/api/queries';
import type { AnalysisJob, QcDimensionResult, VideoSummary } from '@/lib/api/types';
import { useSession } from '@/lib/auth/session';
import { canViewMedia } from '@/lib/auth/session';
import { cn } from '@/lib/utils';

export function VideosPanel({ code }: { code: string }): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();
  const { data, isPending, isError } = useSessions(code);
  // The workspace around this panel already holds the participant under the
  // same query key, so this reads the cache rather than fetching again.
  const participant = useParticipant(code);

  const mayWatch = canViewMedia(session.user?.role);
  const mayAct = session.user?.role === 'slp' || session.user?.role === 'admin';
  const withdrawn = participant.data?.participant.status === 'withdrawn';

  if (isError) {
    return (
      <Alert tone="danger" title={t('ui.state.errorTitle')}>
        {t('ui.state.errorBody')}
      </Alert>
    );
  }
  if (isPending) return <Skeleton className="h-64" />;

  return (
    <div className="space-y-6">
      {!mayWatch && <Alert tone="info">{t('ui.videos.noMediaAccess')}</Alert>}
      {data.length === 0 && <Alert tone="info">{t('ui.workspace.noSessions')}</Alert>}

      {data.map((recording) => (
        <section key={recording.id} className="space-y-3">
          <header className="flex flex-wrap items-baseline gap-2">
            <h2 className="text-base font-semibold">
              {t(`timepoint.${recording.timepoint}.label`)}
            </h2>
            <span className="text-sm text-muted-foreground">{recording.session_date}</span>
            <Badge tone="neutral">{t(`status.uploaded_via.${recording.uploaded_via}.label`)}</Badge>
          </header>

          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {recording.videos.map((video) => (
              <VideoCard
                key={video.id}
                code={code}
                video={video}
                mayWatch={mayWatch}
                mayAct={mayAct}
              />
            ))}
          </div>
        </section>
      ))}

      {/* Always the last child, and never moved: opening the first session makes
          the list above appear, and a form that changed position would remount
          and take the announcement the clinician was just given with it. A
          withdrawn participant gets no form at all — the API answers 409, and
          the panel should not invite an action it knows will be refused. */}
      {mayAct && !withdrawn && <OpenSessionForm code={code} prominent={data.length === 0} />}
    </div>
  );
}

/**
 * The control that opens a recording session.
 *
 * The hinge between the two halves of the study: a family records into a
 * session, and until a clinician opens one there is nothing for them to record
 * into. The timepoint is chosen here rather than by the family because it is
 * what places the recordings in the study — a clinical judgement, which is why
 * the API refuses this call to a parent.
 *
 * Shown open and titled while the participant has no sessions at all, because
 * that is the one state where nothing else on the panel says what to do next.
 * Once recordings exist it collapses behind a single button, so the list of
 * what was actually recorded stays the subject of the page.
 */
function OpenSessionForm({
  code,
  prominent,
}: {
  code: string;
  prominent: boolean;
}): React.JSX.Element {
  const t = useTranslations();
  const [timepoint, setTimepoint] = useState<TimepointKey>(TIMEPOINT_KEYS[0]);
  const [open, setOpen] = useState(prominent);
  const create = useCreateSession(code);

  const form = (
    <div className="space-y-3">
      <p className="max-w-2xl text-sm text-muted-foreground">{t('ui.videos.openSessionHelp')}</p>

      <div className="grid gap-3 sm:max-w-sm">
        <div className="space-y-1.5">
          <Label htmlFor="open-session-timepoint">{t('ui.videos.openSessionTimepoint')}</Label>
          <Select
            id="open-session-timepoint"
            value={timepoint}
            disabled={create.isPending}
            onChange={(event) => {
              setTimepoint(event.target.value as TimepointKey);
            }}
          >
            {TIMEPOINT_KEYS.map((key) => (
              <option key={key} value={key}>
                {t(`timepoint.${key}.label`)}
              </option>
            ))}
          </Select>
        </div>

        <div className="flex justify-start">
          <Button
            disabled={create.isPending}
            onClick={() => {
              // Only the timepoint goes up. `uploaded_via` is left to the API's
              // default: it describes how the recordings arrive, and stamping
              // the family's future uploads with the browser a clinician
              // happened to open the session from would be a guess on record.
              create.mutate({ timepoint });
            }}
          >
            <CalendarPlus className="mr-1.5 h-4 w-4" aria-hidden="true" />
            {create.isPending
              ? t('ui.videos.openSessionSubmitting')
              : t('ui.videos.openSessionSubmit')}
          </Button>
        </div>
      </div>

      {/* One region for both outcomes, kept in the DOM while idle so a screen
          reader announces the change rather than the region's arrival. */}
      <p
        role="status"
        aria-live="polite"
        className={cn(
          'min-h-5 max-w-2xl text-sm',
          create.isError ? 'text-destructive' : 'text-status-complete',
        )}
      >
        {create.isSuccess && t('ui.videos.openSessionCreated')}
        {create.isError && t(openSessionFailureKey(create.error))}
      </p>
    </div>
  );

  if (prominent) {
    return (
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">{t('ui.videos.openSessionTitle')}</CardTitle>
        </CardHeader>
        <CardContent>{form}</CardContent>
      </Card>
    );
  }

  return (
    <section className="space-y-3 border-t pt-4">
      <Button
        variant="ghost"
        size="sm"
        aria-expanded={open}
        onClick={() => {
          setOpen((shown) => !shown);
        }}
      >
        <CalendarPlus className="mr-1.5 h-4 w-4" aria-hidden="true" />
        {t('ui.videos.openSessionTitle')}
      </Button>
      {open && form}
    </section>
  );
}

/**
 * Which failure a clinician is told about.
 *
 * The route's only conflict is a withdrawal, which can happen between this page
 * loading and the button being pressed — so a 409 that does not name it is the
 * other conflict worth distinguishing, a session already open. Collapsing the
 * two would tell a clinician to reuse a session that does not exist, or invite
 * a second record of one visit.
 */
function openSessionFailureKey(error: Error | null): string {
  if (!(error instanceof ApiError) || error.status !== 409) return 'ui.videos.openSessionFailed';
  return error.message === 'participant_withdrawn'
    ? 'ui.videos.openSessionWithdrawn'
    : 'ui.videos.openSessionExists';
}

function VideoCard({
  code,
  video,
  mayWatch,
  mayAct,
}: {
  code: string;
  video: VideoSummary;
  mayWatch: boolean;
  mayAct: boolean;
}): React.JSX.Element {
  const t = useTranslations();
  const client = useQueryClient();
  const [rerecording, setRerecording] = useState(false);
  const [reason, setReason] = useState('');
  // Held only while the player is open, then dropped.
  const [playbackUrl, setPlaybackUrl] = useState<string | null>(null);

  const playback = useRequestPlayback();
  const analyse = useRequestAnalysis();
  const rerecord = useRequestRerecord();

  const jobs = useJobs(video.id);
  const chain = analysisChain(jobs.data ?? []);

  // Quality control is asked for once the row says a result exists, and also
  // once this recording's own QC stage has succeeded — the row is a snapshot
  // from whenever the sessions list was last read, and the chain finishing is
  // the newer fact. Asked for in neither case, the request is a guaranteed 404.
  const qcReady = video.qc_available || chain.qcSucceeded;

  // A stage finishing changes rows this panel is already showing: the
  // recording's status, and whether a quality control result exists. The jobs
  // query is the only thing watching, so without this a clinician sees every
  // stage succeed beside a chip that still says the recording is waiting for
  // checks, until they reload the page. The start of a chain needs no
  // equivalent — `useRequestAnalysis` invalidates the participant subtree, and
  // the sessions key lives under it.
  //
  // The ref starts empty rather than at zero so that opening the tab on a
  // recording analysed last week refetches nothing: the first reading of a
  // chain is a reading, and only a change after it is news.
  const settled = chain.settled;
  const jobsLoaded = jobs.isSuccess;
  const seen = useRef<number | null>(null);
  useEffect(() => {
    if (!jobsLoaded) return;
    if (seen.current === settled) return;
    const first = seen.current === null;
    seen.current = settled;
    if (first) return;
    void client.invalidateQueries({ queryKey: keys.sessions(code) });
    void client.invalidateQueries({ queryKey: keys.qc(video.id) });
  }, [jobsLoaded, settled, client, code, video.id]);

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center justify-between gap-2 text-sm">
          <span>{t(`activity.${video.activity}.short_title`)}</span>
          <VideoStatusChip status={video.status} rerecordRequested={video.rerecord_requested} />
        </CardTitle>
      </CardHeader>

      <CardContent className="space-y-3 text-sm">
        <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs text-muted-foreground">
          {video.duration_s !== null && (
            <>
              <dt>{t('ui.videos.duration')}</dt>
              <dd className="text-right tabular-nums">{Math.round(video.duration_s)}s</dd>
            </>
          )}
          {video.resolution !== null && (
            <>
              <dt>{t('ui.videos.resolution')}</dt>
              <dd className="text-right">{video.resolution}</dd>
            </>
          )}
        </dl>

        {video.rerecord_requested && (
          <Alert tone="warning" className="py-2">
            <span className="text-xs">{t('ui.videos.rerecordRequested')}</span>
          </Alert>
        )}

        {/* Above the buttons, because it is the state the buttons act on. A
            recording nobody has analysed has no chain and no section. */}
        {chain.total > 0 && <AnalysisProgress chain={chain} />}

        {qcReady && <QcDetails videoId={video.id} />}

        {playbackUrl !== null && (
          <div className="space-y-1">
            <video
              src={playbackUrl}
              controls
              className="w-full rounded-md bg-black"
              // Never persisted, never preloaded: the URL expires and the
              // request that minted it was audited for this moment only.
              preload="none"
            >
              <track kind="captions" />
            </video>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setPlaybackUrl(null);
              }}
            >
              {t('ui.action.close')}
            </Button>
          </div>
        )}

        <div className="flex flex-wrap gap-1.5">
          {mayWatch && video.status !== 'uploaded' && playbackUrl === null && (
            <Button
              variant="outline"
              size="sm"
              disabled={playback.isPending}
              onClick={() => {
                playback.mutate(video.id, {
                  onSuccess: (result) => {
                    setPlaybackUrl(result.url);
                  },
                });
              }}
            >
              <Play className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              {t('ui.videos.watch')}
            </Button>
          )}

          {mayAct && (
            <>
              {/* Refused by the route in both of these states rather than
                  merely awkward: 409 `video_not_uploaded` while the slot holds
                  no bytes, 409 `analysis_already_running` while any stage is
                  queued or running. The button says which of the two it is
                  instead of making a clinician find out by pressing it. */}
              <Button
                variant="ghost"
                size="sm"
                disabled={analyse.isPending || chain.running || video.status === 'uploaded'}
                onClick={() => {
                  analyse.mutate(video.id);
                }}
              >
                <Sparkles className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                {chain.running ? t('ui.videos.analyseRunning') : t('ui.videos.analyse')}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setRerecording((open) => !open);
                }}
              >
                <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                {t('ui.videos.requestRerecord')}
              </Button>
            </>
          )}
        </div>

        {mayAct && video.status === 'uploaded' && (
          <p className="text-xs text-muted-foreground">{t('ui.videos.analyseNotUploaded')}</p>
        )}

        {/* One region for both outcomes, kept in the DOM while idle so a screen
            reader announces the change rather than the region's arrival. */}
        {mayAct && (
          <p
            role="status"
            aria-live="polite"
            className={cn(
              'min-h-4 text-xs',
              analyse.isError ? 'text-destructive' : 'text-status-complete',
            )}
          >
            {analyse.isSuccess && t('ui.videos.analyseQueued')}
            {analyse.isError && t(analyseFailureKey(analyse.error))}
          </p>
        )}

        {rerecording && (
          <div className="space-y-2 rounded-md border p-2">
            <Label htmlFor={`reason-${video.id}`} className="text-xs">
              {t('ui.videos.rerecordReason')}
            </Label>
            {/* A parent reads this. It must say what to do differently, not
                what the child failed to do. */}
            <p className="text-xs text-muted-foreground">{t('ui.videos.rerecordReasonHelp')}</p>
            <Textarea
              id={`reason-${video.id}`}
              value={reason}
              onChange={(event) => {
                setReason(event.target.value);
              }}
            />
            <Button
              size="sm"
              disabled={reason.trim() === '' || rerecord.isPending}
              onClick={() => {
                rerecord.mutate(
                  { videoId: video.id, reason: reason.trim() },
                  {
                    onSuccess: () => {
                      setRerecording(false);
                      setReason('');
                    },
                  },
                );
              }}
            >
              {t('ui.action.save')}
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/**
 * Which analysis failure a clinician is told about.
 *
 * `request_analysis` has exactly two conflicts and they call for opposite
 * actions: nothing has been uploaded for this slot, which no amount of retrying
 * fixes, or a chain is already under way, which means the work is happening.
 * Collapsing them into one message would send a clinician chasing a family for
 * a recording that already arrived.
 */
function analyseFailureKey(error: Error | null): string {
  if (!(error instanceof ApiError) || error.status !== 409) return 'ui.videos.analyseFailed';
  return error.message === 'video_not_uploaded'
    ? 'ui.videos.analyseNotUploaded'
    : 'ui.videos.analyseAlreadyRunning';
}

// --- analysis ----------------------------------------------------------------

/**
 * What the job rows say about one recording's chain.
 *
 * Derived rather than stored, and derived in one place, because the same four
 * rows answer four different questions on screen — the headline, the progress
 * bar, what to do next, and whether the Analyse button would be refused — and
 * three of those answered from their own reading of the array is how a panel
 * comes to say "running" beside a button that says the run has finished.
 */
export interface AnalysisChain {
  jobs: readonly AnalysisJob[];
  /** Stages the API queued, in the order they run. */
  total: number;
  /** Stages that have stopped moving, whatever they decided. */
  settled: number;
  /**
   * Stages that actually ran and succeeded.
   *
   * Distinct from `settled`, which also counts a stage that was cancelled
   * because an earlier one refused the recording. Filling the bar on cancelled
   * stages made a chain that stopped at quality control read "4 of 4 steps
   * finished. 3 did not run." over a full bar - two statements that cannot both
   * be true, on the screen a clinician uses to decide whether to ask a family
   * to record again.
   */
  succeeded: number;
  /** Whether any stage could still change. */
  running: boolean;
  /** The stage the chain is on, or null once nothing is queued or running. */
  current: AnalysisJob | null;
  /** The first stage that failed, if one did. */
  failed: AnalysisJob | null;
  /**
   * Stages that declined to run.
   *
   * `cancelled` in the API, and NOT a failure: the commonest one is profiling
   * waiting for the rest of the session to arrive. Kept apart from `failed` so
   * the screen can never report the two the same way.
   */
  skipped: readonly AnalysisJob[];
  /** Whether quality control has produced a result for this recording. */
  qcSucceeded: boolean;
}

export function analysisChain(jobs: readonly AnalysisJob[]): AnalysisChain {
  return {
    jobs,
    total: jobs.length,
    settled: jobs.filter((job) => job.status !== 'queued' && job.status !== 'running').length,
    succeeded: jobs.filter((job) => job.status === 'succeeded').length,
    running: analysisInFlight(jobs),
    // Running before queued: several rows can be queued at once, and the one
    // actually being worked is the one to name.
    current:
      jobs.find((job) => job.status === 'running') ??
      jobs.find((job) => job.status === 'queued') ??
      null,
    failed: jobs.find((job) => job.status === 'failed') ?? null,
    skipped: jobs.filter((job) => job.status === 'cancelled'),
    qcSucceeded: jobs.some((job) => job.stage === 'qc' && job.status === 'succeeded'),
  };
}

/** The one sentence that says where the chain is. */
export function analysisHeadlineKey(chain: AnalysisChain): string {
  if (chain.running) return 'ui.videos.analysisNow';
  if (chain.failed !== null) return 'ui.videos.analysisStopped';
  if (chain.skipped.length > 0) return 'ui.videos.analysisIncomplete';
  return 'ui.videos.analysisDone';
}

/**
 * Why a stage stopped, in the clinician's language.
 *
 * The reasons are the worker's own, written to `analysis_jobs.error` by
 * `StepOutcome.skipped` and listed in the runbook. They are short non-clinical
 * codes meant for an operator reading a database row, so each is mapped to a
 * sentence here; an unmapped one is shown with its code rather than swallowed,
 * because the code is what the runbook tells an operator to look for.
 */
const SKIP_REASON_KEYS: Readonly<Record<string, string>> = {
  waiting_for_other_activities: 'ui.videos.stageSkippedWaiting',
  quality_control_failed: 'ui.videos.stageSkippedQcFailed',
  rerecord_requested: 'ui.videos.stageSkippedRerecord',
  earlier_stage_did_not_complete: 'ui.videos.stageSkippedEarlier',
  recording_session_missing: 'ui.videos.stageSkippedSessionMissing',
  no_report_requested: 'ui.videos.stageSkippedNoReport',
};

export function stageNoteKey(job: AnalysisJob): string | null {
  if (job.status === 'cancelled') {
    if (job.error === null) return 'ui.videos.stageSkippedUnstated';
    return SKIP_REASON_KEYS[job.error] ?? 'ui.videos.stageSkippedOther';
  }
  if (job.status === 'failed') {
    return job.error === null ? 'ui.videos.stageFailedUnstated' : 'ui.videos.stageFailed';
  }
  return null;
}

/**
 * What happens next, and what the clinician can do now.
 *
 * Ordered by what the clinician would act on first. A recording that failed
 * quality control, or one already asked for again, needs a family contacted; a
 * profile waiting on the rest of the session needs nothing at all, and saying
 * so is the whole point of distinguishing it.
 */
export function analysisNextKey(chain: AnalysisChain): string {
  if (chain.running) return 'ui.videos.nextRunning';
  if (chain.failed !== null) return 'ui.videos.nextFailed';
  const reasons = new Set(chain.skipped.map((job) => job.error));
  if (reasons.has('quality_control_failed') || reasons.has('rerecord_requested')) {
    return 'ui.videos.nextRerecord';
  }
  if (reasons.has('waiting_for_other_activities')) return 'ui.videos.nextWaiting';
  if (chain.skipped.length > 0) return 'ui.videos.nextIncomplete';
  return 'ui.videos.nextDone';
}

/**
 * Where the analysis of one recording has got to.
 *
 * Every stage is listed, in order, whatever it did — the chain is a sequence
 * and a clinician reading only the current stage cannot tell whether the two
 * before it succeeded or declined. Stage and status wording is the catalogue's,
 * so this panel and the runbook name the same thing the same way.
 */
function AnalysisProgress({ chain }: { chain: AnalysisChain }): React.JSX.Element {
  const t = useTranslations();
  // While the chain runs, the stage worth naming is the one being worked; once
  // it has stopped, it is the one that stopped it.
  const named = chain.running ? chain.current : chain.failed;
  const headline = t(analysisHeadlineKey(chain), {
    stage: named === null ? '' : t(`status.job_stage.${named.stage}.label`),
    status: named === null ? '' : t(`status.job_status.${named.status}.label`),
    done: chain.succeeded,
    total: chain.total,
    skipped: chain.skipped.length,
  });

  return (
    <section className="space-y-2 rounded-md border p-2">
      <p className="text-xs font-medium">{t('ui.videos.jobsTitle')}</p>

      <div
        role="progressbar"
        aria-label={t('ui.videos.analysisProgress')}
        aria-valuemin={0}
        aria-valuemax={chain.total}
        aria-valuenow={chain.succeeded}
        aria-valuetext={headline}
        className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
      >
        <div
          className="h-full rounded-full bg-primary transition-all"
          style={{ width: `${String(Math.round((chain.succeeded / chain.total) * 100))}%` }}
        />
      </div>

      {/* The bar is not announced as it fills — a progressbar is only read when
          it has focus, and this one never does. The same sentence goes in a
          live region so a clinician who is not watching the screen is told the
          chain moved. */}
      <p role="status" aria-live="polite" className="text-xs">
        {headline}
      </p>

      <ol className="space-y-1.5">
        {chain.jobs.map((job) => {
          const note = stageNoteKey(job);
          return (
            <li key={job.id} className="space-y-0.5">
              <div className="flex items-start justify-between gap-2 text-xs">
                <span className="min-w-0">{t(`status.job_stage.${job.stage}.label`)}</span>
                <StatusChip enumKey="job_status" value={job.status} className="shrink-0" />
              </div>
              {note !== null && (
                <p className="break-words text-xs text-muted-foreground">
                  {t(note, { reason: job.error ?? '' })}
                </p>
              )}
            </li>
          );
        })}
      </ol>

      <p className="text-xs text-muted-foreground">{t('ui.videos.analysisChainHelp')}</p>

      <div>
        <p className="text-xs font-medium">{t('ui.videos.nextTitle')}</p>
        <p className="text-xs text-muted-foreground">
          {/* The profile lives behind a tab, named by the tab's own string so
              the two cannot come to disagree about what it is called. */}
          {t(analysisNextKey(chain), { tab: t('ui.profile.title') })}
        </p>
      </div>
    </section>
  );
}

// --- quality control ---------------------------------------------------------

/** Which tone carries each outcome. The label beside it always says which. */
const QC_TONE: Readonly<Record<QcOutcome, BadgeTone>> = {
  pass: 'success',
  warn: 'warning',
  fail: 'danger',
  not_applicable: 'neutral',
};

/** How many dimensions landed on each outcome. */
export function qcCounts(
  dimensions: readonly QcDimensionResult[],
): Readonly<Record<QcOutcome, number>> {
  const counts: Record<QcOutcome, number> = { pass: 0, warn: 0, fail: 0, not_applicable: 0 };
  for (const dimension of dimensions) counts[dimension.outcome] += 1;
  return counts;
}

/**
 * Quality control for one recording.
 *
 * Three readings of the same result, in the order a clinician needs them: the
 * verdict, a tally of every declared dimension by outcome, and then only the
 * dimensions that did not pass, each with what the family should do differently.
 * The tally is what makes it safe to lead with the failures — a list of failures
 * alone reads as "these were checked", where "12 pass, 2 fail" says everything
 * was checked and these two fell short. The full list stays one click away.
 *
 * The label and the hint are the catalogue's, keyed by dimension, rather than
 * the `parent_hints` array on the response: that array is assembled by the
 * pipeline from these same dimensions and arrives in English whatever locale
 * the clinician is reading in, and it drops warnings entirely.
 */
function QcDetails({ videoId }: { videoId: string }): React.JSX.Element {
  const t = useTranslations();
  const [showAll, setShowAll] = useState(false);
  const { data, isPending, isError } = useQcResult(videoId);

  if (isPending) return <Skeleton className="h-32" />;
  if (isError) return <Alert tone="info">{t('ui.videos.qcUnavailable')}</Alert>;

  const counts = qcCounts(data.dimensions);
  const notPassed = data.dimensions.filter(
    (dimension) => dimension.outcome === 'fail' || dimension.outcome === 'warn',
  );

  return (
    <section className="space-y-2 rounded-md border p-2">
      <p className="text-xs font-medium">{t('ui.videos.qualityChecks')}</p>

      <div className="flex items-center gap-2 text-sm font-medium">
        {data.overall_pass ? (
          <CircleCheck className="h-4 w-4 shrink-0 text-status-complete" aria-hidden="true" />
        ) : (
          <CircleX className="h-4 w-4 shrink-0 text-destructive" aria-hidden="true" />
        )}
        {data.overall_pass ? t('ui.videos.qcPassed') : t('ui.videos.qcFailed')}
      </div>

      <div className="flex flex-wrap gap-1.5">
        {QC_OUTCOME_KEYS.filter((outcome) => counts[outcome] > 0).map((outcome) => (
          <Badge key={outcome} tone={QC_TONE[outcome]}>
            {counts[outcome]} {t(`qc.outcome.${outcome}.label`)}
          </Badge>
        ))}
      </div>

      {notPassed.length > 0 && (
        <div>
          <p className="text-xs font-medium">{t('ui.videos.parentHints')}</p>
          <ul className="mt-1 space-y-1.5">
            {notPassed.map((dimension) => (
              <li key={dimension.dimension} className="space-y-0.5">
                <QcDimensionRow dimension={dimension} />
                <p className="text-xs text-muted-foreground">
                  {t(
                    `qc.${QC_DIMENSIONS[dimension.dimension].group}.${dimension.dimension}.parent_hint`,
                  )}
                </p>
              </li>
            ))}
          </ul>
        </div>
      )}

      <Button
        variant="ghost"
        size="sm"
        aria-expanded={showAll}
        onClick={() => {
          setShowAll((open) => !open);
        }}
      >
        {showAll ? t('ui.videos.qcHideAll') : t('ui.videos.qcShowAll')}
      </Button>

      {showAll && (
        <ul className="space-y-0.5">
          {data.dimensions.map((dimension) => (
            <li key={dimension.dimension}>
              <QcDimensionRow dimension={dimension} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** One dimension and what it found. */
function QcDimensionRow({ dimension }: { dimension: QcDimensionResult }): React.JSX.Element {
  const t = useTranslations();
  return (
    <div className="flex items-start justify-between gap-2 text-xs">
      <span className="min-w-0 text-muted-foreground">
        {/* QC keys are grouped by the dimension's GROUP, not by a literal
            "dimension" segment — qc.video.orientation.label, not
            qc.dimension.orientation.label. The group comes from the generated
            spec so the two can never disagree. */}
        {t(`qc.${QC_DIMENSIONS[dimension.dimension].group}.${dimension.dimension}.label`)}
      </span>
      <Badge tone={QC_TONE[dimension.outcome]} className="shrink-0">
        {t(`qc.outcome.${dimension.outcome}.label`)}
      </Badge>
    </div>
  );
}

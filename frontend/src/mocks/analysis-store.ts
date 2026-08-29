/**
 * Analysis chains this process is running, and the clock they are read off.
 *
 * `MockJobQueue` records a chain and runs nothing, which is right for the API
 * process — there is no GPU under it. But the docstring of
 * `backend/lumasense_api/jobs/provider.py` says the web app sees a job move
 * through its states *because the mock advances it*, and nothing was advancing
 * it: a clinician clicked Analyse, the four rows came back `queued` forever,
 * and for a recording a family had just sent there was no quality-control
 * result to reach either. The screen did not change. This module is the half of
 * that sentence that was missing.
 *
 * **Derived from elapsed time, never from a timer.** A chain records the moment
 * it was requested and every read computes what has happened since. No
 * `setInterval`, no `setTimeout`: a handler that spawned one would keep firing
 * after the test that made it had finished, and a dev server left open over a
 * lunch break would accumulate one per click. Nothing here runs while nobody is
 * looking, and a reader that never comes back costs nothing.
 *
 * **And not instantly.** A chain that completed before its own 202 returned
 * would teach a demo audience the opposite of the truth — this is minutes of
 * GPU work in Chennai, and the point of showing it at all is that a clinician
 * watches it move. {@link advanceMockAnalysis} is how a test gets the same
 * progression without waiting for it.
 *
 * The stage order is a contract, not a presentation choice: each stage reads
 * what the one before it wrote. See `STAGE_CHAIN` in the provider module.
 */
import type { AnalysisJob, VideoSummary } from '@/lib/api/types';
import type { JobStage, JobStatus } from '@lumasense/shared';

/**
 * `STAGE_CHAIN` in `backend/lumasense_api/jobs/provider.py`.
 *
 * Spelled out rather than taken as `JOB_STAGE_KEYS`, which is the same four
 * names in the same order today. That order is the enum's declaration order and
 * carries no meaning; this one is a dependency order — detection reads quality
 * control's verdict, profiling reads detection's features — so a stage inserted
 * into the enum would silently reorder the chain. `satisfies` still fails the
 * build if a stage is renamed out from under it.
 */
const STAGE_CHAIN = [
  'qc',
  'detect',
  'profile',
  'report_refresh',
] as const satisfies readonly JobStage[];

/** The stages `POST /videos/{id}/analyse` reports it accepted. */
export const ANALYSIS_STAGES: readonly JobStage[] = STAGE_CHAIN;

/**
 * How long the response takes to reach a worker.
 *
 * `request_analysis` writes every row `queued` and dispatches the chain from a
 * background task *after* the response is on its way, so a client that reads
 * the jobs the instant its 202 lands sees four queued rows and no running one.
 * Starting the first stage at zero would hide that state, which is the one the
 * screen has to be able to render.
 */
const DISPATCH_DELAY_MS = 1_000;

/**
 * How long one stage occupies.
 *
 * A demo pace, not a claim about the pipeline: real detection is minutes of GPU
 * time. Long enough that each stage is legible as it passes on a screen
 * refreshing every second or two, short enough that a clinic visitor sees the
 * chain finish rather than losing interest halfway.
 */
const STAGE_DURATION_MS = 3_000;

/**
 * Why a stage after quality control did not run.
 *
 * `blocking_reason` in `backend/lumasense_worker/steps/base.py`, verbatim: the
 * worker writes its reason to `AnalysisJob.error`, and a row that said only
 * "cancelled" leaves whoever reads it guessing which of several reasons applied.
 */
const BLOCKED_BY_QC = 'quality_control_failed';

/** One requested chain. Nothing here is a result; results are derived below. */
interface Chain {
  /** Epoch milliseconds, as `Date.now()` reports them. */
  requestedAt: number;
  /**
   * Whether quality control will refuse this recording.
   *
   * Decided when the chain is requested, from the state the recording is
   * already in, and then held: a mock that rolled a verdict per read would
   * report a recording usable and unusable within the same second. A recording
   * the clinic has already asked a family to send again fails again — the
   * alternative is a demo where re-analysing a failed recording quietly clears
   * the re-record request the family can still see.
   */
  verdictFails: boolean;
}

/** Chains by video id. One per recording: a second request is refused. */
const chains = new Map<string, Chain>();

/**
 * Forget every chain.
 *
 * Called from `resetSessionStore`, so the one reset that clears the mock's
 * recordings clears what is being done to them as well. Left separate, a
 * recording would come back to the next test un-analysed while a chain still
 * claimed to be running against its id.
 */
export function resetAnalysisStore(): void {
  chains.clear();
}

/**
 * Move every running chain further into the past.
 *
 * The test-facing clock, and the reason there is no timer to fake: elapsed time
 * is the only input, so a suite that would otherwise sit through thirteen
 * seconds of stage durations moves the start instead. Deterministic, and it
 * leaves nothing behind for the next test.
 *
 * @param ms - how much further along every chain should read.
 */
export function advanceMockAnalysis(ms: number): void {
  for (const [videoId, chain] of chains) {
    chains.set(videoId, { ...chain, requestedAt: chain.requestedAt - ms });
  }
}

/** When one stage occupies the worker, in epoch milliseconds. */
interface StageWindow {
  startsAt: number;
  endsAt: number;
}

/**
 * The window stage `index` runs in.
 *
 * @param chain - the requested chain.
 * @param index - the stage's position in {@link STAGE_CHAIN}.
 * @returns When it starts and finishes.
 */
function windowOf(chain: Chain, index: number): StageWindow {
  const startsAt = chain.requestedAt + DISPATCH_DELAY_MS + index * STAGE_DURATION_MS;
  return { startsAt, endsAt: startsAt + STAGE_DURATION_MS };
}

/**
 * What a stage's row says once it is over.
 *
 * Quality control always *succeeds*: it ran and produced a verdict, and a
 * failing verdict is a completed stage — `qc.py` returns `StepOutcome.done`
 * either way. Everything after it declines, and declines as `cancelled` rather
 * than `failed`, because `StepOutcome.skipped` says so in as many words: a
 * stage that correctly refused to run is not a failure and must not be reported
 * to a clinician as one.
 *
 * @param chain - the requested chain.
 * @param index - the stage's position in {@link STAGE_CHAIN}.
 */
function terminalStatus(chain: Chain, index: number): JobStatus {
  if (index === 0 || !chain.verdictFails) return 'succeeded';
  return 'cancelled';
}

function iso(at: number): string {
  return new Date(at).toISOString();
}

/**
 * One job row as the API serves it.
 *
 * `AnalysisJob` in `@/lib/api/types` omits `attempts`, which the schema
 * declares and `list_jobs` sends. Dropping it here would be the mock deciding a
 * field the service returns does not exist.
 */
interface ServedJob extends AnalysisJob {
  attempts: number;
}

/**
 * The chain's rows as of now, oldest first.
 *
 * @param videoId - the recording.
 * @returns One row per stage, or an empty list where nothing has been
 *   requested — which is what `list_jobs` returns for a recording nobody has
 *   analysed, not a 404.
 */
export function jobsFor(videoId: string): ServedJob[] {
  const chain = chains.get(videoId);
  if (chain === undefined) return [];

  const now = Date.now();
  return STAGE_CHAIN.map((stage, index) => {
    const { startsAt, endsAt } = windowOf(chain, index);
    const started = now >= startsAt;
    const finished = now >= endsAt;
    const status: JobStatus = finished
      ? terminalStatus(chain, index)
      : started
        ? 'running'
        : 'queued';
    return {
      id: `${videoId}-${stage}`,
      video_id: videoId,
      stage,
      status,
      // Counted on the way in, as `start_job` counts it: an attempt that
      // vanished is the one worth seeing.
      attempts: started ? 1 : 0,
      queued_at: iso(chain.requestedAt),
      started_at: started ? iso(startsAt) : null,
      finished_at: finished ? iso(endsAt) : null,
      error: status === 'cancelled' ? BLOCKED_BY_QC : null,
    };
  });
}

/**
 * Whether a chain is still owed work for this recording.
 *
 * The condition `request_analysis` refuses on, and the whole of it: it counts
 * jobs that are `queued` or `running`, so a chain that has finished is no
 * obstacle to running another. A mock that remembered only that analysis had
 * once been asked for would refuse a clinician the re-analysis the service
 * accepts.
 *
 * @param videoId - the recording.
 */
export function analysisRunning(videoId: string): boolean {
  const chain = chains.get(videoId);
  if (chain === undefined) return false;
  return Date.now() < windowOf(chain, STAGE_CHAIN.length - 1).endsAt;
}

/**
 * Start the chain for one recording, replacing any that has finished.
 *
 * @param video - the recording, as the session listing serves it. Its status is
 *   what decides the verdict, so a recording already marked `qc_failed` fails
 *   again.
 */
export function startAnalysis(video: VideoSummary): void {
  chains.set(video.id, { requestedAt: Date.now(), verdictFails: video.status === 'qc_failed' });
}

/**
 * The recording as it reads while a chain is running against it.
 *
 * Applied wherever a video row is served, because `request_analysis` writes
 * `video.status` in the same transaction as the job rows: a listing that kept
 * saying `qc_pending` while four stages ran would leave the Recordings tab
 * looking untouched by the button the clinician had just pressed.
 *
 * The transitions are the worker's own. Quality control passing leaves the
 * recording `processing` — `qc.py` is explicit that marking it processed there
 * would tell a clinician the recording is done when no features exist — and
 * `detect.py` is what sets `processed`. Failing sets `qc_failed` and requests a
 * re-record.
 *
 * @param video - the stored row.
 * @returns The row to serve, unchanged where no chain touches this recording.
 */
export function analysedView(video: VideoSummary): VideoSummary {
  const chain = chains.get(video.id);
  if (chain === undefined) return video;

  const now = Date.now();
  // Nothing is rewritten until quality control has a verdict. A previous
  // result stands until this chain replaces it, exactly as `qc.py` deletes and
  // re-inserts the row inside its own transaction.
  if (now < windowOf(chain, 0).endsAt) return { ...video, status: 'processing' };
  if (chain.verdictFails) {
    return { ...video, status: 'qc_failed', rerecord_requested: true, qc_available: true };
  }
  const detected = now >= windowOf(chain, 1).endsAt;
  return { ...video, status: detected ? 'processed' : 'processing', qc_available: true };
}

/** What this process's chain knows about one recording's quality control. */
export interface QcVerdict {
  /** Whether the verdict refuses the recording. */
  fails: boolean;
  /** When quality control finished, or null while it is still running. */
  analysedAt: string | null;
}

/**
 * The verdict a chain reached, for a route that has to serve the result.
 *
 * Separate from {@link analysedView} because the served row cannot answer it:
 * while a chain runs, the row reads `processing`, and a recording that was
 * already refused must not read as passing for those three seconds.
 *
 * @param videoId - the recording.
 * @returns The outcome, or null where this process has analysed nothing — in
 *   which case the recording's own status is the only verdict there is.
 */
export function qcOutcomeOf(videoId: string): QcVerdict | null {
  const chain = chains.get(videoId);
  if (chain === undefined) return null;
  const { endsAt } = windowOf(chain, 0);
  return { fails: chain.verdictFails, analysedAt: Date.now() >= endsAt ? iso(endsAt) : null };
}

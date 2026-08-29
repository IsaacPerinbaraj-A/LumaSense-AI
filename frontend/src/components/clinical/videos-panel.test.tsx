/**
 * What the recordings panel concludes from a set of job rows.
 *
 * The invariant under test is the one a clinician acts on: a stage the pipeline
 * CANCELLED declined to run, and is not a failure. `waiting_for_other_activities`
 * is the common case — profiling waits until every activity in the session has
 * arrived — and a panel that reported it as a failure would send a clinician
 * chasing a family for a recording that already arrived. So `failed` and
 * `skipped` are pinned apart from every direction, and each skip reason is
 * pinned to its own sentence.
 *
 * WHAT THIS FILE CANNOT REACH, exactly as `camera-recorder.test.tsx` cannot:
 * there is no DOM in this workspace, so the decisions are exercised through the
 * functions the component calls, not through the component. That the panel
 * really renders the headline, really polls while a stage is queued and really
 * stops when none is, is still only guaranteed by reading `videos-panel.tsx`
 * and `queries.ts`.
 */
import { describe, expect, it } from 'vitest';

import {
  analysisChain,
  analysisHeadlineKey,
  analysisNextKey,
  qcCounts,
  stageNoteKey,
} from './videos-panel';
import { analysisInFlight } from '@/lib/api/queries';
import type { AnalysisJob, QcDimensionResult } from '@/lib/api/types';
import type { JobStage, JobStatus } from '@lumasense/shared';

/** One job row, as `GET /videos/{id}/jobs` returns it. */
function job(stage: JobStage, status: JobStatus, error: string | null = null): AnalysisJob {
  return {
    id: `job-${stage}`,
    video_id: 'video-1',
    stage,
    status,
    queued_at: '2026-01-01T10:00:00Z',
    started_at: status === 'queued' ? null : '2026-01-01T10:00:01Z',
    finished_at: status === 'queued' || status === 'running' ? null : '2026-01-01T10:00:09Z',
    error,
  };
}

/** The chain as it stands part way through, with detection being worked. */
const IN_FLIGHT: AnalysisJob[] = [
  job('qc', 'succeeded'),
  job('detect', 'running'),
  job('profile', 'queued'),
  job('report_refresh', 'queued'),
];

describe('the analysis chain', () => {
  it('names the stage being worked, not the first one still queued', () => {
    const chain = analysisChain(IN_FLIGHT);
    expect(chain.current?.stage).toBe('detect');
    expect(chain.running).toBe(true);
    expect(chain.settled).toBe(1);
    expect(chain.total).toBe(4);
    expect(analysisHeadlineKey(chain)).toBe('ui.videos.analysisNow');
    expect(analysisNextKey(chain)).toBe('ui.videos.nextRunning');
  });

  it('counts a cancelled stage as settled, because it will not start', () => {
    // The distinction the poll depends on: `cancelled` is terminal, so a chain
    // ending in one must stop being asked for.
    const chain = analysisChain([
      job('qc', 'succeeded'),
      job('detect', 'succeeded'),
      job('profile', 'cancelled', 'waiting_for_other_activities'),
      job('report_refresh', 'cancelled', 'earlier_stage_did_not_complete'),
    ]);
    expect(chain.settled).toBe(4);
    expect(chain.running).toBe(false);
    expect(analysisInFlight(chain.jobs)).toBe(false);
  });

  it('keeps a stage that declined to run out of the failures', () => {
    const chain = analysisChain([
      job('qc', 'succeeded'),
      job('detect', 'succeeded'),
      job('profile', 'cancelled', 'waiting_for_other_activities'),
      job('report_refresh', 'cancelled', 'earlier_stage_did_not_complete'),
    ]);
    expect(chain.failed).toBeNull();
    expect(chain.skipped).toHaveLength(2);
    expect(analysisHeadlineKey(chain)).toBe('ui.videos.analysisIncomplete');
    // Not `nextFailed`, and not `nextRerecord`: there is nothing for the
    // clinician to do, and saying otherwise costs a family a re-recording.
    expect(analysisNextKey(chain)).toBe('ui.videos.nextWaiting');
  });

  it('asks for a new recording when quality control blocked the chain', () => {
    const chain = analysisChain([
      job('qc', 'succeeded'),
      job('detect', 'cancelled', 'quality_control_failed'),
      job('profile', 'cancelled', 'earlier_stage_did_not_complete'),
      job('report_refresh', 'cancelled', 'earlier_stage_did_not_complete'),
    ]);
    expect(analysisNextKey(chain)).toBe('ui.videos.nextRerecord');
  });

  it('reports a real failure as one, and names the stage that stopped', () => {
    const chain = analysisChain([
      job('qc', 'succeeded'),
      job('detect', 'failed', 'model_load_error'),
      job('profile', 'cancelled', 'earlier_stage_did_not_complete'),
      job('report_refresh', 'cancelled', 'earlier_stage_did_not_complete'),
    ]);
    expect(chain.failed?.stage).toBe('detect');
    expect(analysisHeadlineKey(chain)).toBe('ui.videos.analysisStopped');
    // A failure outranks the skips it caused: retrying is the action, and the
    // cancelled stages downstream are its consequence, not a second problem.
    expect(analysisNextKey(chain)).toBe('ui.videos.nextFailed');
  });

  it('says the whole chain finished only when nothing declined or failed', () => {
    const chain = analysisChain([
      job('qc', 'succeeded'),
      job('detect', 'succeeded'),
      job('profile', 'succeeded'),
      job('report_refresh', 'succeeded'),
    ]);
    expect(analysisHeadlineKey(chain)).toBe('ui.videos.analysisDone');
    expect(analysisNextKey(chain)).toBe('ui.videos.nextDone');
    expect(chain.qcSucceeded).toBe(true);
  });

  it('has nothing to say about a recording nobody analysed', () => {
    const chain = analysisChain([]);
    expect(chain.total).toBe(0);
    expect(chain.running).toBe(false);
    expect(chain.qcSucceeded).toBe(false);
  });

  it('knows quality control has not produced a result while it is still running', () => {
    expect(analysisChain([job('qc', 'running')]).qcSucceeded).toBe(false);
  });
});

describe('what a stage says about itself', () => {
  it('says nothing for a stage that is running or has succeeded', () => {
    expect(stageNoteKey(job('qc', 'queued'))).toBeNull();
    expect(stageNoteKey(job('qc', 'running'))).toBeNull();
    expect(stageNoteKey(job('qc', 'succeeded'))).toBeNull();
  });

  it('maps every reason the worker writes to its own sentence', () => {
    // These strings are the worker's, from `StepOutcome.skipped`. A reason that
    // stopped being mapped would silently fall back to the generic sentence.
    const mapped = {
      waiting_for_other_activities: 'ui.videos.stageSkippedWaiting',
      quality_control_failed: 'ui.videos.stageSkippedQcFailed',
      rerecord_requested: 'ui.videos.stageSkippedRerecord',
      earlier_stage_did_not_complete: 'ui.videos.stageSkippedEarlier',
      recording_session_missing: 'ui.videos.stageSkippedSessionMissing',
      no_report_requested: 'ui.videos.stageSkippedNoReport',
    };
    for (const [reason, key] of Object.entries(mapped)) {
      expect(stageNoteKey(job('profile', 'cancelled', reason))).toBe(key);
    }
  });

  it('shows an unrecognised reason rather than swallowing it', () => {
    // `report.py` can cancel with an arbitrary string. It is the code an
    // operator is told to look for, so it reaches the screen either way.
    expect(stageNoteKey(job('report_refresh', 'cancelled', 'renderer_unavailable'))).toBe(
      'ui.videos.stageSkippedOther',
    );
    expect(stageNoteKey(job('report_refresh', 'cancelled'))).toBe('ui.videos.stageSkippedUnstated');
  });

  it('distinguishes a failure with a reason from one without', () => {
    expect(stageNoteKey(job('detect', 'failed', 'gpu_unavailable'))).toBe('ui.videos.stageFailed');
    expect(stageNoteKey(job('detect', 'failed'))).toBe('ui.videos.stageFailedUnstated');
  });
});

describe('the quality control tally', () => {
  it('counts every outcome, including the ones that did not apply', () => {
    const dimensions: QcDimensionResult[] = [
      { dimension: 'lighting', outcome: 'pass', measured_value: 0.9, detail: null },
      { dimension: 'face_visible', outcome: 'fail', measured_value: 0.1, detail: 'too dark' },
      { dimension: 'background_noise', outcome: 'warn', measured_value: 0.4, detail: null },
      { dimension: 'hands_visible', outcome: 'not_applicable', measured_value: null, detail: null },
    ];
    expect(qcCounts(dimensions)).toEqual({ pass: 1, warn: 1, fail: 1, not_applicable: 1 });
  });

  it('reports zeroes rather than absent keys for an empty result', () => {
    expect(qcCounts([])).toEqual({ pass: 0, warn: 0, fail: 0, not_applicable: 0 });
  });
});

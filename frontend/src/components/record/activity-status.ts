/**
 * What "recorded" means on a parent's screen, decided in exactly one place.
 *
 * The session screen and the activity screen both have to answer it, and if they
 * ever answer differently a family is told an activity is done on one page and
 * outstanding on the next. Worse, the failure is asymmetric: telling a parent
 * they have finished when nothing was sent loses the recording session entirely.
 *
 * A reserved slot is not a recording. `create_upload` in
 * `backend/lumasense_api/api/routers/media.py` writes the video row and stamps
 * it `uploaded` **before** any bytes exist, so the row alone proves nothing. The
 * backend's own count in `/me/children` uses `size_bytes`, which `VideoSummary`
 * does not expose; the status moving off `uploaded` is the same event seen from
 * the outside — both upload paths set `QC_PENDING` in the moment the bytes land.
 */
import type { VideoSummary } from '@/lib/api/types';
import type { ActivityKey } from '@lumasense/shared';

/** How one activity stands, from the family's point of view. */
export type ActivityState = 'todo' | 'recorded' | 'again';

/**
 * Whether this row has footage behind it, rather than a reserved slot.
 *
 * @param video One recording row.
 * @returns True once bytes have landed.
 */
export function hasFootage(video: VideoSummary): boolean {
  return video.status !== 'uploaded';
}

/**
 * How one activity stands in a session.
 *
 * The newest recording decides, not any recording: after a clinician asks for an
 * activity again the flagged row keeps its flag forever, so reading the flag off
 * the whole set would leave the activity outstanding no matter how many times
 * the family sent a replacement.
 *
 * @param videos Every recording in the session.
 * @param activity Which activity to report on.
 * @returns Whether it is outstanding, done, or has been asked for again.
 */
export function activityState(
  videos: readonly VideoSummary[],
  activity: ActivityKey,
): ActivityState {
  const withFootage = videos.filter((video) => video.activity === activity && hasFootage(video));
  if (withFootage.length === 0) return 'todo';

  const newest = withFootage.reduce((latest, video) =>
    Date.parse(video.uploaded_at) > Date.parse(latest.uploaded_at) ? video : latest,
  );
  return newest.rerecord_requested ? 'again' : 'recorded';
}

/**
 * The newest recording for one activity, if the family has sent one.
 *
 * @param videos Every recording in the session.
 * @param activity Which activity to look for.
 * @returns The row whose status the parent should be shown, or null.
 */
export function newestRecording(
  videos: readonly VideoSummary[],
  activity: ActivityKey,
): VideoSummary | null {
  const withFootage = videos.filter((video) => video.activity === activity && hasFootage(video));
  if (withFootage.length === 0) return null;
  return withFootage.reduce((latest, video) =>
    Date.parse(video.uploaded_at) > Date.parse(latest.uploaded_at) ? video : latest,
  );
}

/**
 * How many distinct activities have footage in this session.
 *
 * Distinct, because a re-recorded activity is a second row for the same slot and
 * counting it twice would report six of five.
 *
 * @param videos Every recording in the session.
 * @returns The count of activities with at least one recording.
 */
export function recordedActivityCount(videos: readonly VideoSummary[]): number {
  return new Set(videos.filter(hasFootage).map((video) => video.activity)).size;
}

/**
 * Sessions a clinician has opened, and upload slots a family has reserved.
 *
 * One store that both handler modules read, for the reason `token-store.ts`
 * holds identity for both: `handlers.ts` imports `handlers-parent.ts` to
 * register the guardian routes ahead of the clinical ones, and
 * `handlers-parent.ts` imports `handlers-clinical.ts` so a family can see the
 * session their clinician just opened. Importing back to reach the other half
 * would close that cycle and leave `parentHandlers` uninitialised at the moment
 * `handlers.ts` spreads it. So the state moves here rather than the import.
 *
 * What the split cost while it lasted: reservations lived in
 * `handlers-parent.ts` and were merged into the guardian's view alone, so
 * footage a family had just sent was invisible on the clinical
 * `GET /participants/{code}/sessions` — the SLP's Recordings tab listed the
 * fixtures and nothing else, and a clinician had no way to reach a recording
 * that had plainly arrived. The real API has no seam here: `list_sessions` and
 * `create_upload` read and write one table. Any place this mock needs two
 * sources merged is a place it models something the server does not do, and it
 * must at least agree with itself about what exists.
 *
 * Everything here is mutable within a run and cleared by
 * {@link resetSessionStore}, which is the only place any of it is cleared. Two
 * resets that each cleared half is how a suite starts passing for the wrong
 * reason: whichever one a test file forgot, the other handler would keep
 * answering from state this one had already forgotten.
 */
import { analysedView, resetAnalysisStore } from './analysis-store';
import { PARTICIPANTS } from './fixtures/dataset';
import type { RecordingSession, VideoSummary } from '@/lib/api/types';

/** The default of `LUMASENSE_MAX_UPLOAD_BYTES`, 512 MiB. */
const MAX_UPLOAD_BYTES = 536_870_912;

/**
 * A slot reserved by `POST /sessions/:id/uploads`.
 *
 * `landed` is this store's `size_bytes`. It cannot be folded into the video —
 * `uploaded_at` is set the moment the row is reserved, so the shape the API
 * returns has no field that distinguishes an empty slot from a recording.
 */
export interface ReservedSlot {
  video: VideoSummary;
  landed: boolean;
  /**
   * Where the bytes are keyed.
   *
   * Reserved with the API's default extension, because at reservation nobody
   * knows what the client will send; rewritten from the media type when the
   * bytes arrive, as `upload_content` does. No response carries it, so
   * {@link mockObjectKey} is how the rest of the mock — and a test — sees it.
   */
  objectKey: string;
}

/**
 * Sessions `POST /participants/:code/sessions` has opened, keyed by code.
 *
 * A Map beside the fixtures rather than a push into them, for the reason the
 * enrolment handler gives: the seeded cohort has to read the same on the tenth
 * screenshot as on the first. But it does have to be read back — an opened
 * session that vanished from the next GET would leave the recording flow with
 * no session to reserve an upload against, and the screen that just said
 * "opened" would show nothing to record into.
 */
const openedSessions = new Map<string, RecordingSession[]>();

/** Reserved slots, keyed by video id, landed or not. */
const reservations = new Map<string, ReservedSlot>();

/**
 * `LUMASENSE_TUS_ENDPOINT`, unset by default.
 *
 * Mock mode is the single-machine deployment: no tusd sidecar, so a `tus`
 * request resolves to the direct route exactly as the API resolves it with the
 * setting empty. Mutable only so a test can stand in for a deployment that does
 * have one — otherwise every ticket comes back `direct` whatever the client
 * asked for, and a client that never asks for `direct` looks correct here.
 */
let tusEndpoint: string | null = null;

/**
 * The cap the 413 path is measured against.
 *
 * Mutable only so a test can lower it. Sending half a gigabyte through the
 * suite to prove a limit exists is not worth the runtime, and the rule under
 * test is the running total, not the number itself.
 */
let uploadCap = MAX_UPLOAD_BYTES;

/**
 * Clear everything a run has written, so one test's state cannot reach another.
 *
 * One function, not one per handler module. A session or a reservation that
 * survived into the next test would show up in its GET as footage nobody sent,
 * and the test that reads a participant's recordings would be reading the
 * previous test's writes.
 */
export function resetSessionStore(): void {
  openedSessions.clear();
  reservations.clear();
  rerecordRequests.clear();
  tusEndpoint = null;
  uploadCap = MAX_UPLOAD_BYTES;
  // Analysis is state about these same recordings, and it is cleared from here
  // for the reason the rest of this module exists: a chain that outlived the
  // recording it was running against would report a video the next test has
  // never heard of as `processing`.
  resetAnalysisStore();
}

// --- sessions ----------------------------------------------------------------

/**
 * Sessions opened during this run for one participant, newest first.
 *
 * @param code - the participant code, in any case.
 * @returns The sessions, newest first. Empty when none has been opened.
 */
export function openedSessionsFor(code: string): readonly RecordingSession[] {
  return openedSessions.get(code.toUpperCase()) ?? [];
}

/**
 * Record a session `create_session` has just opened.
 *
 * @param session - the created session, which names its own participant.
 */
export function rememberOpenedSession(session: RecordingSession): void {
  const code = session.participant_code.toUpperCase();
  openedSessions.set(code, [session, ...openedSessionsFor(code)]);
}

/**
 * Every session one child has: the fixtures, plus any opened in this run.
 *
 * Both halves of the mock answer from here, because both halves are standing in
 * for the one table `list_sessions` reads.
 *
 * @param code - the participant code, in any case.
 * @returns The sessions, newest opened first. Empty for a code the cohort does
 *   not contain, which is a 404 the caller decides the wording of.
 */
export function sessionsFor(code: string): readonly RecordingSession[] {
  const detail = PARTICIPANTS.get(code.toUpperCase());
  return [...openedSessionsFor(code), ...(detail?.sessions ?? [])];
}

/** Every recording session in the cohort, with the child it belongs to. */
export function allSessions(): { session: RecordingSession; participantCode: string }[] {
  return [...PARTICIPANTS.values()].flatMap((detail) => {
    const participantCode = detail.participant.participant_code;
    return sessionsFor(participantCode).map((session) => ({ session, participantCode }));
  });
}

// --- reservations ------------------------------------------------------------

/** Reservations made against one session, landed or not. */
export function reservationsIn(sessionId: string): readonly ReservedSlot[] {
  return [...reservations.values()].filter((slot) => slot.video.session_id === sessionId);
}

/**
 * Every video row the API would return for a session.
 *
 * Sorted by activity, as `list_sessions` sorts them, so the same recording is
 * in the same place on the clinical screen and the family's.
 *
 * Includes reservations that no bytes ever reached, because the server returns
 * them too — the row is created up front and nothing deletes it. That is
 * precisely why `/me/children` counts landed slots instead.
 *
 * @param session - the session, fixture or opened.
 * @returns Its fixture videos and its reservations, in one list.
 */
export function videosIn(session: RecordingSession): VideoSummary[] {
  return (
    [...session.videos, ...reservationsIn(session.id).map((slot) => slot.video)]
      // Through the analysis view before anything is served, so a recording being
      // analysed reads the same on the clinical screen and the family's. Applied
      // here rather than in each route for the reason the sessions themselves
      // moved into this module: two routes that each had to remember would
      // eventually disagree about what a video's status is.
      .map(analysedView)
      .map(withRerecordRequest)
      .sort((a, b) => a.activity.localeCompare(b.activity))
  );
}

/**
 * Re-record requests made during this run, by video id, with the reason.
 *
 * An overlay rather than a mutation of the fixtures, for the same reason opened
 * sessions are: the fixture rows are shared across every test in the process,
 * and one that wrote into them would leave the next test reading its marks.
 */
const rerecordRequests = new Map<string, string>();

/** Apply any re-record request made during this run to the row being served. */
function withRerecordRequest(video: VideoSummary): VideoSummary {
  const reason = rerecordRequests.get(video.id);
  if (reason === undefined) return video;
  return { ...video, rerecord_requested: true, rerecord_reason: reason };
}

/**
 * Ask for one recording to be made again.
 *
 * `request_rerecord` sets the flag on the row and returns the updated summary;
 * the mock previously answered 204 and wrote nothing, so a clinician asking a
 * family to record again changed nothing a family could see - the exact inverse
 * of an upload a clinician could not see.
 *
 * @param videoId - the recording to ask for again.
 * @param reason - what to do differently, which a parent reads.
 */
export function requestRerecord(videoId: string, reason: string): void {
  rerecordRequests.set(videoId, reason);
}

/**
 * One recording anywhere in the cohort, fixture or freshly uploaded.
 *
 * What `_load_video` does, and the routes keyed by video id alone need it: they
 * answer 404 for an id that names nothing, and the same 404 for one that is not
 * a video id at all, so a caller probing with nonsense learns nothing.
 *
 * @param videoId - the video's id.
 * @returns The row as it would be served, or undefined for an unknown id.
 */
export function findVideo(videoId: string): VideoSummary | undefined {
  return allSessions()
    .flatMap(({ session }) => videosIn(session))
    .find((video) => video.id === videoId);
}

/**
 * The slot reserved for a video, or undefined if none was.
 *
 * @param videoId - the video's id.
 */
export function reservationFor(videoId: string): ReservedSlot | undefined {
  return reservations.get(videoId);
}

/**
 * Book a slot for footage that has not been sent yet.
 *
 * @param video - the reserved row, exactly as the response carries it.
 * @param objectKey - the key reserved for the bytes, with the API's default
 *   extension until the media type says otherwise.
 */
export function reserveSlot(video: VideoSummary, objectKey: string): void {
  reservations.set(video.id, { video, landed: false, objectKey });
}

/**
 * Mark a slot filled, with the row and the key the arriving bytes produced.
 *
 * @param videoId - the reserved video's id.
 * @param video - the updated row.
 * @param objectKey - the key the bytes were actually stored under.
 */
export function recordArrival(videoId: string, video: VideoSummary, objectKey: string): void {
  reservations.set(videoId, { video, landed: true, objectKey });
}

/**
 * The key a recording landed under, or null if none has.
 *
 * The API exposes an object key only through a playback URL, which is signed
 * from it; `handlers.ts` builds that URL and needs this to get the suffix
 * right. A fixture recording has no key here — those arrived from the mobile
 * app before this process started.
 *
 * @param videoId - the video's id.
 * @returns The object key, or null.
 */
export function mockObjectKey(videoId: string): string | null {
  const slot = reservations.get(videoId);
  return slot?.landed === true ? slot.objectKey : null;
}

// --- upload configuration ----------------------------------------------------

/** The byte cap `PUT /uploads/:id/content` measures a body against. */
export function uploadCapBytes(): number {
  return uploadCap;
}

/**
 * Lower the upload cap for one test.
 *
 * @param bytes - the cap to apply until {@link resetSessionStore} runs.
 */
export function setMockUploadCap(bytes: number): void {
  uploadCap = bytes;
}

/** The configured tusd sidecar, or null for a deployment that runs none. */
export function mockTusEndpoint(): string | null {
  return tusEndpoint;
}

/**
 * Configure a tusd sidecar for one test.
 *
 * @param endpoint - the sidecar's absolute URL, or null for a deployment with
 *   none, until {@link resetSessionStore} runs.
 */
export function setMockTusEndpoint(endpoint: string | null): void {
  tusEndpoint = endpoint;
}

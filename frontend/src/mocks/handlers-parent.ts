/**
 * Mock handlers for the guardian surface: "my children", and somewhere to send
 * a recording.
 *
 * Split from `handlers.ts` and `handlers-clinical.ts` for the reason those two
 * were split from each other, and for one more: every route here is guarded
 * twice. The role guard answers "is this a guardian at all". The guardian link
 * answers "is this *their* child" — and only the second question matters here,
 * because every parent holds the same role. A mock that enforced only the first
 * would let a screen reaching another family's data pass review, since in mock
 * mode there is usually only one family on screen to notice.
 *
 * Three refusals are load-bearing and are reproduced exactly:
 *
 * **Another family's child is 404, never 403.** A 403 confirms the participant
 * exists, which is itself a disclosure to someone with no right to know.
 *
 * **A reserved slot is not a recording.** `POST /sessions/:id/uploads` creates
 * the row before any bytes move, so "has footage arrived" cannot be answered by
 * the row existing — nor by `uploaded_at`, which the API sets at reservation
 * time. This module tracks arrival separately, the way the server tracks
 * `size_bytes`, so a family is never told they have finished on the strength of
 * an upload that was started and abandoned.
 *
 * **A slot fills once.** A second `PUT` to the same video is 409 rather than a
 * silent overwrite, because the first recording is the one the clinic may
 * already have watched.
 *
 * Two answers that are not refusals are resolved the same way the API resolves
 * them, for the same reason — a mock looser than the route it stands in for is
 * a review that proves nothing:
 *
 * **The transport is the client's answer, not the server's.** `upload_mode`
 * comes from the requested transport and from whether a sidecar is configured,
 * exactly as in `create_upload`. A mock that always answered `direct` lets a
 * client that never asks for `direct` pass every test here and fail in Chennai.
 *
 * **A key names what is in it.** The object key is reserved with the API's
 * default extension, because at reservation no client has said what it will
 * send, and rewritten from the media type the bytes arrive as. WebM footage
 * stored under `.mp4` is a filename that lies to every player downstream.
 *
 * State is mutable within a session: bytes that land here change what
 * `/me/children` returns next. A mock that discarded the write would let a
 * recorder that never actually uploaded reach review looking like it worked.
 * `resetParentState()` puts it back between tests.
 */
import { ACTIVITY_KEYS } from '@lumasense/shared';
import { http, HttpResponse, type HttpHandler } from 'msw';

import { GUARDIAN_LINKS, PARTICIPANTS } from './fixtures/dataset';
import { openedSessionsFor } from './handlers-clinical';
import { currentUser } from './token-store';
import type { MockUser } from './token-store';
import type { ActivityKey } from '@lumasense/shared';
import type { LinkedChild, RecordingSession, UploadTicket, VideoSummary } from '@/lib/api/types';

const BASE = '*/api/v1';

/**
 * `RECORDING_ROLES` in `backend/lumasense_api/api/deps.py`.
 *
 * A guardian belongs here for the obvious reason; an SLP and an administrator
 * belong because footage is also captured in clinic. A researcher never does.
 */
const RECORDING_ROLES = new Set(['slp', 'admin', 'parent']);

/**
 * `DIRECT_UPLOAD_CONTENT_TYPES`: MP4 from the mobile app, WebM from a browser's
 * `MediaRecorder`. Anything else is a client bug or an attempt to park
 * something that is not a recording in a bucket nobody inspects.
 *
 * The value is the extension the recording is keyed under. A WebM file stored
 * as `.mp4` is a name that lies about its contents, and everything downstream —
 * a player, `ffprobe`, a clinician's download — reads the extension first.
 */
const UPLOAD_CONTENT_TYPES = new Map([
  ['video/mp4', 'mp4'],
  ['video/webm', 'webm'],
]);

/** The default of `LUMASENSE_MAX_UPLOAD_BYTES`, 512 MiB. */
const MAX_UPLOAD_BYTES = 536_870_912;

/**
 * The largest frame dimension the API accepts.
 *
 * Not arbitrary: `Video.resolution` is a 16-character column, and an unbounded
 * integer produces a string that overflows it and surfaces as a 500 rather than
 * as the refusal it should be.
 */
const MAX_FRAME_DIMENSION = 100_000;

/** `UPLOAD_URL_TTL`, six hours. */
const UPLOAD_TICKET_TTL_MS = 6 * 60 * 60 * 1000;

// --- mutable session state ---------------------------------------------------

/**
 * A slot reserved by `POST /sessions/:id/uploads`.
 *
 * `landed` is this module's `size_bytes`. It cannot be folded into the video —
 * `uploaded_at` is set the moment the row is reserved, so the shape the API
 * returns has no field that distinguishes an empty slot from a recording.
 */
interface ReservedSlot {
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

/** Reset mutable state between tests, so one test's uploads cannot reach another. */
export function resetParentState(): void {
  reservations.clear();
  uploadCap = MAX_UPLOAD_BYTES;
  tusEndpoint = null;
}

/**
 * Lower the upload cap for one test.
 *
 * @param bytes - the cap to apply until {@link resetParentState} runs.
 */
export function setMockUploadCap(bytes: number): void {
  uploadCap = bytes;
}

/**
 * Configure a tusd sidecar for one test.
 *
 * @param endpoint - the sidecar's absolute URL, or null for a deployment with
 *   none, until {@link resetParentState} runs.
 */
export function setMockTusEndpoint(endpoint: string | null): void {
  tusEndpoint = endpoint;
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

// --- shared helpers ----------------------------------------------------------

function unauthorised(): HttpResponse {
  return HttpResponse.json({ detail: 'not_authenticated' }, { status: 401 });
}

function forbidden(): HttpResponse {
  return HttpResponse.json({ detail: 'forbidden' }, { status: 403 });
}

/** The API's error envelope: a status and a machine-readable code, never prose. */
function refuse(status: number, detail: string): HttpResponse {
  return HttpResponse.json({ detail }, { status });
}

/**
 * Whether this caller may reach this child.
 *
 * Mirrors `assert_may_reach_participant`. Staff are unscoped by design — an
 * SLP's caseload is a clinical matter managed at NIEPMD, not something this
 * system partitions — and a parent is scoped to the children they are recorded
 * as guardian of. The caller chooses which 404 code to answer with, because the
 * right code differs by route; the status never does.
 */
function mayReach(user: MockUser, participantCode: string): boolean {
  if (user.role !== 'parent') return true;
  return GUARDIAN_LINKS.some(
    (link) => link.user_id === user.id && link.participant_code === participantCode,
  );
}

/**
 * Every session one child has: the fixtures, plus any a clinician has opened in
 * this process.
 *
 * A family must see the session their clinician just opened — that is the entire
 * point of opening one. Reading only the fixtures left the two halves of this
 * mock disagreeing about what exists: `POST /participants/{code}/sessions`
 * created a session the SLP screen listed, and an upload reserved against it
 * answered 404 because this file had never heard of it. The real API has no such
 * split; `list_sessions` and `create_session` query one table.
 */
function sessionsFor(code: string): readonly RecordingSession[] {
  const detail = PARTICIPANTS.get(code.toUpperCase());
  return [...openedSessionsFor(code), ...(detail?.sessions ?? [])];
}

/** Every recording session in the cohort, with the child it belongs to. */
function allSessions(): { session: RecordingSession; participantCode: string }[] {
  return [...PARTICIPANTS.values()].flatMap((detail) => {
    const participantCode = detail.participant.participant_code;
    return sessionsFor(participantCode).map((session) => ({ session, participantCode }));
  });
}

/**
 * The child's most recent session.
 *
 * The API breaks a same-day tie on `created_at`. The fixtures have no such
 * column, so the id stands in: it is derived from the participant code and is
 * stable between runs, which is what the tie-break is for.
 */
function latestSession(sessions: readonly RecordingSession[]): RecordingSession | null {
  const ordered = [...sessions].sort((a, b) =>
    a.session_date === b.session_date
      ? a.id.localeCompare(b.id)
      : a.session_date.localeCompare(b.session_date),
  );
  return ordered.at(-1) ?? null;
}

/** Reservations made against one session, landed or not. */
function reservedIn(sessionId: string): ReservedSlot[] {
  return [...reservations.values()].filter((slot) => slot.video.session_id === sessionId);
}

/**
 * Every video row the API would return for a session.
 *
 * Includes reservations that no bytes ever reached, because the server returns
 * them too — the row is created up front and nothing deletes it. That is
 * precisely why `/me/children` counts differently, below.
 */
function videosIn(session: RecordingSession): VideoSummary[] {
  return [...session.videos, ...reservedIn(session.id).map((slot) => slot.video)].sort((a, b) =>
    a.activity.localeCompare(b.activity),
  );
}

/**
 * Which activities in a session footage has actually reached.
 *
 * Distinct activities, because a re-record is a second row for the same slot
 * and must not count twice. A fixture video is footage that arrived; a
 * reservation counts only once its bytes land.
 */
function recordedActivities(session: RecordingSession): Set<ActivityKey> {
  const recorded = new Set<ActivityKey>(session.videos.map((video) => video.activity));
  for (const slot of reservedIn(session.id)) {
    if (slot.landed) recorded.add(slot.video.activity);
  }
  return recorded;
}

function isActivityKey(value: string): value is ActivityKey {
  return (ACTIVITY_KEYS as readonly string[]).includes(value);
}

/**
 * `object_key()`: keyed by participant **code**, never by name.
 *
 * @param participantCode - the participant code.
 * @param timepoint - baseline, m6 or m12.
 * @param activity - the activity tag, a1-a5.
 * @param videoId - the video's id, so re-records do not overwrite each other.
 * @param extension - what the file is, defaulting as the API defaults it: a
 *   slot is reserved before any client has said what it will send.
 */
function objectKey(
  participantCode: string,
  timepoint: string,
  activity: string,
  videoId: string,
  extension = 'mp4',
): string {
  return `videos/${participantCode}/${timepoint}/${activity}/${videoId}.${extension}`;
}

/** What the browser measured about the recording it is sending. */
interface Measurements {
  durationS: number;
  width: number;
  height: number;
  /** Null when the client sent none. Never a stand-in number. */
  fps: number | null;
}

/**
 * Read the client-measured query parameters.
 *
 * Returns null where FastAPI would have raised before the handler ran: every
 * required value is `gt=0`, and the frame dimensions are bounded so the
 * resolution string still fits its column.
 *
 * `fps` is optional. A browser that cannot read a frame rate off its own
 * `MediaRecorder` sends none, and the row keeps the null: a frame rate nobody
 * measured, written into the clinical record as one the device reported, is the
 * same failure as calling an unrated domain masked. A value that *is* sent and
 * cannot be true is still refused.
 */
function readMeasurements(params: URLSearchParams): Measurements | null {
  const durationS = Number(params.get('duration_s'));
  const width = Number(params.get('width'));
  const height = Number(params.get('height'));

  if ([durationS, width, height].some((value) => !Number.isFinite(value) || value <= 0)) {
    return null;
  }
  if (!Number.isInteger(width) || !Number.isInteger(height)) return null;
  if (width > MAX_FRAME_DIMENSION || height > MAX_FRAME_DIMENSION) return null;

  const rawFps = params.get('fps');
  let fps: number | null = null;
  if (rawFps !== null) {
    fps = Number(rawFps);
    if (!Number.isFinite(fps) || fps <= 0) return null;
  }
  return { durationS, width, height, fps };
}

/**
 * Count the bytes that actually arrived.
 *
 * From the body, never from `Content-Length`: a header the client wrote is not
 * evidence of what it sent, and the server does not trust it either. The one
 * difference is that the server abandons the stream the moment the running
 * total passes the cap, so a caller cannot spend disk it has already been
 * denied. Nothing here writes to disk, and abandoning a partly-read request
 * body leaves the client waiting for a response that never comes — so this
 * drains and answers on the total.
 *
 * @returns the byte count.
 */
async function measureBody(request: Request): Promise<number> {
  const body = request.body;
  if (body === null) return 0;

  const reader = body.getReader();
  let size = 0;
  for (;;) {
    const chunk = await reader.read();
    if (chunk.done) break;
    size += chunk.value.byteLength;
  }
  return size;
}

/** A reserved slot or an existing recording, with everything the guards need. */
interface UploadTarget {
  video: VideoSummary;
  participantCode: string;
  /** The session's timepoint, which the object key is built from. */
  timepoint: string;
  /** The reservation this came from, or null for footage already in the fixtures. */
  slot: ReservedSlot | null;
}

function findUploadTarget(videoId: string): UploadTarget | null {
  const reserved = reservations.get(videoId);
  if (reserved !== undefined) {
    const owner = allSessions().find((entry) => entry.session.id === reserved.video.session_id);
    if (owner === undefined) return null;
    return {
      video: reserved.video,
      participantCode: owner.participantCode,
      timepoint: owner.session.timepoint,
      slot: reserved,
    };
  }

  for (const { session, participantCode } of allSessions()) {
    const video = session.videos.find((candidate) => candidate.id === videoId);
    if (video !== undefined) {
      return { video, participantCode, timepoint: session.timepoint, slot: null };
    }
  }
  return null;
}

// --- handlers ----------------------------------------------------------------

export const parentHandlers: readonly HttpHandler[] = [
  http.get(`${BASE}/me/children`, ({ request }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    // `ParentDep`, not `RecordingDep`: an administrator is a guardian of
    // nobody, and answering them with an empty list would read as a bug rather
    // than as a question they should not be asking.
    if (user.role !== 'parent') return forbidden();

    const links = GUARDIAN_LINKS.filter((link) => link.user_id === user.id).sort((a, b) =>
      a.participant_code.localeCompare(b.participant_code),
    );

    // From the shared catalogue. The protocol is five activities today and the
    // number belongs to the clinical spec, so it is never written down here.
    const activitiesTotal = ACTIVITY_KEYS.length;

    const children: LinkedChild[] = [];
    for (const link of links) {
      const detail = PARTICIPANTS.get(link.participant_code);
      // A link naming a code the cohort does not contain is a fixture error,
      // not a state a family can be in.
      if (detail === undefined) continue;

      const sessions = sessionsFor(link.participant_code);
      const latest = latestSession(sessions);
      const recorded = latest === null ? 0 : recordedActivities(latest).size;
      // Across every session, not just the open one, and never cleared: nothing
      // in the API sets `rerecord_requested` back to false once a clinician has
      // asked for a recording again. Left as the API leaves it rather than
      // invented here.
      const rerecords = sessions.reduce(
        (count, session) => count + session.videos.filter((v) => v.rerecord_requested).length,
        0,
      );

      const withdrawn = detail.participant.status === 'withdrawn';
      // A withdrawn family must not be invited to record again, whatever the
      // session's own state says. The row stays visible; the invitation does
      // not.
      const open =
        !withdrawn && latest !== null && (recorded < activitiesTotal || rerecords > 0)
          ? latest
          : null;

      children.push({
        participant_code: link.participant_code,
        relationship_to_child: link.relationship_to_child,
        has_open_session: open !== null,
        open_session_id: open?.id ?? null,
        open_session_timepoint: open?.timepoint ?? null,
        activities_recorded: recorded,
        activities_total: activitiesTotal,
        rerecord_requested: rerecords,
        withdrawn,
      });
    }

    return HttpResponse.json(children);
  }),

  /**
   * A guardian's view of their own child's sessions.
   *
   * `handlers-clinical.ts` owns this route for staff and researchers and
   * refuses a parent, which the real API does not: `list_sessions` is guarded
   * by `SESSION_VIEW_ROLES` and scoped per child, because the app cannot show a
   * family what to record next without it. Returning nothing for any other
   * caller hands the request straight back to that handler, so this is a
   * narrowing addition rather than a second implementation.
   */
  http.get(`${BASE}/participants/:code/sessions`, ({ request, params }) => {
    const user = currentUser(request);
    if (user?.role !== 'parent') return undefined;

    const code = String(params['code']).toUpperCase();
    const detail = PARTICIPANTS.get(code);
    // Unknown and not-yours are answered identically, and both with 404. A 403
    // on the second would tell a stranger the child exists.
    if (detail === undefined || !mayReach(user, code)) {
      return refuse(404, 'participant_not_found');
    }

    // Newest first, as `list_sessions` orders them.
    const sessions = [...sessionsFor(code)]
      .sort((a, b) => b.session_date.localeCompare(a.session_date))
      .map((session) => ({ ...session, videos: videosIn(session) }));
    return HttpResponse.json(sessions);
  }),

  http.post(`${BASE}/sessions/:sessionId/uploads`, ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!RECORDING_ROLES.has(user.role)) return forbidden();

    // Query parameters, not body fields: `create_upload` declares them as such,
    // and FastAPI refuses a missing or unknown value before the handler runs.
    const query = new URL(request.url).searchParams;
    const activity = query.get('activity');
    if (activity === null || !isActivityKey(activity)) return refuse(422, 'activity_invalid');

    // Defaults to `tus`, which is what keeps the mobile app's existing request
    // answered the way it always was. A browser has no tus implementation and
    // has to say so — the server cannot read client capability off its own
    // configuration.
    const transport = query.get('transport') ?? 'tus';
    if (transport !== 'tus' && transport !== 'direct') return refuse(422, 'transport_invalid');

    const owner = allSessions().find((entry) => entry.session.id === String(params['sessionId']));
    if (owner === undefined) return refuse(404, 'session_not_found');

    // After the session is found, not before: an unknown session is a 404 for
    // everyone anyway, and the guardian check needs to know whose child it is.
    //
    // `session_not_found`, the code `create_upload` answers a guardian mismatch
    // with. `participant_not_found` is right where a path names a participant;
    // this one names a session, and telling a caller who probed a session id
    // that the *participant* was not found confirms the session exists and
    // belongs to another family. One code, either way.
    if (!mayReach(user, owner.participantCode)) return refuse(404, 'session_not_found');

    // Deliberately no withdrawal check. `create_upload` has none either — the
    // refusal lands when the bytes do, and adding one here would make the mock
    // stricter than the API it stands in for.
    const videoId = crypto.randomUUID();
    const video: VideoSummary = {
      id: videoId,
      session_id: owner.session.id,
      activity,
      status: 'uploaded',
      rerecord_requested: false,
      duration_s: null,
      resolution: null,
      fps: null,
      // Set now, exactly as the column's server default sets it: reserving a
      // slot stamps this long before any footage exists.
      uploaded_at: new Date().toISOString(),
      qc_available: false,
    };
    // Reserved with the API's default extension: no client has said yet what it
    // will send, and a WebM upload rewrites the key when it arrives.
    const reservedKey = objectKey(
      owner.participantCode,
      owner.session.timepoint,
      activity,
      videoId,
    );
    reservations.set(videoId, { video, landed: false, objectKey: reservedKey });

    // The rule `create_upload` applies, in the order it applies it. A sidecar
    // takes the bytes only when one is configured *and* the client said it
    // speaks tus; with no sidecar there is nowhere to point but here. The
    // direct path is relative to the API base — no scheme, no prefix — because
    // the same value has to work behind nginx, against the dev server and here.
    // The tus endpoint is absolute: it is a different service.
    const destination: Pick<UploadTicket, 'upload_endpoint' | 'upload_mode'> =
      transport === 'tus' && tusEndpoint !== null
        ? { upload_endpoint: tusEndpoint, upload_mode: 'tus' }
        : { upload_endpoint: `/uploads/${videoId}/content`, upload_mode: 'direct' };

    const ticket: UploadTicket = {
      video_id: videoId,
      activity,
      ...destination,
      upload_metadata: {
        video_id: videoId,
        object_key: reservedKey,
      },
      expires_at: new Date(Date.now() + UPLOAD_TICKET_TTL_MS).toISOString(),
    };
    return HttpResponse.json(ticket, { status: 201 });
  }),

  http.put(`${BASE}/uploads/:videoId/content`, async ({ request, params }) => {
    const user = currentUser(request);
    if (user === null) return unauthorised();
    if (!RECORDING_ROLES.has(user.role)) return forbidden();

    // Query validation before the handler body, because that is the order
    // FastAPI resolves in: dependencies, then parameters, then the route.
    const measurements = readMeasurements(new URL(request.url).searchParams);
    if (measurements === null) return refuse(422, 'invalid_measurements');

    // Cheapest check first, and it needs no lookup. It discloses nothing
    // either way: the answer is the same for a slot that exists and one that
    // does not.
    const mediaType = (request.headers.get('content-type') ?? '')
      .split(';', 1)[0]
      ?.trim()
      .toLowerCase();
    const extension = mediaType === undefined ? undefined : UPLOAD_CONTENT_TYPES.get(mediaType);
    if (extension === undefined) return refuse(415, 'unsupported_media_type');

    const target = findUploadTarget(String(params['videoId']));
    if (target === null) return refuse(404, 'video_not_found');

    // `participant_not_found` is the right code where a path names a
    // participant. This path names a video, and telling a caller who probed a
    // video id that the *participant* was not found would confirm the id
    // belongs to a real recording. One code, either way.
    if (!mayReach(user, target.participantCode)) return refuse(404, 'video_not_found');

    if (PARTICIPANTS.get(target.participantCode)?.participant.status === 'withdrawn') {
      return refuse(409, 'participant_withdrawn');
    }

    const slot = target.slot;
    // A fixture recording is footage that already arrived, and a reservation
    // whose bytes have landed is the same fact. Never a silent overwrite: the
    // first recording is the one the clinic may already have watched.
    if (slot === null || slot.landed) return refuse(409, 'video_already_uploaded');

    const size = await measureBody(request);
    if (size > uploadCap) return refuse(413, 'upload_too_large');
    if (size === 0) return refuse(400, 'empty_upload');

    slot.landed = true;
    // Rekeyed from what actually arrived, not from what was reserved: the slot
    // was booked before any client had said whether it would send MP4 or WebM.
    slot.objectKey = objectKey(
      target.participantCode,
      target.timepoint,
      slot.video.activity,
      slot.video.id,
      extension,
    );
    slot.video = {
      ...slot.video,
      status: 'qc_pending',
      // Client-measured, and recorded as such. The pipeline's quality control
      // is the authority on whether a recording is usable; these values only
      // let a clinician see what the phone thought it captured — and where the
      // client measured nothing, the column stays null rather than gaining a
      // number no device reported.
      duration_s: measurements.durationS,
      resolution: `${String(measurements.width)}x${String(measurements.height)}`,
      fps: measurements.fps,
      uploaded_at: new Date().toISOString(),
      // Nothing has run QC yet, and a dimension nobody measured must never
      // read as one that passed.
      qc_available: false,
    };
    return HttpResponse.json(slot.video);
  }),
];

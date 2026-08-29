/**
 * Typed data hooks.
 *
 * Every screen reads through this module rather than calling `apiRequest`
 * directly, so cache keys are declared once. A key spelled two ways is the
 * classic cause of a screen that shows a rating a clinician has already
 * changed — the write invalidates one key and the reader is subscribed to the
 * other.
 *
 * Keys are built by `keys`, never by hand.
 */
import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseMutationResult,
  type UseQueryResult,
} from '@tanstack/react-query';

import { ApiError, apiRequest, apiUpload, queryString, type UploadProgress } from './client';
import type {
  AnalysisAccepted,
  DomainRatingInput,
  FollowUpEntry,
  ParticipantCreate,
  ParticipantRatings,
  RatingsAtTimepoint,
  UserSummary,
} from './clinical-types';
import type {
  AnalysisJob,
  AuditLogEntry,
  DashboardSummary,
  LinkedChild,
  NotificationItem,
  Paginated,
  ParticipantDetail,
  ParticipantSummary,
  PasswordChange,
  PlaybackUrl,
  PredictionResult,
  ProfileResult,
  QcResult,
  RecordingSession,
  ReportSummary,
  RetentionJob,
  SessionCreate,
  UploadTicket,
  VideoSummary,
} from './types';
import type {
  ActivityKey,
  ParticipantGroupKey,
  ParticipantStatus,
  PredictionHorizon,
  TimepointKey,
} from '@lumasense/shared';

/** Every cache key in the app, in one place. */
export const keys = {
  dashboard: () => ['dashboard'] as const,
  participants: (filters: ParticipantFilters) => ['participants', filters] as const,
  participant: (code: string) => ['participant', code.toUpperCase()] as const,
  ratings: (code: string) => ['participant', code.toUpperCase(), 'ratings'] as const,
  followUps: (overdueOnly: boolean) => ['follow-ups', overdueOnly] as const,
  notifications: () => ['notifications'] as const,
  sessions: (code: string) => ['participant', code.toUpperCase(), 'sessions'] as const,
  myChildren: () => ['me', 'children'] as const,
  qc: (videoId: string) => ['video', videoId, 'qc'] as const,
  jobs: (videoId: string) => ['video', videoId, 'jobs'] as const,
  profile: (code: string) => ['participant', code.toUpperCase(), 'profile'] as const,
  prediction: (code: string, horizon: string) =>
    ['participant', code.toUpperCase(), 'prediction', horizon] as const,
  reports: (code: string | undefined) => ['reports', code ?? 'all'] as const,
  adminUsers: () => ['admin', 'users'] as const,
  auditLog: (action: string | undefined) => ['admin', 'audit', action ?? 'all'] as const,
  retention: () => ['admin', 'retention'] as const,
};

/**
 * Filters for the participants list.
 *
 * Each is explicitly `| undefined` because `exactOptionalPropertyTypes` is on:
 * clearing a filter passes `undefined`, which a bare `?:` would reject.
 */
export interface ParticipantFilters {
  search?: string | undefined;
  group?: ParticipantGroupKey | undefined;
  status?: ParticipantStatus | undefined;
  followup_due?: boolean | undefined;
  page?: number | undefined;
  page_size?: number | undefined;
}

// --- reads -------------------------------------------------------------------

export function useDashboard(): UseQueryResult<DashboardSummary> {
  return useQuery({
    queryKey: keys.dashboard(),
    queryFn: () => apiRequest<DashboardSummary>('/dashboard'),
  });
}

export function useParticipants(
  filters: ParticipantFilters,
): UseQueryResult<Paginated<ParticipantSummary>> {
  return useQuery({
    queryKey: keys.participants(filters),
    queryFn: () =>
      apiRequest<Paginated<ParticipantSummary>>(`/participants${queryString({ ...filters })}`),
    // Keeps the previous page on screen while the next one loads, so paging
    // does not flash an empty table.
    placeholderData: (previous) => previous,
  });
}

export function useParticipant(code: string): UseQueryResult<ParticipantDetail> {
  return useQuery({
    queryKey: keys.participant(code),
    queryFn: () => apiRequest<ParticipantDetail>(`/participants/${code}`),
    enabled: code !== '',
  });
}

export function useRatings(code: string): UseQueryResult<ParticipantRatings> {
  return useQuery({
    queryKey: keys.ratings(code),
    queryFn: () => apiRequest<ParticipantRatings>(`/participants/${code}/ratings`),
    enabled: code !== '',
  });
}

export function useFollowUps(overdueOnly = false): UseQueryResult<Paginated<FollowUpEntry>> {
  return useQuery({
    queryKey: keys.followUps(overdueOnly),
    queryFn: () =>
      apiRequest<Paginated<FollowUpEntry>>(
        `/follow-ups${queryString({ overdue_only: overdueOnly, page_size: 100 })}`,
      ),
  });
}

export function useNotifications(): UseQueryResult<Paginated<NotificationItem>> {
  return useQuery({
    queryKey: keys.notifications(),
    queryFn: () => apiRequest<Paginated<NotificationItem>>('/notifications'),
  });
}

// --- writes ------------------------------------------------------------------

/**
 * Record domain ratings for one timepoint.
 *
 * Invalidates the participant as well as the ratings: a rating changes
 * `baseline_complete` on the summary, and a stale summary beside a fresh table
 * is worse than both being stale.
 */
export function useSubmitRatings(
  code: string,
  timepoint: TimepointKey,
): UseMutationResult<RatingsAtTimepoint, Error, DomainRatingInput[]> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (ratings: DomainRatingInput[]) =>
      apiRequest<RatingsAtTimepoint>(`/participants/${code}/ratings/${timepoint}`, {
        method: 'PUT',
        body: { ratings },
      }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: keys.ratings(code) });
      void client.invalidateQueries({ queryKey: keys.participant(code) });
      void client.invalidateQueries({ queryKey: keys.dashboard() });
    },
  });
}

/**
 * Record the overall communication level.
 *
 * A separate mutation from the domain ratings, mirroring the API: the level is
 * not derived from the six domains and must not travel with them, or the UI
 * would imply it was.
 */
export function useSubmitOverallLevel(
  code: string,
  timepoint: TimepointKey,
): UseMutationResult<unknown, Error, { level: number; rationale: string | null }> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { level: number; rationale: string | null }) =>
      apiRequest(`/participants/${code}/overall-level/${timepoint}`, {
        method: 'PUT',
        body,
      }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: keys.ratings(code) });
    },
  });
}

export function useCreateParticipant(): UseMutationResult<
  ParticipantDetail,
  Error,
  ParticipantCreate
> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: ParticipantCreate) =>
      apiRequest<ParticipantDetail>('/participants', { method: 'POST', body }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['participants'] });
      void client.invalidateQueries({ queryKey: keys.dashboard() });
    },
  });
}

export function useWithdrawParticipant(
  code: string,
): UseMutationResult<ParticipantDetail, Error, string> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (reason: string) =>
      apiRequest<ParticipantDetail>(`/participants/${code}/withdraw`, {
        method: 'POST',
        body: { reason },
      }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: keys.participant(code) });
      void client.invalidateQueries({ queryKey: ['participants'] });
      void client.invalidateQueries({ queryKey: keys.dashboard() });
    },
  });
}

export function useCompleteFollowUp(): UseMutationResult<
  FollowUpEntry,
  Error,
  { code: string; timepoint: TimepointKey }
> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ code, timepoint }: { code: string; timepoint: TimepointKey }) =>
      apiRequest<FollowUpEntry>(`/participants/${code}/follow-ups/${timepoint}/complete`, {
        method: 'POST',
        body: {},
      }),
    onSuccess: (_data, { code }) => {
      void client.invalidateQueries({ queryKey: ['follow-ups'] });
      void client.invalidateQueries({ queryKey: keys.participant(code) });
      void client.invalidateQueries({ queryKey: keys.dashboard() });
    },
  });
}

// --- media -------------------------------------------------------------------

export function useSessions(code: string): UseQueryResult<RecordingSession[]> {
  return useQuery({
    queryKey: keys.sessions(code),
    queryFn: () => apiRequest<RecordingSession[]>(`/participants/${code}/sessions`),
    enabled: code !== '',
  });
}

/**
 * Open a recording session for a participant.
 *
 * Clinical staff only, matching the route: the timepoint places the recording
 * in the study, so a family may add footage to a session but may not decide
 * which visit it counts as. A parent calling this gets 403, and that is the
 * design rather than a gap in it.
 *
 * Invalidates three keys because one session changes three things a user can
 * see at once: the recordings list gains it, the participant summary counts it
 * in `last_session_at`, and the dashboard counts it among the work outstanding.
 * A stale one beside a fresh one is worse than both being stale — it reads as
 * a session that half-arrived.
 */
export function useCreateSession(
  code: string,
): UseMutationResult<RecordingSession, Error, SessionCreate> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: SessionCreate) =>
      apiRequest<RecordingSession>(`/participants/${code}/sessions`, { method: 'POST', body }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: keys.sessions(code) });
      void client.invalidateQueries({ queryKey: keys.participant(code) });
      void client.invalidateQueries({ queryKey: keys.dashboard() });
    },
  });
}

export function useQcResult(videoId: string | null): UseQueryResult<QcResult> {
  return useQuery({
    queryKey: keys.qc(videoId ?? ''),
    queryFn: () => apiRequest<QcResult>(`/videos/${videoId ?? ''}/qc`),
    enabled: videoId !== null,
    // A 409 means quality control has not run yet, which is a state rather than
    // a failure. Retrying it just delays showing the truth.
    retry: false,
  });
}

/**
 * How often an unfinished analysis chain is re-read, in milliseconds.
 *
 * Short enough that a clinician watching the screen sees each stage pass rather
 * than two of them at once, long enough that four job rows are not the busiest
 * thing on the network. Real stages take minutes; the mock runs one every few
 * seconds so a demonstration finishes, and this has to be legible at both
 * paces.
 */
export const ANALYSIS_POLL_MS = 2000;

/**
 * Whether any stage of a chain could still change.
 *
 * `queued` and `running` are the only non-terminal statuses the API defines.
 * `succeeded`, `failed` and `cancelled` are all final — and `cancelled` is a
 * stage that correctly declined to run, not one that might yet start, which is
 * why it counts as settled here.
 */
export function analysisInFlight(jobs: readonly AnalysisJob[]): boolean {
  return jobs.some((job) => job.status === 'queued' || job.status === 'running');
}

/**
 * The processing history for one recording.
 *
 * Polls while a stage is still queued or running, and stops the moment none is.
 * The stopping condition is the point: a finished chain cannot change again, so
 * a participant workspace left open on a clinical PC would otherwise ask for
 * the same four rows every three seconds until the browser was closed.
 * Background refetching is left at its default of off as well, so a tab nobody
 * is looking at asks for nothing.
 */
export function useJobs(videoId: string | null): UseQueryResult<AnalysisJob[]> {
  return useQuery({
    queryKey: keys.jobs(videoId ?? ''),
    queryFn: () => apiRequest<AnalysisJob[]>(`/videos/${videoId ?? ''}/jobs`),
    enabled: videoId !== null,
    refetchInterval: (query) =>
      analysisInFlight(query.state.data ?? []) ? ANALYSIS_POLL_MS : false,
  });
}

/**
 * Request a playback URL.
 *
 * A mutation rather than a query, because it is one: it mints a short-lived
 * credential and writes an audit entry. Caching it would keep a URL alive past
 * its expiry and lose the record of who watched what.
 */
export function useRequestPlayback(): UseMutationResult<PlaybackUrl, Error, string> {
  return useMutation({
    mutationFn: (videoId: string) =>
      apiRequest<PlaybackUrl>(`/videos/${videoId}/playback-url`, { method: 'POST', body: {} }),
  });
}

export function useRequestAnalysis(): UseMutationResult<AnalysisAccepted, Error, string> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (videoId: string) =>
      apiRequest<AnalysisAccepted>(`/videos/${videoId}/analyse`, { method: 'POST', body: {} }),
    onSuccess: (_data, videoId) => {
      void client.invalidateQueries({ queryKey: keys.jobs(videoId) });
      void client.invalidateQueries({ queryKey: ['participant'] });
    },
  });
}

export function useRequestRerecord(): UseMutationResult<
  unknown,
  Error,
  { videoId: string; reason: string }
> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ videoId, reason }: { videoId: string; reason: string }) =>
      apiRequest(`/videos/${videoId}/rerecord`, { method: 'POST', body: { reason } }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['participant'] });
      void client.invalidateQueries({ queryKey: keys.dashboard() });
    },
  });
}

// --- parent recording --------------------------------------------------------

/**
 * The children a guardian is linked to.
 *
 * `/me/children`, not `/participants`: the staff list is guarded by the clinical
 * roles and a parent gets 403 from it. This route exists so there is no ambiguity
 * about what "my children" means, and it returns the thin {@link LinkedChild}
 * shape rather than anything a parent may not read.
 */
export function useMyChildren(): UseQueryResult<LinkedChild[]> {
  return useQuery({
    queryKey: keys.myChildren(),
    queryFn: () => apiRequest<LinkedChild[]>('/me/children'),
  });
}

/**
 * Reserve a slot for one activity recording.
 *
 * A mutation rather than a query, because it writes: it creates the video row
 * and reserves the object key before any bytes move. Caching it would hand two
 * recordings the same destination, and the second would be refused as already
 * uploaded.
 *
 * Always asks for `transport=direct`. This build has no tus client, and the
 * server cannot infer that from its own configuration — a deployment that runs
 * the resumable sidecar for the mobile app would otherwise hand a browser an
 * endpoint it cannot talk to. Client capability is the client's to declare. The
 * mobile app omits the parameter and keeps the resumable path.
 */
export function useCreateUploadTicket(): UseMutationResult<
  UploadTicket,
  Error,
  { sessionId: string; activity: ActivityKey }
> {
  return useMutation({
    mutationFn: ({ sessionId, activity }: { sessionId: string; activity: ActivityKey }) =>
      apiRequest<UploadTicket>(
        `/sessions/${sessionId}/uploads${queryString({ activity, transport: 'direct' })}`,
        { method: 'POST', body: {} },
      ),
  });
}

/**
 * What the browser measured about the recording it is about to send.
 *
 * Client-measured and therefore advisory. The pipeline's quality control is the
 * authority on whether a recording is usable; these values only let a clinician
 * see the shape of a file without opening it.
 */
export interface RecordingMeasurements {
  duration_s: number;
  width: number;
  height: number;
  /**
   * Frames per second, or null where the browser would not report one.
   *
   * Nullable rather than defaulted: a device that keeps no frame count has not
   * recorded at some fallback rate, it has recorded at a rate nobody knows.
   * Substituting the target rate would write a number into the clinical record
   * that was never measured, which is the same mistake as calling a check that
   * did not run a check that passed.
   */
  fps: number | null;
}

export interface UploadRecordingInput {
  /** Whose sessions to refresh once the bytes have landed. */
  participantCode: string;
  ticket: UploadTicket;
  blob: Blob;
  /** `video/webm` from MediaRecorder, `video/mp4` where the browser offers it. */
  contentType: string;
  measurements: RecordingMeasurements;
  onProgress?: ((progress: UploadProgress) => void) | undefined;
  signal?: AbortSignal | undefined;
}

/**
 * Send one recording's bytes.
 *
 * A mutation for the obvious reason and one less obvious one: it is the only
 * call in the app that can take minutes, so it needs `isPending` and a
 * cancellation path rather than a cache entry.
 *
 * Invalidates the child list as well as the sessions — `activities_recorded`
 * lives on {@link LinkedChild}, and a list still showing "2 of 5" after the
 * third upload reads to a parent as an upload that did not arrive.
 */
export function useUploadRecording(): UseMutationResult<VideoSummary, Error, UploadRecordingInput> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({
      ticket,
      blob,
      contentType,
      measurements,
      onProgress,
      signal,
    }: UploadRecordingInput) => {
      // The ticket names the transport as well as the destination. `tus` means a
      // resumable sidecar the browser build does not speak; sending 90 MB to it
      // as a plain PUT would fail late, after the parent has watched a progress
      // bar fill. Refuse immediately instead.
      if (ticket.upload_mode !== 'direct') {
        throw new ApiError(501, 'upload_mode_unsupported', 'upload_mode_unsupported');
      }
      // An unmeasured frame rate is left out of the request entirely. `fps` is
      // optional on the API for exactly this case, and `queryString` drops an
      // `undefined`; sending `null` or `0` instead would stringify to a value a
      // clinician reads off the video row as a frame rate that was measured.
      const { fps, ...frame } = measurements;
      return apiUpload<VideoSummary>(
        `${ticket.upload_endpoint}${queryString({ ...frame, fps: fps ?? undefined })}`,
        blob,
        { method: 'PUT', contentType, onProgress, signal },
      );
    },
    onSuccess: (_data, { participantCode }) => {
      void client.invalidateQueries({ queryKey: keys.myChildren() });
      void client.invalidateQueries({ queryKey: keys.sessions(participantCode) });
    },
  });
}

// --- model results -----------------------------------------------------------

export function useProfile(code: string): UseQueryResult<ProfileResult> {
  return useQuery({
    queryKey: keys.profile(code),
    queryFn: () => apiRequest<ProfileResult>(`/results/profile/${code}`),
    enabled: code !== '',
    retry: false,
  });
}

export function usePrediction(
  code: string,
  horizon: PredictionHorizon,
): UseQueryResult<PredictionResult> {
  return useQuery({
    queryKey: keys.prediction(code, horizon),
    queryFn: () =>
      apiRequest<PredictionResult>(`/results/prediction/${code}${queryString({ horizon })}`),
    enabled: code !== '',
    retry: false,
  });
}

export function useReports(participantCode?: string): UseQueryResult<Paginated<ReportSummary>> {
  return useQuery({
    queryKey: keys.reports(participantCode),
    queryFn: () =>
      apiRequest<Paginated<ReportSummary>>(
        `/reports${queryString({ participant_code: participantCode })}`,
      ),
  });
}

export function useRequestReport(): UseMutationResult<
  ReportSummary,
  Error,
  { participant_code: string; locale: string }
> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { participant_code: string; locale: string }) =>
      apiRequest<ReportSummary>('/reports', { method: 'POST', body }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['reports'] });
    },
  });
}

// --- notifications -----------------------------------------------------------

export function useMarkNotificationRead(): UseMutationResult<unknown, Error, string> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/notifications/${id}/read`, { method: 'POST', body: {} }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: keys.notifications() });
    },
  });
}

export function useMarkAllNotificationsRead(): UseMutationResult<unknown, Error, void> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => apiRequest('/notifications/read-all', { method: 'POST', body: {} }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: keys.notifications() });
    },
  });
}

// --- account -----------------------------------------------------------------

/**
 * Change the signed-in user's own password.
 *
 * `/auth/password` rather than `/admin/users/{id}`: this is the one thing about
 * an account its owner may change without an administrator, and it is guarded
 * by the current password rather than by role. A parent settings screen that
 * reached for the admin route would get 403 for every caller who is not staff.
 *
 * Nothing is invalidated, and there is nothing to invalidate: no query returns
 * a password or anything derived from one, and the route leaves the access
 * token already in `sessionStorage` valid, so no cached entry becomes stale.
 * An `onSuccess` here would refetch data that cannot have changed.
 *
 * Resolves `void`. The route answers 204, for which `apiRequest` resolves
 * `undefined`, so the result is awaited and dropped rather than given a type:
 * anything else would hand a caller a value to read fields off that the
 * response never carried.
 */
export function useChangePassword(): UseMutationResult<void, Error, PasswordChange> {
  return useMutation({
    mutationFn: async (body: PasswordChange): Promise<void> => {
      await apiRequest('/auth/password', { method: 'POST', body });
    },
  });
}

// --- administration ----------------------------------------------------------

export function useAdminUsers(): UseQueryResult<Paginated<UserSummary>> {
  return useQuery({
    queryKey: keys.adminUsers(),
    queryFn: () => apiRequest<Paginated<UserSummary>>('/admin/users'),
  });
}

export function useAuditLog(action?: string): UseQueryResult<Paginated<AuditLogEntry>> {
  return useQuery({
    queryKey: keys.auditLog(action),
    queryFn: () => apiRequest<Paginated<AuditLogEntry>>(`/admin/audit${queryString({ action })}`),
  });
}

export function useRetentionJobs(): UseQueryResult<Paginated<RetentionJob>> {
  return useQuery({
    queryKey: keys.retention(),
    queryFn: () => apiRequest<Paginated<RetentionJob>>('/admin/retention'),
  });
}

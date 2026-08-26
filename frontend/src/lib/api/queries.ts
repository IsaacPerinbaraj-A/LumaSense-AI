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

import { apiRequest, queryString } from './client';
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
  NotificationItem,
  Paginated,
  ParticipantDetail,
  ParticipantSummary,
  PlaybackUrl,
  PredictionResult,
  ProfileResult,
  QcResult,
  RecordingSession,
  ReportSummary,
  RetentionJob,
} from './types';
import type {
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

export function useJobs(videoId: string | null): UseQueryResult<AnalysisJob[]> {
  return useQuery({
    queryKey: keys.jobs(videoId ?? ''),
    queryFn: () => apiRequest<AnalysisJob[]>(`/videos/${videoId ?? ''}/jobs`),
    enabled: videoId !== null,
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

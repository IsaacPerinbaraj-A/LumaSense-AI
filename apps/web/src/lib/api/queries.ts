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
  DomainRatingInput,
  FollowUpEntry,
  ParticipantCreate,
  ParticipantRatings,
  RatingsAtTimepoint,
} from './clinical-types';
import type {
  DashboardSummary,
  NotificationItem,
  Paginated,
  ParticipantDetail,
  ParticipantSummary,
} from './types';
import type { ParticipantGroupKey, ParticipantStatus, TimepointKey } from '@lumasense/shared';

/** Every cache key in the app, in one place. */
export const keys = {
  dashboard: () => ['dashboard'] as const,
  participants: (filters: ParticipantFilters) => ['participants', filters] as const,
  participant: (code: string) => ['participant', code.toUpperCase()] as const,
  ratings: (code: string) => ['participant', code.toUpperCase(), 'ratings'] as const,
  followUps: (overdueOnly: boolean) => ['follow-ups', overdueOnly] as const,
  notifications: () => ['notifications'] as const,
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

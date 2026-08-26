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
 */
import { QC_DIMENSIONS } from '@lumasense/shared';
import { CircleCheck, CircleX, Play, RefreshCw, Sparkles } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';

import { VideoStatusChip } from './chips';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { Skeleton } from '@/components/ui/skeleton';
import { Textarea } from '@/components/ui/textarea';
import {
  useQcResult,
  useRequestAnalysis,
  useRequestPlayback,
  useRequestRerecord,
  useSessions,
} from '@/lib/api/queries';
import type { VideoSummary } from '@/lib/api/types';
import { useSession } from '@/lib/auth/session';
import { canViewMedia } from '@/lib/auth/session';

export function VideosPanel({ code }: { code: string }): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();
  const { data, isPending, isError } = useSessions(code);

  const mayWatch = canViewMedia(session.user?.role);
  const mayAct = session.user?.role === 'slp' || session.user?.role === 'admin';

  if (isError) {
    return (
      <Alert tone="danger" title={t('ui.state.errorTitle')}>
        {t('ui.state.errorBody')}
      </Alert>
    );
  }
  if (isPending) return <Skeleton className="h-64" />;
  if (data.length === 0) return <Alert tone="info">{t('ui.workspace.noSessions')}</Alert>;

  return (
    <div className="space-y-6">
      {!mayWatch && <Alert tone="info">{t('ui.videos.noMediaAccess')}</Alert>}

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
              <VideoCard key={video.id} video={video} mayWatch={mayWatch} mayAct={mayAct} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function VideoCard({
  video,
  mayWatch,
  mayAct,
}: {
  video: VideoSummary;
  mayWatch: boolean;
  mayAct: boolean;
}): React.JSX.Element {
  const t = useTranslations();
  const [showQc, setShowQc] = useState(false);
  const [rerecording, setRerecording] = useState(false);
  const [reason, setReason] = useState('');
  // Held only while the player is open, then dropped.
  const [playbackUrl, setPlaybackUrl] = useState<string | null>(null);

  const playback = useRequestPlayback();
  const analyse = useRequestAnalysis();
  const rerecord = useRequestRerecord();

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

          {video.qc_available && (
            <Button
              variant="ghost"
              size="sm"
              aria-expanded={showQc}
              onClick={() => {
                setShowQc((open) => !open);
              }}
            >
              {t('ui.videos.qualityChecks')}
            </Button>
          )}

          {mayAct && (
            <>
              <Button
                variant="ghost"
                size="sm"
                disabled={analyse.isPending}
                onClick={() => {
                  analyse.mutate(video.id);
                }}
              >
                <Sparkles className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                {t('ui.videos.analyse')}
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

        {analyse.isError && (
          <p className="text-xs text-destructive">{t('ui.videos.analyseFailed')}</p>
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

        {showQc && <QcDetails videoId={video.id} />}
      </CardContent>
    </Card>
  );
}

/**
 * Quality control for one recording.
 *
 * Every declared dimension is listed, including the ones that passed. A list of
 * failures alone reads as "these were checked", when the clinically useful fact
 * is that everything was checked and these are what fell short.
 */
function QcDetails({ videoId }: { videoId: string }): React.JSX.Element {
  const t = useTranslations();
  const { data, isPending, isError } = useQcResult(videoId);

  if (isPending) return <Skeleton className="h-32" />;
  if (isError) return <Alert tone="info">{t('ui.videos.qcUnavailable')}</Alert>;

  return (
    <div className="space-y-2 rounded-md border p-2">
      <div className="flex items-center gap-2 text-sm font-medium">
        {data.overall_pass ? (
          <CircleCheck className="h-4 w-4 text-status-complete" aria-hidden="true" />
        ) : (
          <CircleX className="h-4 w-4 text-destructive" aria-hidden="true" />
        )}
        {data.overall_pass ? t('ui.videos.qcPassed') : t('ui.videos.qcFailed')}
      </div>

      {data.parent_hints.length > 0 && (
        <div>
          <p className="text-xs font-medium">{t('ui.videos.parentHints')}</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-muted-foreground">
            {data.parent_hints.map((hint) => (
              <li key={hint}>{hint}</li>
            ))}
          </ul>
        </div>
      )}

      <ul className="space-y-0.5">
        {data.dimensions.map((dimension) => (
          <li key={dimension.dimension} className="flex items-center justify-between gap-2 text-xs">
            <span className="text-muted-foreground">
              {/* QC keys are grouped by the dimension's GROUP, not by a
                  literal "dimension" segment — qc.video.orientation.label, not
                  qc.dimension.orientation.label. The group comes from the
                  generated spec so the two can never disagree. */}
              {t(`qc.${QC_DIMENSIONS[dimension.dimension].group}.${dimension.dimension}.label`)}
            </span>
            <Badge
              tone={
                dimension.outcome === 'pass'
                  ? 'success'
                  : dimension.outcome === 'fail'
                    ? 'danger'
                    : dimension.outcome === 'warn'
                      ? 'warning'
                      : 'neutral'
              }
            >
              {t(`qc.outcome.${dimension.outcome}.label`)}
            </Badge>
          </li>
        ))}
      </ul>
    </div>
  );
}

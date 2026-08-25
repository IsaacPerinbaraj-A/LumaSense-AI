'use client';

/** The Videos tab. The panel holds the media-access boundary. */
import { VideosPanel } from '@/components/clinical/videos-panel';

export function VideosTab({ code }: { code: string }): React.JSX.Element {
  return <VideosPanel code={code} />;
}

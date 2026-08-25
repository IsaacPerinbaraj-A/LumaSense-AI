'use client';

/**
 * The client provider tree.
 *
 * Order matters: MSW must be intercepting before TanStack Query issues its first
 * request, or the app's opening fetches escape to a backend that is not there.
 * `MswProvider` renders a loading state until the worker is ready and only
 * exists in mock mode.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import dynamic from 'next/dynamic';
import { useState } from 'react';

import { IS_MOCK_MODE } from '@/lib/api/client';
import { SessionProvider } from '@/lib/auth/session';

// ssr:false is required, not merely preferred - see the note in msw-provider.tsx.
const MswProvider = dynamic(() => import('@/mocks/msw-provider'), { ssr: false });

function makeQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Clinical data changes slowly and is read far more than it is written.
        staleTime: 30_000,
        gcTime: 5 * 60_000,
        refetchOnWindowFocus: false,
        retry: (failureCount, error) => {
          // Never retry an auth or permission failure: retrying a 401 just
          // delays the redirect, and retrying a 403 will never succeed.
          const status = (error as { status?: number }).status;
          if (status === 401 || status === 403 || status === 404) return false;
          return failureCount < 2;
        },
      },
      mutations: { retry: false },
    },
  });
}

export function Providers({ children }: { children: React.ReactNode }): React.JSX.Element {
  const [queryClient] = useState(makeQueryClient);

  const tree = (
    <QueryClientProvider client={queryClient}>
      <SessionProvider>{children}</SessionProvider>
    </QueryClientProvider>
  );

  return IS_MOCK_MODE ? <MswProvider>{tree}</MswProvider> : tree;
}

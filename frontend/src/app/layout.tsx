/**
 * Root layout.
 *
 * `lang` is set from the resolved locale so screen readers announce Tamil with
 * the right voice and the Tamil font stack applies - an app that switches
 * language without switching `lang` is only half translated.
 */
import type { Metadata, Viewport } from 'next';
import { NextIntlClientProvider } from 'next-intl';
import { getLocale, getMessages } from 'next-intl/server';

import { Providers } from './providers';
import './globals.css';

export const metadata: Metadata = {
  title: 'LumaSense AI',
  // What the system does, not what it concludes. This is now a PUBLIC page's
  // description - it is what a link preview and a crawler would show - and the
  // previous wording ("detection, profiling and prognostic system") claims
  // exactly what the landing copy is careful never to claim, of models that are
  // demo bundles fitted on synthetic data.
  description:
    'A research system for recording structured play sessions at home and preparing them for clinical review. NIEPMD, Chennai.',
  // Children's clinical data: never indexed, never previewed by a crawler.
  // Unchanged now that a public page exists: nothing here needs to be findable
  // by search, because every account is created by NIEPMD staff. Whether the
  // landing page should be indexed is NIEPMD's decision, not a default.
  robots: { index: false, follow: false, nocache: true },
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  // Never block zoom: pinch-zoom is an accessibility requirement, not a nuisance.
  maximumScale: 5,
};

export default async function RootLayout({
  children,
}: {
  children: React.ReactNode;
}): Promise<React.JSX.Element> {
  const locale = await getLocale();
  const messages = await getMessages();

  return (
    <html lang={locale} suppressHydrationWarning>
      <body className="min-h-screen antialiased">
        <NextIntlClientProvider locale={locale} messages={messages}>
          <Providers>{children}</Providers>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}

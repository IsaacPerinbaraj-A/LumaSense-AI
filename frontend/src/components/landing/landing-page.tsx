'use client';

/**
 * The public landing page — the only thing an anonymous visitor sees.
 *
 * Read by families before they have an account, by NIEPMD, and eventually by an
 * ethics committee, so it is written to one rule: it says what the system DOES
 * and never what it concludes. A family records short activities at home, each
 * recording is checked automatically, a speech-language pathologist reviews
 * them. Nothing here claims the system assesses, predicts, detects or diagnoses
 * anything — the bundled models are demonstration bundles fitted on synthetic
 * data (backend/lumasense_ml/registry.py), no recording has been through the
 * pipeline in the field, and docs/CLINICAL_DECISIONS.md still carries 19 open
 * clinical questions. `ui.app.tagline` is deliberately absent for the same
 * reason: "assessment" is the one word this page may not use.
 *
 * The disclaimer is `<Disclaimer />` with no `text`, so it renders
 * `wording.disclaimer` from the clinical catalogue character for character
 * rather than a copy of it that could drift.
 *
 * No photography and no illustration of children: a landing page for a
 * disability institute that opens on a stock smiling child reads as marketing
 * and is othering to the families who will see it. Type, whitespace, the teal,
 * and one small geometric mark carry it instead. No custom motion — there is
 * nothing here that movement would explain.
 */
import { useLocale, useTranslations } from 'next-intl';
import Link from 'next/link';

import { LanguageChoice } from './language-choice';
import { Disclaimer } from '@/components/clinical/chips';
import { Button } from '@/components/ui/button';
import { isComplexScript, resolveLocale } from '@/i18n/routing';
import { cn } from '@/lib/utils';
import { INSTITUTION, PRODUCT_NAME, PROTOCOL_SYSTEM_NAME } from '@lumasense/shared';

/** The three steps, in order. Keys are literal so an i18n audit can grep them. */
const STEPS = [
  { number: 1, titleKey: 'ui.landing.step1Title', bodyKey: 'ui.landing.step1Body' },
  { number: 2, titleKey: 'ui.landing.step2Title', bodyKey: 'ui.landing.step2Body' },
  { number: 3, titleKey: 'ui.landing.step3Title', bodyKey: 'ui.landing.step3Body' },
] as const;

/**
 * Leading and letterfit for the script the page is currently set in.
 *
 * `globals.css` loosens `:lang(ta) body` to 1.75, but that is body-copy leading
 * and it does not follow a heading that sets its own `leading-tight` — Tamil
 * headings then render with their combining marks nearly touching the line
 * above. Every block on this page takes its measure from here instead, so the
 * Tamil page is set for Tamil rather than merely tolerated. Tracking is dropped
 * with it: letter-spacing pulls apart the marks Tamil composes its letters from.
 */
function useScript(): { display: string; body: string; eyebrow: string } {
  const locale = resolveLocale(useLocale());
  if (isComplexScript(locale)) {
    return { display: 'leading-[1.4]', body: 'leading-[1.9]', eyebrow: 'leading-[1.6]' };
  }
  return {
    display: 'leading-[1.12] tracking-tight',
    body: 'leading-relaxed',
    eyebrow: 'uppercase tracking-wide',
  };
}

export function LandingPage(): React.JSX.Element {
  const t = useTranslations();
  const locale = resolveLocale(useLocale());
  const script = useScript();

  return (
    <div lang={locale} className="flex min-h-screen flex-col bg-background">
      <a href="#main" className="skip-link">
        {t('ui.app.skipToContent')}
      </a>

      {/* The language control is the first thing in the header rather than the
          last thing in the footer: Tamil is a first language here, not a
          setting to be discovered after reading the page in English. It wraps
          onto its own line at 320px instead of being truncated. */}
      <header className="border-b">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-x-8 gap-y-4 px-5 py-4 sm:px-8">
          <div className="flex items-center gap-3">
            <BrandMark />
            <div className="leading-tight">
              <p className="text-sm font-semibold">{PRODUCT_NAME}</p>
              <p className="text-xs text-muted-foreground">{t('ui.app.institution')}</p>
            </div>
          </div>
          <LanguageChoice />
        </div>
      </header>

      {/* `tabIndex={-1}` so the skip link actually moves focus. Without it the
          browser scrolls to the anchor but leaves focus on the link, and the
          next Tab goes back into the header a keyboard user just skipped. */}
      <main id="main" tabIndex={-1} className="flex-1 outline-none">
        <section className="border-b">
          <div className="mx-auto w-full max-w-6xl px-5 py-16 sm:px-8 sm:py-24">
            <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_20rem] lg:gap-16">
              <div>
                <h1
                  className={cn(
                    'max-w-[24ch] text-pretty text-3xl font-semibold sm:text-4xl lg:text-5xl',
                    script.display,
                  )}
                >
                  {t('ui.landing.heroTitle')}
                </h1>
                <p className={cn('mt-6 max-w-[65ch] text-lg text-muted-foreground', script.body)}>
                  {t('ui.landing.heroBody')}
                </p>
              </div>

              {/* The only call to action on the page, and it is a sign-in, not a
                  sign-up: there is no self sign-up to offer. */}
              <div className="rounded-lg border bg-card p-6">
                <Button asChild size="lg" className="w-full">
                  <Link href="/login">{t('ui.landing.signIn')}</Link>
                </Button>
                <p className={cn('mt-4 text-sm text-muted-foreground', script.body)}>
                  {t('ui.landing.signInHint')}
                </p>
              </div>
            </div>

            {/* The catalogue disclaimer closes the hero, above the fold on a
                laptop and immediately after the promise on a phone. */}
            <div className="mt-14 border-t pt-6">
              <Disclaimer />
            </div>
          </div>
        </section>

        <section aria-labelledby="landing-steps" className="border-b">
          <div className="mx-auto w-full max-w-6xl px-5 py-16 sm:px-8 sm:py-20">
            <h2
              id="landing-steps"
              className={cn('text-2xl font-semibold sm:text-3xl', script.display)}
            >
              {t('ui.landing.stepsTitle')}
            </h2>
            <p className={cn('mt-3 text-muted-foreground', script.body)}>
              {t('ui.landing.stepsIntro')}
            </p>

            {/* An ordered list, because the order is the point. The rule above
                each step is the only ornament: three segments of one measure. */}
            <ol className="mt-12 grid gap-10 md:grid-cols-3 md:gap-8">
              {STEPS.map((step) => (
                <li key={step.number} className="border-t-2 border-primary/30 pt-5">
                  <p
                    className={cn('text-xs font-semibold text-primary sm:text-sm', script.eyebrow)}
                  >
                    {t('ui.landing.stepNumber', { number: step.number })}
                  </p>
                  <h3 className={cn('mt-3 text-lg font-semibold', script.display)}>
                    {t(step.titleKey)}
                  </h3>
                  <p className={cn('mt-3 max-w-[52ch] text-muted-foreground', script.body)}>
                    {t(step.bodyKey)}
                  </p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* The honest centre of the page, and the one section given the teal.
            It is the paragraph that says the system does not decide anything. */}
        <section aria-labelledby="landing-purpose" className="border-b bg-accent">
          <div className="mx-auto w-full max-w-3xl px-5 py-20 sm:px-8 sm:py-24">
            <h2
              id="landing-purpose"
              className={cn(
                'text-2xl font-semibold text-accent-foreground sm:text-3xl',
                script.display,
              )}
            >
              {t('ui.landing.purposeTitle')}
            </h2>
            <p className={cn('mt-6 text-lg text-accent-foreground', script.body)}>
              {t('ui.landing.purposeBody')}
            </p>
          </div>
        </section>

        <div className="border-b">
          <div className="mx-auto grid w-full max-w-5xl gap-12 px-5 py-16 sm:px-8 sm:py-20 md:grid-cols-2 md:gap-16">
            <Note
              headingId="landing-research"
              title={t('ui.landing.researchTitle')}
              body={t('ui.landing.researchBody')}
            />
            <Note
              headingId="landing-privacy"
              title={t('ui.landing.privacyTitle')}
              body={t('ui.landing.privacyBody')}
            />
          </div>
        </div>

        <section aria-labelledby="landing-accounts">
          <div className="mx-auto w-full max-w-3xl px-5 py-16 sm:px-8 sm:py-20">
            <div className="rounded-lg border bg-card p-6 sm:p-8">
              <h2
                id="landing-accounts"
                className={cn('text-xl font-semibold sm:text-2xl', script.display)}
              >
                {t('ui.landing.accountsTitle')}
              </h2>
              <p className={cn('mt-4 max-w-[65ch] text-muted-foreground', script.body)}>
                {t('ui.landing.accountsBody')}
              </p>
              <Button asChild variant="outline" className="mt-6 w-full sm:w-auto">
                <Link href="/login">{t('ui.landing.signIn')}</Link>
              </Button>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t bg-muted/40">
        <div className="mx-auto w-full max-w-6xl px-5 py-12 sm:px-8">
          <div className="flex items-center gap-3">
            <BrandMark />
            <p className="text-sm font-semibold">{PRODUCT_NAME}</p>
          </div>
          <dl className="mt-8 grid gap-8 sm:grid-cols-2">
            <div>
              <dt className={cn('text-xs font-semibold text-muted-foreground', script.eyebrow)}>
                {t('ui.landing.footerInstitutionLabel')}
              </dt>
              {/* The institution's full legal name, on its own measured line
                  rather than run inline: it is the name on the ethics
                  submission, not a byline. */}
              <dd className={cn('mt-2 max-w-[46ch] text-pretty text-sm', script.body)}>
                {INSTITUTION}
              </dd>
            </div>
            <div>
              <dt className={cn('text-xs font-semibold text-muted-foreground', script.eyebrow)}>
                {t('ui.landing.footerProtocolLabel')}
              </dt>
              <dd className="mt-2 text-sm">{PROTOCOL_SYSTEM_NAME}</dd>
            </div>
          </dl>
        </div>
      </footer>
    </div>
  );
}

/** One short standing statement, its own landmark so it can be reached directly. */
function Note({
  headingId,
  title,
  body,
}: {
  headingId: string;
  title: string;
  body: string;
}): React.JSX.Element {
  const script = useScript();
  return (
    <section aria-labelledby={headingId}>
      <h2 id={headingId} className={cn('text-xl font-semibold sm:text-2xl', script.display)}>
        {title}
      </h2>
      <p className={cn('mt-4 max-w-[60ch] text-muted-foreground', script.body)}>{body}</p>
    </section>
  );
}

/**
 * The product mark: three rules, longest to shortest.
 *
 * Abstract on purpose — a record, a check, a review, drawn as a stack rather
 * than depicted. Inline SVG in the palette's own tokens, so it needs no asset
 * and no icon pack, and it is hidden from assistive technology because the
 * product name is written beside it.
 */
function BrandMark(): React.JSX.Element {
  return (
    <svg
      viewBox="0 0 32 32"
      className="h-9 w-9 shrink-0"
      aria-hidden="true"
      focusable="false"
      role="presentation"
    >
      <rect width="32" height="32" rx="8" className="fill-primary" />
      <g className="stroke-primary-foreground" strokeWidth="2" strokeLinecap="round">
        <line x1="9" y1="11" x2="23" y2="11" />
        <line x1="9" y1="16" x2="19" y2="16" opacity="0.75" />
        <line x1="9" y1="21" x2="15" y2="21" opacity="0.5" />
      </g>
    </svg>
  );
}

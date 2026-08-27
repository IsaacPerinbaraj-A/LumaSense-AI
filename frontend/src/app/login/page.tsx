'use client';

/**
 * The login page — the only public route (build spec Section 6).
 *
 * Parent and staff accounts are provisioned by NIEPMD staff; there is no
 * self-signup, and the page says so rather than leaving a user hunting for a
 * registration link that does not exist.
 */
import { zodResolver } from '@hookform/resolvers/zod';
import { useLocale, useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';

import { LocaleSwitcher } from '@/components/layout/locale-switcher';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { IS_MOCK_MODE } from '@/lib/api/client';
import { SignInError, useSession } from '@/lib/auth/session';

/**
 * The sign-in schema.
 *
 * Mirrored from the Pydantic side, per Section 9's requirement that validation
 * be mirrored across the three languages.
 */
const schema = z.object({
  email: z.email('ui.auth.emailInvalid').min(1, 'ui.auth.emailRequired'),
  password: z.string().min(1, 'ui.auth.passwordRequired'),
});

type FormValues = z.infer<typeof schema>;

export default function LoginPage(): React.JSX.Element {
  const t = useTranslations();
  const locale = useLocale();
  const router = useRouter();
  const session = useSession();
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  // Already signed in: do not show a login form to someone who has a session.
  //
  // To `/`, not `/dashboard`. The root route is the one place that knows where
  // a role belongs (src/app/page.tsx), and `/dashboard` is guarded by the
  // clinical roles — sending everyone there landed every guardian on a 403
  // immediately after a successful sign-in, and the role routing that existed
  // to prevent exactly that was never reached.
  useEffect(() => {
    if (session.status === 'authenticated') {
      router.replace('/');
    }
  }, [session.status, router]);

  async function onSubmit(values: FormValues): Promise<void> {
    setFormError(null);
    try {
      await session.signIn(values);
      router.replace('/');
    } catch (error) {
      setFormError(error instanceof SignInError ? error.messageKey : 'ui.state.errorBody');
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-muted/40" lang={locale}>
      <div className="flex justify-end p-4">
        <LocaleSwitcher />
      </div>

      <div className="flex flex-1 items-center justify-center px-4 pb-16">
        <Card className="w-full max-w-md">
          <CardHeader className="space-y-3">
            <div className="flex items-center gap-2">
              <span
                className="flex h-9 w-9 items-center justify-center rounded-md bg-primary text-sm font-bold text-primary-foreground"
                aria-hidden="true"
              >
                LS
              </span>
              <div className="leading-tight">
                <p className="font-semibold">{t('ui.app.name')}</p>
                <p className="text-xs text-muted-foreground">{t('ui.app.institution')}</p>
              </div>
            </div>
            <CardTitle>{t('ui.auth.signInTitle')}</CardTitle>
            <CardDescription>{t('ui.auth.signInSubtitle')}</CardDescription>
          </CardHeader>

          <CardContent>
            <form
              onSubmit={(event) => {
                void handleSubmit(onSubmit)(event);
              }}
              className="space-y-4"
              noValidate
            >
              <div className="space-y-2">
                <Label htmlFor="email">{t('ui.auth.email')}</Label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="username"
                  aria-invalid={errors.email !== undefined}
                  aria-describedby={errors.email !== undefined ? 'email-error' : undefined}
                  {...register('email')}
                />
                {errors.email?.message !== undefined && (
                  <p id="email-error" className="text-sm text-destructive">
                    {t(errors.email.message)}
                  </p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="password">{t('ui.auth.password')}</Label>
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  aria-invalid={errors.password !== undefined}
                  aria-describedby={errors.password !== undefined ? 'password-error' : undefined}
                  {...register('password')}
                />
                {errors.password?.message !== undefined && (
                  <p id="password-error" className="text-sm text-destructive">
                    {t(errors.password.message)}
                  </p>
                )}
              </div>

              {formError !== null && (
                <div
                  className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive"
                  role="alert"
                >
                  {t(formError)}
                </div>
              )}

              <Button type="submit" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? t('ui.auth.submitting') : t('ui.auth.submit')}
              </Button>
            </form>

            {IS_MOCK_MODE && (
              <div className="mt-6 rounded-md border border-dashed p-3">
                <p className="text-xs text-muted-foreground">{t('ui.auth.demoHint')}</p>
                <ul className="mt-2 space-y-1 text-xs font-mono text-muted-foreground">
                  <li>slp1@niepmd.example</li>
                  <li>admin@niepmd.example</li>
                  <li>researcher@niepmd.example</li>
                </ul>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

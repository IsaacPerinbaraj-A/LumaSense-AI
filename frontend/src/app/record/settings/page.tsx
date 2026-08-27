'use client';

/**
 * A guardian's own account screen.
 *
 * Under `/record` so it inherits the parent layout's role gate — the same one
 * that keeps every other screen in this area to guardians — rather than growing
 * a second copy of that check here.
 *
 * Exactly two things on this page are the account holder's to change: their
 * password and the language of the app. Everything else is *stated* rather than
 * offered. A name or email input here would have to post to
 * `PATCH /admin/users/{user_id}`, which is `AdminDep`, and the child's details
 * live in the admin-only identity vault where every read is audited — so there
 * is no route a parent could call. They are rendered as text with a sentence
 * naming who holds them: a disabled input invites a family to try, fail, and
 * wonder what they did wrong, and an empty masked value implies a record this
 * screen could show if only it were asked nicely.
 */
import { zodResolver } from '@hookform/resolvers/zod';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';

import { LocaleSwitcher } from '@/components/layout/locale-switcher';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { ApiError } from '@/lib/api/client';
import { useChangePassword } from '@/lib/api/queries';
import { useSession } from '@/lib/auth/session';
import { cn } from '@/lib/utils';

/**
 * The floor the API enforces, mirrored here so the form can say so before it
 * sends.
 *
 * `MIN_PASSWORD_LENGTH` in `backend/lumasense_api/schemas/users.py:15` is the
 * authority; it is not exported to TypeScript, so this is a copy and the two
 * must agree. Declared once and interpolated into the message rather than
 * written into the copy, so a change to the floor cannot leave a translated
 * sentence quoting the old number.
 */
const MIN_PASSWORD_LENGTH = 12;

/**
 * Mirrors `PasswordChange`, plus the confirmation field the API does not take.
 *
 * The repeat is checked here and never sent: the endpoint has `extra="forbid"`,
 * so posting a third field would be rejected as a validation error and the
 * parent told nothing useful about why.
 */
const schema = z
  .object({
    current_password: z.string().min(1, 'ui.auth.passwordRequired'),
    new_password: z.string().min(MIN_PASSWORD_LENGTH, 'ui.account.passwordTooShort'),
    confirm_password: z.string(),
  })
  .refine((values) => values.new_password === values.confirm_password, {
    message: 'ui.account.passwordMismatch',
    path: ['confirm_password'],
  });

type FormValues = z.infer<typeof schema>;

/** What to tell the parent after an attempt, and whether it went through. */
interface Outcome {
  readonly ok: boolean;
  readonly messageKey: string;
}

export default function AccountSettingsPage(): React.JSX.Element {
  const t = useTranslations();
  const session = useSession();
  const changePassword = useChangePassword();
  const [outcome, setOutcome] = useState<Outcome | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { current_password: '', new_password: '', confirm_password: '' },
  });

  async function onSubmit(values: FormValues): Promise<void> {
    setOutcome(null);
    try {
      await changePassword.mutateAsync({
        current_password: values.current_password,
        new_password: values.new_password,
      });
      // Emptied on success, not left filled. This is the shared-device case the
      // endpoint's current-password check exists for; a new password sitting in
      // a visible-to-autofill field afterwards would undo the point of asking.
      reset({ current_password: '', new_password: '', confirm_password: '' });
      setOutcome({ ok: true, messageKey: 'ui.account.passwordSaved' });
    } catch (error) {
      // 401 here means the current password was wrong — not that the session
      // expired. `ApiError.isUnauthenticated` is named for the send-them-to-login
      // decision and is deliberately not used: the token is still valid, the
      // route revokes nothing, and this parent needs to be told which field to
      // retype. Anything else is a real failure and gets the try-again message,
      // because "try again in a moment" for a mistyped password is a retry loop.
      setOutcome({
        ok: false,
        messageKey:
          error instanceof ApiError && error.status === 401
            ? 'ui.account.passwordWrong'
            : 'ui.account.passwordFailed',
      });
    }
  }

  const user = session.user;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{t('ui.account.title')}</h1>
        <p className="text-sm text-muted-foreground">{t('ui.account.subtitle')}</p>
      </header>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">{t('ui.account.detailsTitle')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {user === null ? (
            <p className="text-sm text-muted-foreground">{t('ui.state.loading')}</p>
          ) : (
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-4 border-b pb-1.5">
                <dt className="text-muted-foreground">{t('ui.account.name')}</dt>
                <dd className="text-right font-medium">{user.name}</dd>
              </div>
              <div className="flex justify-between gap-4 border-b pb-1.5">
                <dt className="text-muted-foreground">{t('ui.account.email')}</dt>
                <dd className="break-all text-right font-medium">{user.email}</dd>
              </div>
            </dl>
          )}
          <p className="text-sm text-muted-foreground">{t('ui.account.detailsHeldByClinic')}</p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">{t('ui.account.childDetailsTitle')}</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            {t('ui.account.childDetailsHeldByClinic')}
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">{t('ui.account.passwordTitle')}</CardTitle>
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
              <Label htmlFor="current_password">{t('ui.account.currentPassword')}</Label>
              <Input
                id="current_password"
                type="password"
                autoComplete="current-password"
                aria-invalid={errors.current_password !== undefined}
                aria-describedby={
                  errors.current_password !== undefined
                    ? 'current_password-help current_password-error'
                    : 'current_password-help'
                }
                {...register('current_password')}
              />
              {/* Why the app asks again, next to the field that asks. Without it
                  re-entering a password inside a signed-in session reads as the
                  app doubting the person using it. */}
              <p id="current_password-help" className="text-xs text-muted-foreground">
                {t('ui.account.passwordWhyCurrent')}
              </p>
              {errors.current_password?.message !== undefined && (
                <p id="current_password-error" className="text-sm text-destructive">
                  {t(errors.current_password.message)}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="new_password">{t('ui.account.newPassword')}</Label>
              <Input
                id="new_password"
                type="password"
                autoComplete="new-password"
                aria-invalid={errors.new_password !== undefined}
                aria-describedby={
                  errors.new_password !== undefined ? 'new_password-error' : undefined
                }
                {...register('new_password')}
              />
              {errors.new_password?.message !== undefined && (
                <p id="new_password-error" className="text-sm text-destructive">
                  {t(errors.new_password.message, { count: MIN_PASSWORD_LENGTH })}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="confirm_password">{t('ui.account.confirmPassword')}</Label>
              <Input
                id="confirm_password"
                type="password"
                autoComplete="new-password"
                aria-invalid={errors.confirm_password !== undefined}
                aria-describedby={
                  errors.confirm_password !== undefined ? 'confirm_password-error' : undefined
                }
                {...register('confirm_password')}
              />
              {errors.confirm_password?.message !== undefined && (
                <p id="confirm_password-error" className="text-sm text-destructive">
                  {t(errors.confirm_password.message)}
                </p>
              )}
            </div>

            {/* One live region, and the only announcer on the page: the outcome
                is the thing a parent needs read back to them, and a nested
                role="alert" inside it would announce the same sentence twice. */}
            <div role="status" aria-live="polite">
              {outcome !== null && (
                <p
                  className={cn(
                    'rounded-md border px-3 py-2 text-sm',
                    outcome.ok
                      ? 'border-status-complete/40 bg-status-complete/10 text-foreground'
                      : 'border-destructive/40 bg-destructive/10 text-destructive',
                  )}
                >
                  {t(outcome.messageKey)}
                </p>
              )}
            </div>

            <Button type="submit" disabled={changePassword.isPending}>
              {changePassword.isPending
                ? t('ui.account.passwordSubmitting')
                : t('ui.account.passwordSubmit')}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">{t('ui.account.languageTitle')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="text-sm text-muted-foreground">{t('ui.account.languageHelp')}</p>
          {/* The header's switcher, reused rather than rebuilt: it owns the
              cookie name and the reload, and a second implementation here would
              be a second place for those to drift. */}
          <LocaleSwitcher />
        </CardContent>
      </Card>
    </div>
  );
}

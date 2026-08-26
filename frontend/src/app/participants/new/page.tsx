'use client';

/**
 * The enrolment wizard.
 *
 * Four steps: identity, consent, baseline, review. Identity and consent are one
 * submission because a participant row without recorded consent is not a
 * partial enrolment — it is a data-protection incident, and the API refuses it.
 *
 * The identity step says plainly that what is typed there is encrypted and
 * visible only to administrators. A clinician entering a child's name deserves
 * to know where it goes.
 */
import { zodResolver } from '@hookform/resolvers/zod';
import { useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { useForm, type UseFormReturn } from 'react-hook-form';
import { z } from 'zod';

import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select } from '@/components/ui/select';
import { useCreateParticipant } from '@/lib/api/queries';
import { ApiError } from '@/lib/api/client';
import {
  CAPABILITY_FLAG_KEYS,
  DEVELOPMENTAL_LEVEL_KEYS,
  HEARING_STATUS_KEYS,
  MOTOR_STATUS_KEYS,
  PARTICIPANT_GROUP_KEYS,
  UPPER_LIMB_FUNCTIONAL_STATUS_KEYS,
  VISION_STATUS_KEYS,
  AAC_USE_ACCESS_KEYS,
} from '@lumasense/shared';
import { cn } from '@/lib/utils';

/** Mirrors the Pydantic model, per Section 9's requirement that validation match. */
const schema = z.object({
  participant_code: z.string().regex(/^MUL-\d{4}$/, 'ui.enrol.codeFormat'),
  group: z.enum(PARTICIPANT_GROUP_KEYS),
  dob_month_year: z.string().regex(/^\d{4}-(0[1-9]|1[0-2])$/, 'ui.enrol.monthFormat'),
  child_name: z.string().min(1, 'ui.enrol.required'),
  guardian_name: z.string().min(1, 'ui.enrol.required'),
  guardian_phone: z.string().optional(),
  consent_version: z.string().min(1, 'ui.enrol.required'),
  given_by: z.string().min(1, 'ui.enrol.required'),
  include_baseline: z.boolean(),
  // A string, not a coerced number: z.coerce splits the schema's input and
  // output types, which react-hook-form cannot reconcile against one
  // FormValues. Converted once, at submit.
  age_months: z.string().optional(),
  developmental_level: z.enum(DEVELOPMENTAL_LEVEL_KEYS).optional(),
  motor_status: z.enum(MOTOR_STATUS_KEYS).optional(),
  upper_limb_functional_status: z.enum(UPPER_LIMB_FUNCTIONAL_STATUS_KEYS).optional(),
  hearing_status: z.enum(HEARING_STATUS_KEYS).optional(),
  vision_status: z.enum(VISION_STATUS_KEYS).optional(),
  aac_use_access: z.enum(AAC_USE_ACCESS_KEYS).optional(),
  pointing_possible: z.boolean(),
  reaching_possible: z.boolean(),
  upper_limb_restricted: z.boolean(),
  vision_adequate: z.boolean(),
  hearing_adequate: z.boolean(),
  uses_aac: z.boolean(),
});

type FormValues = z.infer<typeof schema>;

const STEPS = ['identity', 'consent', 'baseline', 'review'] as const;

export default function NewParticipantPage(): React.JSX.Element {
  const t = useTranslations();
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [failure, setFailure] = useState<string | null>(null);
  const create = useCreateParticipant();

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      group: 'g1',
      consent_version: 'niepmd-2026.1',
      include_baseline: true,
      // Permissive by default: assuming a limitation that has not been
      // assessed would mask behaviours a child can in fact perform.
      pointing_possible: true,
      reaching_possible: true,
      upper_limb_restricted: false,
      vision_adequate: true,
      hearing_adequate: true,
      uses_aac: false,
    },
  });

  const values = form.watch();

  async function submit(): Promise<void> {
    setFailure(null);
    const parsed = await form.trigger();
    if (!parsed) return;

    try {
      const created = await create.mutateAsync({
        participant_code: values.participant_code.toUpperCase(),
        group: values.group,
        dob_month_year: values.dob_month_year,
        identity: {
          child_name: values.child_name,
          guardian_name: values.guardian_name,
          guardian_phone: values.guardian_phone ?? null,
        },
        consent: {
          consent_version: values.consent_version,
          given_by: values.given_by,
        },
        baseline: values.include_baseline
          ? {
              age_months: Number(values.age_months ?? 0) || 0,
              developmental_level: values.developmental_level ?? 'not_assessed',
              motor_status: values.motor_status ?? 'not_assessed',
              upper_limb_functional_status: values.upper_limb_functional_status ?? 'not_assessed',
              hearing_status: values.hearing_status ?? 'not_assessed',
              vision_status: values.vision_status ?? 'not_assessed',
              current_communication_mode: [],
              aac_use_access: values.aac_use_access ?? 'not_assessed',
              capability_flags: {
                pointing_possible: values.pointing_possible,
                reaching_possible: values.reaching_possible,
                upper_limb_restricted: values.upper_limb_restricted,
                vision_adequate: values.vision_adequate,
                hearing_adequate: values.hearing_adequate,
                uses_aac: values.uses_aac,
              },
            }
          : null,
      });
      router.push(`/participants/${created.participant.participant_code}`);
    } catch (error) {
      setFailure(
        error instanceof ApiError && error.status === 409
          ? 'ui.enrol.codeTaken'
          : 'ui.enrol.failed',
      );
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{t('ui.enrol.title')}</h1>
        <p className="text-sm text-muted-foreground">
          {t('ui.enrol.step', { step: step + 1, total: STEPS.length })}
        </p>
      </header>

      <ol className="flex gap-2" aria-label={t('ui.enrol.title')}>
        {STEPS.map((name, index) => (
          <li
            key={name}
            aria-current={index === step ? 'step' : undefined}
            className={cn(
              'flex-1 rounded-md border px-3 py-2 text-center text-xs font-medium',
              index === step
                ? 'border-primary bg-primary/10 text-foreground'
                : index < step
                  ? 'border-status-complete/40 text-muted-foreground'
                  : 'text-muted-foreground',
            )}
          >
            {t(`ui.enrol.step${name.charAt(0).toUpperCase()}${name.slice(1)}`)}
          </li>
        ))}
      </ol>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {t(
              `ui.enrol.step${(STEPS[step] ?? 'identity').charAt(0).toUpperCase()}${(STEPS[step] ?? 'identity').slice(1)}`,
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {step === 0 && <IdentityStep form={form} />}
          {step === 1 && <ConsentStep form={form} />}
          {step === 2 && <BaselineStep form={form} />}
          {step === 3 && <ReviewStep values={values} />}

          {failure !== null && (
            <Alert tone="danger" title={t('ui.state.errorTitle')}>
              {t(failure)}
            </Alert>
          )}
        </CardContent>
      </Card>

      <div className="flex justify-between">
        <Button
          variant="outline"
          disabled={step === 0}
          onClick={() => {
            setStep((current) => Math.max(0, current - 1));
          }}
        >
          {t('ui.enrol.back')}
        </Button>
        {step < STEPS.length - 1 ? (
          <Button
            onClick={() => {
              setStep((current) => current + 1);
            }}
          >
            {t('ui.enrol.continue')}
          </Button>
        ) : (
          <Button
            disabled={create.isPending}
            onClick={() => {
              void submit();
            }}
          >
            {create.isPending ? t('ui.enrol.submitting') : t('ui.enrol.submit')}
          </Button>
        )}
      </div>
    </div>
  );
}

type Form = UseFormReturn<FormValues>;

function Field({
  id,
  label,
  hint,
  error,
  children,
}: {
  id: string;
  label: string;
  hint?: string | undefined;
  error?: string | undefined;
  children: React.ReactNode;
}): React.JSX.Element {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {hint !== undefined && <p className="text-xs text-muted-foreground">{hint}</p>}
      {error !== undefined && <p className="text-xs text-destructive">{error}</p>}
    </div>
  );
}

function IdentityStep({ form }: { form: Form }): React.JSX.Element {
  const t = useTranslations();
  const errors = form.formState.errors;

  return (
    <>
      <Alert tone="info">{t('ui.enrol.identityHelp')}</Alert>

      <Field
        id="participant_code"
        label={t('ui.enrol.participantCode')}
        hint={t('ui.enrol.participantCodeHelp')}
        error={errors.participant_code ? t(errors.participant_code.message ?? '') : undefined}
      >
        <Input
          id="participant_code"
          placeholder="MUL-0013"
          {...form.register('participant_code')}
        />
      </Field>

      <Field id="group" label={t('ui.enrol.group')}>
        <Select id="group" {...form.register('group')}>
          {PARTICIPANT_GROUP_KEYS.map((group) => (
            <option key={group} value={group}>
              {t(`group.${group}.label`)}
            </option>
          ))}
        </Select>
      </Field>

      <Field
        id="dob_month_year"
        label={t('ui.enrol.birthMonth')}
        error={errors.dob_month_year ? t(errors.dob_month_year.message ?? '') : undefined}
      >
        <Input id="dob_month_year" placeholder="2020-04" {...form.register('dob_month_year')} />
      </Field>

      <Field
        id="child_name"
        label={t('ui.enrol.childName')}
        error={errors.child_name ? t(errors.child_name.message ?? '') : undefined}
      >
        <Input id="child_name" autoComplete="off" {...form.register('child_name')} />
      </Field>

      <Field
        id="guardian_name"
        label={t('ui.enrol.guardianName')}
        error={errors.guardian_name ? t(errors.guardian_name.message ?? '') : undefined}
      >
        <Input id="guardian_name" autoComplete="off" {...form.register('guardian_name')} />
      </Field>

      <Field id="guardian_phone" label={t('ui.enrol.guardianPhone')}>
        <Input id="guardian_phone" autoComplete="off" {...form.register('guardian_phone')} />
      </Field>
    </>
  );
}

function ConsentStep({ form }: { form: Form }): React.JSX.Element {
  const t = useTranslations();
  const errors = form.formState.errors;

  return (
    <>
      <Alert tone="info">{t('ui.enrol.consentHelp')}</Alert>

      <Field
        id="consent_version"
        label={t('ui.enrol.consentVersion')}
        error={errors.consent_version ? t(errors.consent_version.message ?? '') : undefined}
      >
        <Input id="consent_version" {...form.register('consent_version')} />
      </Field>

      <Field
        id="given_by"
        label={t('ui.enrol.consentGivenBy')}
        error={errors.given_by ? t(errors.given_by.message ?? '') : undefined}
      >
        <Input id="given_by" autoComplete="off" {...form.register('given_by')} />
      </Field>
    </>
  );
}

function BaselineStep({ form }: { form: Form }): React.JSX.Element {
  const t = useTranslations();
  const include = form.watch('include_baseline');

  return (
    <>
      <p className="text-sm text-muted-foreground">{t('ui.enrol.baselineOptional')}</p>

      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" className="h-4 w-4" {...form.register('include_baseline')} />
        {t('ui.enrol.includeBaseline')}
      </label>

      {include && (
        <div className="space-y-4 border-t pt-4">
          <Field id="age_months" label={t('ui.enrol.ageMonths')}>
            <Input
              id="age_months"
              type="number"
              min={0}
              max={300}
              {...form.register('age_months')}
            />
          </Field>

          <SelectField form={form} name="developmental_level" options={DEVELOPMENTAL_LEVEL_KEYS} />
          <SelectField form={form} name="motor_status" options={MOTOR_STATUS_KEYS} />
          <SelectField
            form={form}
            name="upper_limb_functional_status"
            options={UPPER_LIMB_FUNCTIONAL_STATUS_KEYS}
          />
          <SelectField form={form} name="hearing_status" options={HEARING_STATUS_KEYS} />
          <SelectField form={form} name="vision_status" options={VISION_STATUS_KEYS} />
          <SelectField form={form} name="aac_use_access" options={AAC_USE_ACCESS_KEYS} />

          <fieldset className="space-y-2 border-t pt-4">
            <legend className="text-sm font-medium">{t('ui.baseline.capabilityTitle')}</legend>
            <p className="text-xs text-muted-foreground">{t('ui.baseline.capabilityHelp')}</p>
            {CAPABILITY_FLAG_KEYS.map((flag) => (
              <label key={flag} className="flex items-start gap-2 text-sm">
                <input type="checkbox" className="mt-0.5 h-4 w-4" {...form.register(flag)} />
                <span>{t(`capability_flag.${flag}.slp_question`)}</span>
              </label>
            ))}
          </fieldset>
        </div>
      )}
    </>
  );
}

function SelectField({
  form,
  name,
  options,
}: {
  form: Form;
  name: keyof FormValues;
  options: readonly string[];
}): React.JSX.Element {
  const t = useTranslations();
  return (
    <Field id={name} label={t(`clinical_variable.${name}.label`)}>
      <Select id={name} {...form.register(name)}>
        {options.map((option) => (
          <option key={option} value={option}>
            {t(`clinical_variable.${name}.${option}.label`)}
          </option>
        ))}
      </Select>
    </Field>
  );
}

function ReviewStep({ values }: { values: FormValues }): React.JSX.Element {
  const t = useTranslations();
  return (
    <>
      <Alert tone="warning">{t('ui.enrol.reviewHelp')}</Alert>
      <dl className="space-y-2 text-sm">
        <Pair label={t('ui.enrol.participantCode')} value={values.participant_code} />
        <Pair label={t('ui.enrol.group')} value={t(`group.${values.group}.label`)} />
        <Pair label={t('ui.enrol.birthMonth')} value={values.dob_month_year} />
        <Pair label={t('ui.enrol.childName')} value={values.child_name} />
        <Pair label={t('ui.enrol.guardianName')} value={values.guardian_name} />
        <Pair label={t('ui.enrol.consentVersion')} value={values.consent_version} />
        <Pair label={t('ui.enrol.consentGivenBy')} value={values.given_by} />
      </dl>
    </>
  );
}

function Pair({ label, value }: { label: string; value: string }): React.JSX.Element {
  return (
    <div className="flex justify-between gap-4 border-b pb-1.5">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-right font-medium">{value || '—'}</dd>
    </div>
  );
}

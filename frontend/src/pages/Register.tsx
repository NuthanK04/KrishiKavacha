import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { OtpStep } from '@/components/farmer/OtpStep'
import { Page } from '@/components/layout/AppLayout'
import { Button } from '@/components/ui/button'
import { Notice } from '@/components/ui/feedback'
import { Field, Input, Select } from '@/components/ui/form'
import { useDistricts } from '@/hooks/useReference'
import { LANGUAGES } from '@/lib/i18n'
import { registerSchema, type RegisterInput, type RegisterValues } from '@/schemas/forms'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import type { Language } from '@/types/api'

export default function Register() {
  const { t, i18n } = useTranslation()
  const districts = useDistricts()
  const [phone, setPhone] = useState('')
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterInput, unknown, RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      preferred_language: (i18n.resolvedLanguage as Language) ?? 'kn',
      sms_consent: true,
      district_id: '',
    },
  })
  const submit = useMutation({
    mutationFn: (v: RegisterValues) =>
      endpoints.register({ ...v, district_id: v.district_id || undefined }),
  })

  return (
    <Page className="max-w-xl">
      <h1 className="text-3xl font-bold text-leaf-dark">{t('auth.registerTitle')}</h1>
      <p className="mt-2 mb-6 text-ink-muted">{t('auth.registerLede')}</p>

      {submit.data ? (
        <OtpStep phone={phone} issued={submit.data} onBack={() => submit.reset()} />
      ) : (
        <form
          noValidate
          className="space-y-5"
          onSubmit={handleSubmit((v) => {
            setPhone(v.phone_number)
            submit.mutate(v)
          })}
        >
          <Field label={t('auth.name')} error={errors.full_name?.message}>
            {(p) => <Input {...p} autoComplete="name" {...register('full_name')} />}
          </Field>
          <Field
            label={t('auth.phone')}
            hint={t('auth.phoneHint')}
            error={errors.phone_number?.message}
          >
            {(p) => (
              <Input
                {...p}
                type="tel"
                inputMode="tel"
                autoComplete="tel-national"
                placeholder="98765 43210"
                {...register('phone_number')}
              />
            )}
          </Field>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label={t('common.district')}>
              {(p) => (
                <Select {...p} {...register('district_id')}>
                  <option value="">{t('common.choose')}</option>
                  {districts.data?.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field label={t('auth.village')}>
              {(p) => <Input {...p} {...register('village')} />}
            </Field>
          </div>
          <fieldset>
            <legend className="mb-2 font-semibold">{t('auth.smsLanguage')}</legend>
            <div className="flex flex-wrap gap-2">
              {LANGUAGES.map((l) => (
                <label
                  key={l.code}
                  lang={l.code}
                  className="flex min-h-12 cursor-pointer items-center gap-2 rounded-md border-2 border-rule bg-white px-4 has-checked:border-leaf has-checked:bg-leaf-light"
                >
                  <input
                    type="radio"
                    value={l.code}
                    className="size-5 accent-leaf"
                    {...register('preferred_language')}
                  />
                  {l.label}
                </label>
              ))}
            </div>
          </fieldset>
          <label className="flex cursor-pointer items-start gap-3 rounded-md border-2 border-rule bg-white p-4">
            <input
              type="checkbox"
              className="mt-1 size-5 shrink-0 accent-leaf"
              {...register('sms_consent')}
            />
            <span>{t('auth.consent')}</span>
          </label>
          {submit.isError && <Notice tone="error">{errorMessage(submit.error)}</Notice>}
          <Button type="submit" size="lg" className="w-full" disabled={submit.isPending}>
            {submit.isPending ? t('common.loading') : t('auth.registerSubmit')}
          </Button>
          <p>
            <Link to="/login" className="font-semibold text-leaf underline underline-offset-4">
              {t('auth.haveAccount')}
            </Link>
          </p>
        </form>
      )}
    </Page>
  )
}

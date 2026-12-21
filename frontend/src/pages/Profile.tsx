import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { Button } from '@/components/ui/button'
import { Dialog, Switch } from '@/components/ui/disclosure'
import { Notice, Skeleton } from '@/components/ui/feedback'
import { Field, Input, Select } from '@/components/ui/form'
import { useAuth } from '@/contexts/AuthContext'
import { useDistricts } from '@/hooks/useReference'
import { LANGUAGES } from '@/lib/i18n'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import type { FarmerProfile, Language, Preferences } from '@/types/api'

export function PreferencesPanel() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const prefs = useQuery({ queryKey: ['preferences'], queryFn: endpoints.preferences })
  const save = useMutation({
    mutationFn: (body: Partial<Preferences>) => endpoints.updatePreferences(body),
    onSuccess: (data) => qc.setQueryData(['preferences'], data),
  })
  const p = prefs.data
  if (!p) return <Skeleton className="h-60" />
  const update = (body: Partial<Preferences>) => save.mutate(body)

  return (
    <section aria-labelledby="prefs" className="space-y-5">
      <h2 id="prefs" className="text-2xl font-bold">
        {t('dashboard.prefsTitle')}
      </h2>
      <div className="flex items-center justify-between gap-4 rounded-md border-2 border-rule bg-white p-4">
        <p className="font-semibold">
          {p.sms_enabled
            ? t('dashboard.smsOn', { time: p.notification_time.slice(0, 5) })
            : t('dashboard.smsOff')}
        </p>
        <Switch
          checked={p.sms_enabled}
          onCheckedChange={(v) => update({ sms_enabled: v })}
          aria-label={p.sms_enabled ? t('dashboard.turnOff') : t('dashboard.turnOn')}
        />
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('auth.smsLanguage')}>
          {(f) => (
            <Select
              {...f}
              value={p.preferred_language}
              onChange={(e) => update({ preferred_language: e.target.value as Language })}
            >
              {LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t('dashboard.time')}>
          {(f) => (
            <Input
              {...f}
              type="time"
              step={900}
              defaultValue={p.notification_time.slice(0, 5)}
              onBlur={(e) =>
                e.target.value && update({ notification_time: `${e.target.value}:00` })
              }
            />
          )}
        </Field>
        <Field label={t('dashboard.frequency')}>
          {(f) => (
            <Select
              {...f}
              value={p.frequency}
              onChange={(e) => update({ frequency: e.target.value as Preferences['frequency'] })}
            >
              {(['daily', 'weekly', 'on_change'] as const).map((v) => (
                <option key={v} value={v}>
                  {t(`dashboard.${v}`)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        {p.frequency === 'on_change' && (
          <Field label={t('dashboard.threshold')}>
            {(f) => (
              <Input
                {...f}
                type="number"
                min={1}
                max={100}
                defaultValue={p.price_change_threshold}
                onBlur={(e) => update({ price_change_threshold: Number(e.target.value) })}
              />
            )}
          </Field>
        )}
      </div>
      <label className="flex cursor-pointer items-start gap-3">
        <input
          type="checkbox"
          className="mt-1 size-5 accent-leaf"
          checked={p.send_last_available}
          onChange={(e) => update({ send_last_available: e.target.checked })}
        />
        <span>{t('dashboard.lastAvailable')}</span>
      </label>
      {save.isSuccess && (
        <p role="status" className="text-sm font-semibold text-leaf">
          {t('common.saved')}
        </p>
      )}
      {save.isError && <Notice tone="error">{errorMessage(save.error)}</Notice>}
    </section>
  )
}

export default function Profile() {
  const profile = useQuery({ queryKey: ['profile'], queryFn: endpoints.profile })
  if (!profile.data) return <Skeleton className="h-60" />
  return <ProfileForm key={profile.data.user_id} profile={profile.data} />
}

function ProfileForm({ profile }: { profile: FarmerProfile }) {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const { signOut } = useAuth()
  const districts = useDistricts()
  const [name, setName] = useState(profile.full_name ?? '')
  const [village, setVillage] = useState(profile.village ?? '')
  const [districtId, setDistrictId] = useState<number | ''>(profile.district_id ?? '')
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [confirmText, setConfirmText] = useState('')

  const save = useMutation({
    mutationFn: () =>
      endpoints.updateProfile({
        full_name: name,
        village,
        district_id: districtId === '' ? null : districtId,
        preferred_language: i18n.resolvedLanguage as Language,
      }),
    onSuccess: (data) => {
      qc.setQueryData(['profile'], data)
      void qc.invalidateQueries({ queryKey: ['me'] })
    },
  })
  const del = useMutation({
    mutationFn: endpoints.deleteAccount,
    onSuccess: async () => {
      await signOut()
      navigate('/', { replace: true })
    },
  })

  return (
    <section aria-labelledby="profile" className="space-y-5">
      <h2 id="profile" className="text-2xl font-bold">
        {t('dashboard.profileTitle')}
      </h2>
      <p className="text-ink-muted figures">{profile.phone_number_masked}</p>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault()
          save.mutate()
        }}
      >
        <Field label={t('auth.name')}>
          {(f) => <Input {...f} value={name} onChange={(e) => setName(e.target.value)} />}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('common.district')}>
            {(f) => (
              <Select
                {...f}
                value={districtId}
                onChange={(e) => setDistrictId(e.target.value ? Number(e.target.value) : '')}
              >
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
            {(f) => <Input {...f} value={village} onChange={(e) => setVillage(e.target.value)} />}
          </Field>
        </div>
        <Button type="submit" disabled={save.isPending}>
          {t('common.save')}
        </Button>
        {save.isSuccess && (
          <span role="status" className="ml-3 text-sm font-semibold text-leaf">
            {t('common.saved')}
          </span>
        )}
        {save.isError && <Notice tone="error">{errorMessage(save.error)}</Notice>}
      </form>

      <div className="mt-8 border-t-2 border-alert/40 pt-5">
        <h3 className="text-lg font-bold text-alert">{t('dashboard.deleteTitle')}</h3>
        <p className="mt-1 measure text-ink-muted">{t('dashboard.deleteBody')}</p>
        <Button variant="danger" className="mt-3" onClick={() => setConfirmOpen(true)}>
          {t('dashboard.deleteButton')}
        </Button>
      </div>
      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen} title={t('dashboard.deleteTitle')}>
        <p className="mb-4 text-ink-muted">{t('dashboard.deleteBody')}</p>
        <Field label={t('dashboard.deleteConfirm')}>
          {(f) => (
            <Input
              {...f}
              value={confirmText}
              onChange={(e) => setConfirmText(e.target.value)}
              autoComplete="off"
            />
          )}
        </Field>
        {del.isError && (
          <Notice tone="error" className="mt-3">
            {errorMessage(del.error)}
          </Notice>
        )}
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setConfirmOpen(false)}>
            {t('common.cancel')}
          </Button>
          <Button
            variant="danger"
            disabled={confirmText !== 'DELETE' || del.isPending}
            onClick={() => del.mutate()}
          >
            {t('dashboard.deleteButton')}
          </Button>
        </div>
      </Dialog>
    </section>
  )
}

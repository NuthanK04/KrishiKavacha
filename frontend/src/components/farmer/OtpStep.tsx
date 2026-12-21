import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { Button } from '@/components/ui/button'
import { Notice } from '@/components/ui/feedback'
import { Field, Input } from '@/components/ui/form'
import { useAuth } from '@/contexts/AuthContext'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import type { OtpResponse } from '@/types/api'

/** Second step shared by login and registration: enter the SMS code. */
export function OtpStep({
  phone,
  issued,
  onBack,
  redirectTo = '/dashboard',
}: {
  phone: string
  issued: OtpResponse
  onBack: () => void
  redirectTo?: string
}) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { signIn } = useAuth()
  const [code, setCode] = useState('')
  const verify = useMutation({
    mutationFn: () => endpoints.verifyOtp(phone, code),
    onSuccess: (tokens) => {
      signIn(tokens)
      navigate(tokens.role === 'admin' ? '/admin' : redirectTo, { replace: true })
    },
  })

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault()
        verify.mutate()
      }}
    >
      <Notice tone="success">
        {t('auth.codeSent', { minutes: Math.round(issued.expires_in_seconds / 60) })}
      </Notice>
      {issued.debug_otp && (
        <Notice tone="warning">{t('auth.devCode', { code: issued.debug_otp })}</Notice>
      )}
      <Field label={t('auth.code')}>
        {(p) => (
          <Input
            {...p}
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 8))}
            inputMode="numeric"
            autoComplete="one-time-code"
            autoFocus
            className="text-center text-2xl tracking-[0.4em]"
          />
        )}
      </Field>
      {verify.isError && <Notice tone="error">{errorMessage(verify.error)}</Notice>}
      <Button
        type="submit"
        size="lg"
        className="w-full"
        disabled={code.length < 4 || verify.isPending}
      >
        {verify.isPending ? t('common.loading') : t('auth.verify')}
      </Button>
      <Button type="button" variant="link" onClick={onBack}>
        {t('auth.changeNumber')}
      </Button>
    </form>
  )
}

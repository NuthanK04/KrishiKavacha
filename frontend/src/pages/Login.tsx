import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router'
import { OtpStep } from '@/components/farmer/OtpStep'
import { Page } from '@/components/layout/AppLayout'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/disclosure'
import { Notice } from '@/components/ui/feedback'
import { Field, Input } from '@/components/ui/form'
import { useAuth } from '@/contexts/AuthContext'
import { indianMobile } from '@/schemas/forms'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'

function FarmerLogin({ redirectTo }: { redirectTo: string }) {
  const { t } = useTranslation()
  const [phone, setPhone] = useState('')
  const [phoneError, setPhoneError] = useState<string>()
  const request = useMutation({ mutationFn: (p: string) => endpoints.requestOtp(p) })

  if (request.data)
    return (
      <OtpStep
        phone={phone}
        issued={request.data}
        onBack={() => request.reset()}
        redirectTo={redirectTo}
      />
    )

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault()
        const parsed = indianMobile.safeParse(phone)
        if (!parsed.success) return setPhoneError(parsed.error.issues[0]?.message)
        setPhoneError(undefined)
        setPhone(parsed.data)
        request.mutate(parsed.data)
      }}
    >
      <Field label={t('auth.phone')} hint={t('auth.phoneHint')} error={phoneError}>
        {(p) => (
          <Input
            {...p}
            type="tel"
            inputMode="tel"
            autoComplete="tel-national"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="98765 43210"
          />
        )}
      </Field>
      {request.isError && <Notice tone="error">{errorMessage(request.error)}</Notice>}
      <Button type="submit" size="lg" className="w-full" disabled={request.isPending}>
        {request.isPending ? t('common.loading') : t('auth.sendCode')}
      </Button>
    </form>
  )
}

function AdminLogin() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { signIn } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const login = useMutation({
    mutationFn: () => endpoints.login(email, password),
    onSuccess: (tokens) => {
      signIn(tokens)
      navigate('/admin', { replace: true })
    },
  })
  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault()
        login.mutate()
      }}
    >
      <Field label={t('auth.email')}>
        {(p) => (
          <Input
            {...p}
            type="email"
            autoComplete="username"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        )}
      </Field>
      <Field label={t('auth.password')}>
        {(p) => (
          <Input
            {...p}
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        )}
      </Field>
      {login.isError && <Notice tone="error">{errorMessage(login.error)}</Notice>}
      <Button
        type="submit"
        size="lg"
        className="w-full"
        disabled={!email || !password || login.isPending}
      >
        {login.isPending ? t('common.loading') : t('auth.adminLogin')}
      </Button>
    </form>
  )
}

export default function Login() {
  const { t } = useTranslation()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? '/dashboard'
  return (
    <Page className="max-w-md">
      <h1 className="text-3xl font-bold text-leaf-dark">{t('auth.loginTitle')}</h1>
      <p className="mt-2 mb-6 text-ink-muted">{t('auth.loginLede')}</p>
      <Tabs defaultValue="farmer">
        <TabsList className="mb-6">
          <TabsTrigger value="farmer">{t('auth.farmerTab')}</TabsTrigger>
          <TabsTrigger value="admin">{t('auth.adminTab')}</TabsTrigger>
        </TabsList>
        <TabsContent value="farmer">
          <FarmerLogin redirectTo={from} />
        </TabsContent>
        <TabsContent value="admin">
          <AdminLogin />
        </TabsContent>
      </Tabs>
      <p className="mt-8">
        <Link to="/register" className="font-semibold text-leaf underline underline-offset-4">
          {t('auth.noAccount')}
        </Link>
      </p>
    </Page>
  )
}

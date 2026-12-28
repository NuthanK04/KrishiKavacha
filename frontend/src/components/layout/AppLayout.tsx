import { Menu, X } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { VoiceAssistant } from '@/components/farmer/VoiceAssistant'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/contexts/AuthContext'
import { cn } from '@/lib/utils'
import { LanguageSwitcher } from './LanguageSwitcher'
import { Logo } from './Logo'

const NAV = [
  { to: '/prices', key: 'nav.prices' },
  { to: '/compare', key: 'nav.compare' },
  { to: '/history', key: 'nav.history' },
  { to: '/check-offer', key: 'nav.check' },
  { to: '/best-market', key: 'nav.best' },
  { to: '/insights', key: 'nav.insights' },
] as const

function NavItems({ onNavigate }: { onNavigate?: () => void }) {
  const { t } = useTranslation()
  return NAV.map((item) => (
    <NavLink
      key={item.to}
      to={item.to}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          'flex min-h-12 items-center rounded-sm px-3 font-semibold whitespace-nowrap',
          isActive ? 'bg-leaf-light text-leaf-dark' : 'text-ink hover:text-leaf',
        )
      }
    >
      {t(item.key)}
    </NavLink>
  ))
}

function AccountLinks({ onNavigate }: { onNavigate?: () => void }) {
  const { t } = useTranslation()
  const { user, signOut } = useAuth()
  if (!user)
    return (
      <>
        <Button asChild variant="ghost" onClick={onNavigate}>
          <Link to="/login">{t('nav.login')}</Link>
        </Button>
        <Button asChild variant="accent" onClick={onNavigate}>
          <Link to="/register">{t('nav.register')}</Link>
        </Button>
      </>
    )
  return (
    <>
      <Button asChild variant="outline" onClick={onNavigate}>
        <Link to={user.role === 'admin' ? '/admin' : '/dashboard'}>
          {t(user.role === 'admin' ? 'nav.admin' : 'nav.dashboard')}
        </Link>
      </Button>
      <Button variant="ghost" onClick={() => void signOut().then(onNavigate)}>
        {t('nav.logout')}
      </Button>
    </>
  )
}

export function AppLayout() {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const location = useLocation()
  const close = () => setOpen(false)

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-sm focus:bg-white focus:px-4 focus:py-2"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-30 border-b border-rule bg-paper/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-2.5">
          <Logo />
          <div className="hidden items-center gap-2 lg:flex">
            <LanguageSwitcher />
            <AccountLinks />
          </div>
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            aria-expanded={open}
            aria-controls="mobile-menu"
            aria-label={t('nav.menu')}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? <X /> : <Menu />}
          </Button>
        </div>
        <nav aria-label="Main" className="hidden border-t border-rule lg:block">
          <div className="mx-auto flex max-w-6xl gap-1 px-2">
            <NavItems />
          </div>
        </nav>
        {open && (
          <div id="mobile-menu" className="border-t border-rule bg-paper px-4 pt-2 pb-4 lg:hidden">
            <nav aria-label="Main" className="flex flex-col">
              <NavItems onNavigate={close} />
            </nav>
            <LanguageSwitcher className="mt-3 w-fit" />
            <div className="mt-3 flex flex-wrap gap-2">
              <AccountLinks onNavigate={close} />
            </div>
          </div>
        )}
      </header>

      <main id="main" key={location.pathname} className="flex-1">
        <Outlet />
      </main>

      <VoiceAssistant />

      <footer className="mt-16 bg-leaf-dark text-leaf-light">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 md:grid-cols-[1fr_auto]">
          <div className="space-y-3">
            <Logo inverse />
            <p className="max-w-prose text-sm">{t('footer.source')}</p>
            <p className="text-sm text-leaf-light/80">{t('brand.tagline')}</p>
          </div>
          <nav aria-label="Footer" className="flex flex-col gap-1 text-sm md:items-end">
            <Link className="hover:text-white" to="/about">
              {t('nav.about')}
            </Link>
            <Link className="hover:text-white" to="/prices">
              {t('nav.prices')}
            </Link>
            <Link className="hover:text-white" to="/check-offer">
              {t('nav.check')}
            </Link>
            <Link className="hover:text-white" to="/register">
              {t('nav.register')}
            </Link>
            <span className="mt-3 text-leaf-light/70">
              © {new Date().getFullYear()} {t('footer.rights')}
            </span>
          </nav>
        </div>
      </footer>
    </div>
  )
}

export function PageHeader({
  title,
  lede,
  children,
}: {
  title: string
  lede?: string
  children?: React.ReactNode
}) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b-2 border-leaf-dark pb-5">
      <div>
        <h1 className="text-3xl font-bold text-leaf-dark sm:text-4xl">{title}</h1>
        {lede && <p className="mt-2 measure text-lg text-ink-muted">{lede}</p>}
      </div>
      {children}
    </div>
  )
}

export function Page({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cn('mx-auto max-w-6xl px-4 py-8 sm:py-10', className)}>{children}</div>
}

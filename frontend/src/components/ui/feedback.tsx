import { AlertTriangle, Info, RefreshCw } from 'lucide-react'
import type { ComponentProps, ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { cn } from '@/lib/utils'
import { errorMessage } from '@/services/api'
import { Button } from './button'

export function Skeleton({ className, ...props }: ComponentProps<'div'>) {
  return <div className={cn('animate-pulse rounded-sm bg-rule/70', className)} {...props} />
}

export function Badge({
  tone = 'neutral',
  className,
  ...props
}: ComponentProps<'span'> & { tone?: 'neutral' | 'demo' | 'stale' | 'good' | 'bad' }) {
  const tones = {
    neutral: 'bg-leaf-light text-leaf-dark',
    demo: 'bg-turmeric-soft text-[#7a5b00] ring-1 ring-turmeric',
    stale: 'bg-[#fff4e5] text-[#8a4b00]',
    good: 'bg-leaf-light text-leaf-dark',
    bad: 'bg-alert-soft text-alert',
  }
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-sm px-1.5 py-0.5 text-xs font-bold',
        tones[tone],
        className,
      )}
      {...props}
    />
  )
}

export function Notice({
  tone = 'info',
  children,
  className,
}: {
  tone?: 'info' | 'warning' | 'error' | 'success'
  children: ReactNode
  className?: string
}) {
  const styles = {
    info: 'border-leaf/40 bg-leaf-light/60 text-leaf-dark',
    warning: 'border-turmeric bg-turmeric-soft text-[#5c4300]',
    error: 'border-alert/50 bg-alert-soft text-alert',
    success: 'border-leaf bg-leaf-light text-leaf-dark',
  }
  const Icon = tone === 'info' || tone === 'success' ? Info : AlertTriangle
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={cn(
        'flex gap-3 rounded-md border-l-4 px-4 py-3 text-[0.95rem]',
        styles[tone],
        className,
      )}
    >
      <Icon aria-hidden className="mt-0.5 size-5 shrink-0" />
      <div className="min-w-0">{children}</div>
    </div>
  )
}

export function DemoBanner({ show }: { show: boolean }) {
  const { t } = useTranslation()
  if (!show) return null
  return <Notice tone="warning">{t('common.demoBanner')}</Notice>
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useTranslation()
  return (
    <Notice tone="error">
      <p>{t('common.error', { message: errorMessage(error) })}</p>
      {onRetry && (
        <Button variant="link" className="mt-1" onClick={onRetry}>
          <RefreshCw aria-hidden /> {t('common.retry')}
        </Button>
      )}
    </Notice>
  )
}

export function EmptyState({ children }: { children: ReactNode }) {
  return (
    <div className="rounded-md border-2 border-dashed border-rule px-5 py-10 text-center text-ink-muted">
      {children}
    </div>
  )
}

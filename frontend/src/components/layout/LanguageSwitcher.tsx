import { useTranslation } from 'react-i18next'
import { LANGUAGES, setLanguage } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/** Three always-visible buttons: a farmer should never hunt for their language. */
export function LanguageSwitcher({ className }: { className?: string }) {
  const { i18n, t } = useTranslation()
  const current = i18n.resolvedLanguage
  return (
    <div
      role="group"
      aria-label={t('nav.language')}
      className={cn('flex rounded-md border-2 border-rule bg-white p-0.5', className)}
    >
      {LANGUAGES.map((lang) => (
        <button
          key={lang.code}
          type="button"
          lang={lang.code}
          aria-pressed={current === lang.code}
          onClick={() => void setLanguage(lang.code)}
          className={cn(
            'min-h-10 rounded-sm px-2.5 text-sm font-semibold',
            current === lang.code ? 'bg-leaf text-white' : 'text-ink hover:bg-leaf-light',
          )}
        >
          {lang.label}
        </button>
      ))}
    </div>
  )
}

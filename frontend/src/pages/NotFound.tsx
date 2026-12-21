import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Page } from '@/components/layout/AppLayout'
import { Button } from '@/components/ui/button'

export function NotFound() {
  const { t } = useTranslation()
  return (
    <Page className="max-w-xl text-center">
      <h1 className="text-3xl font-bold text-leaf-dark">{t('notFound.title')}</h1>
      <p className="mt-2 text-ink-muted">{t('notFound.body')}</p>
      <Button asChild className="mt-6">
        <Link to="/">{t('notFound.home')}</Link>
      </Button>
    </Page>
  )
}

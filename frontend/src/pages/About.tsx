import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Page, PageHeader } from '@/components/layout/AppLayout'
import { Button } from '@/components/ui/button'

export default function About() {
  const { t } = useTranslation()
  const body = t('about.body', { returnObjects: true }) as string[]
  return (
    <Page className="max-w-3xl">
      <PageHeader title={t('about.title')} lede={t('brand.tagline')} />
      <div className="measure space-y-4 text-lg">
        {body.map((p) => (
          <p key={p}>{p}</p>
        ))}
        <p className="text-base text-ink-muted">{t('footer.source')}</p>
      </div>
      <Button asChild size="lg" variant="accent" className="mt-8">
        <Link to="/register">{t('home.smsCta')}</Link>
      </Button>
    </Page>
  )
}

import { useTranslation } from 'react-i18next'
import { Page, PageHeader } from '@/components/layout/AppLayout'
import { OfferForm } from '@/components/market/OfferForm'

export default function FairPriceCalculator() {
  const { t } = useTranslation()
  return (
    <Page className="max-w-3xl">
      <PageHeader title={t('check.title')} lede={t('check.lede')} />
      <OfferForm />
    </Page>
  )
}

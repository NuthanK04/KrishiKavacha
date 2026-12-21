import { useMutation } from '@tanstack/react-query'
import { CheckCircle2, Info, ShieldAlert, TriangleAlert } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Badge, Notice } from '@/components/ui/feedback'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import type { OfferCheck } from '@/types/api'
import { kgPrice, rupees, shortDate } from '@/utils/format'

const TONE = {
  no_reference: { Icon: Info, cls: 'border-rule bg-white', text: 'text-ink' },
  above_reference: { Icon: CheckCircle2, cls: 'border-leaf bg-leaf-light', text: 'text-leaf-dark' },
  close_to_reference: {
    Icon: CheckCircle2,
    cls: 'border-leaf bg-leaf-light',
    text: 'text-leaf-dark',
  },
  below_reference: {
    Icon: TriangleAlert,
    cls: 'border-turmeric bg-turmeric-soft',
    text: 'text-[#5c4300]',
  },
  unusually_low: { Icon: ShieldAlert, cls: 'border-alert bg-alert-soft', text: 'text-alert' },
} as const

export function OfferResult({
  result,
  ids,
}: {
  result: OfferCheck
  ids: { commodity_id: number; market_id: number }
}) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const tone = TONE[result.assessment]
  const ref = result.reference
  const report = useMutation({
    mutationFn: () =>
      endpoints.createReport({
        ...ids,
        offered_price_per_kg: result.offered_price_per_kg,
        anonymous: true,
      }),
  })
  const flagged = result.assessment === 'unusually_low' || result.assessment === 'below_reference'

  return (
    <section aria-live="polite" className={`rounded-md border-2 ${tone.cls}`}>
      <header className={`flex items-start gap-3 px-5 pt-5 ${tone.text}`}>
        <tone.Icon aria-hidden className="mt-1 size-7 shrink-0" />
        <h2 className="text-2xl font-bold">{t(`check.result.${result.assessment}`)}</h2>
      </header>

      {ref && (
        <dl className="grid grid-cols-2 gap-x-6 gap-y-4 px-5 pt-5 sm:grid-cols-4">
          <div>
            <dt className="text-sm text-ink-muted">{t('check.reference')}</dt>
            <dd className="text-2xl font-bold figures">
              ₹{kgPrice(ref.modal_price_per_kg)}
              <span className="text-sm font-normal">{t('common.perKg')}</span>
            </dd>
            <dd className="text-xs text-ink-muted">
              {ref.market_name}, {shortDate(ref.price_date, lang)}{' '}
              {ref.is_demo && <Badge tone="demo">{t('common.demoBadge')}</Badge>}
              {ref.is_stale && (
                <Badge tone="stale">{t('common.stale', { age: ref.age_days })}</Badge>
              )}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-ink-muted">{t('check.difference')}</dt>
            <dd className="text-2xl font-bold figures">
              ₹{kgPrice(result.price_difference_per_kg)}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-ink-muted">{t('check.percentBelow')}</dt>
            <dd className="text-2xl font-bold figures">
              {result.percentage_below_reference !== null && result.percentage_below_reference > 0
                ? `${result.percentage_below_reference.toFixed(2)}%`
                : '—'}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-ink-muted">{t('common.quantity')}</dt>
            <dd className="text-2xl font-bold figures">{result.quantity_kg}</dd>
          </div>
        </dl>
      )}

      {ref && (
        <div className="mx-5 mt-5 grid gap-px overflow-hidden rounded-sm border border-rule bg-rule sm:grid-cols-3">
          <div className="bg-white p-4">
            <p className="text-sm text-ink-muted">{t('check.atOffer')}</p>
            <p className="text-xl font-bold figures">
              {rupees(result.gross_revenue_at_offer, lang)}
            </p>
          </div>
          <div className="bg-white p-4">
            <p className="text-sm text-ink-muted">{t('check.atMarket')}</p>
            <p className="text-xl font-bold figures">
              {rupees(result.estimated_net_at_market, lang)}
            </p>
            <p className="text-xs text-ink-muted figures">
              {rupees(result.gross_revenue_at_reference, lang)} −{' '}
              {rupees(result.total_selling_costs, lang)} {t('check.costs').toLowerCase()}
            </p>
          </div>
          <div className="bg-white p-4">
            <p className="text-sm text-ink-muted">{t('check.extra')}</p>
            <p
              className={`text-xl font-bold figures ${result.potential_additional_earnings ? 'text-leaf-dark' : ''}`}
            >
              {rupees(result.potential_additional_earnings, lang)}
            </p>
          </div>
        </div>
      )}

      {result.historical_range?.lowest_modal_per_kg != null && (
        <p className="px-5 pt-4 text-sm text-ink-muted figures">
          {t('check.range30', {
            low: kgPrice(result.historical_range.lowest_modal_per_kg),
            high: kgPrice(result.historical_range.highest_modal_per_kg),
          })}
        </p>
      )}

      <div className="px-5 pt-4">
        <h3 className="font-semibold">{t('check.why')}</h3>
        <ul className="mt-1 list-disc space-y-1 pl-5 text-[0.95rem]">
          {result.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      </div>

      <p className="px-5 pt-4 text-sm text-ink-muted">{result.disclaimer}</p>

      <div className="px-5 pt-4 pb-5">
        {flagged && !report.isSuccess && (
          <Button
            variant="outline"
            size="sm"
            disabled={report.isPending}
            onClick={() => report.mutate()}
          >
            {t('check.report')}
          </Button>
        )}
        {report.isSuccess && <Notice tone="success">{t('check.reported')}</Notice>}
        {report.isError && <Notice tone="error">{errorMessage(report.error)}</Notice>}
      </div>
    </section>
  )
}

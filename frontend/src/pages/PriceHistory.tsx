import { useQuery } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { Page, PageHeader } from '@/components/layout/AppLayout'
import { CropMarketPicker } from '@/components/market/CropMarketPicker'
import { DemoBanner, EmptyState, ErrorState, Notice, Skeleton } from '@/components/ui/feedback'
import { cn } from '@/lib/utils'
import { endpoints } from '@/services/endpoints'
import { kgPrice, locale } from '@/utils/format'

const PriceLineChart = lazy(() =>
  import('@/components/charts/Charts').then((m) => ({ default: m.PriceLineChart })),
)
const RANGES = [7, 30, 90, 365] as const

export default function PriceHistory() {
  const { t, i18n } = useTranslation()
  const [params, setParams] = useSearchParams()
  const marketId = params.get('market_id') ? Number(params.get('market_id')) : null
  const commodityId = params.get('commodity_id') ? Number(params.get('commodity_id')) : null
  const days = Number(params.get('days') ?? 30)
  const update = (patch: Record<string, string | number | null>) => {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(patch)) {
      if (v === null) next.delete(k)
      else next.set(k, String(v))
    }
    setParams(next, { replace: true })
  }

  const enabled = marketId !== null && commodityId !== null
  const trend = useQuery({
    queryKey: ['trend', marketId, commodityId, days],
    queryFn: () => endpoints.trends({ market_id: marketId, commodity_id: commodityId, days }),
    enabled,
  })
  const history = useQuery({
    queryKey: ['history-demo', marketId, commodityId],
    queryFn: () => endpoints.history({ market_id: marketId, commodity_id: commodityId }),
    enabled,
  })
  const isDemo = !!history.data?.series.some((s) => s.points.some((p) => p.is_demo))
  const data = trend.data
  const months = new Intl.DateTimeFormat(locale(i18n.language), { month: 'short' })

  const stats = data && [
    {
      label: t('history.change'),
      value:
        data.change_percent === null
          ? '—'
          : `${data.change_percent > 0 ? '+' : ''}${data.change_percent.toFixed(1)}%`,
      tone:
        data.change_percent === null ? '' : data.change_percent >= 0 ? 'text-leaf' : 'text-alert',
    },
    { label: t('history.lowest'), value: `₹${kgPrice(data.minimum)}` },
    { label: t('history.highest'), value: `₹${kgPrice(data.maximum)}` },
    { label: t('history.average'), value: `₹${kgPrice(data.average)}` },
    {
      label: t('history.volatility'),
      value: data.volatility_percent === null ? '—' : `${data.volatility_percent.toFixed(1)}%`,
    },
  ]

  return (
    <Page>
      <PageHeader title={t('history.title')} lede={t('history.lede')} />
      <CropMarketPicker
        commodityId={commodityId}
        marketId={marketId}
        onCommodity={(id) => update({ commodity_id: id, market_id: null })}
        onMarket={(id) => update({ market_id: id })}
        className="mb-4 grid gap-4 sm:grid-cols-2 lg:max-w-3xl"
      />
      <div role="group" aria-label={t('history.range')} className="mb-6 flex flex-wrap gap-2">
        {RANGES.map((d) => (
          <button
            key={d}
            type="button"
            aria-pressed={days === d}
            onClick={() => update({ days: d })}
            className={cn(
              'min-h-11 rounded-md border-2 px-4 font-semibold figures',
              days === d
                ? 'border-leaf bg-leaf text-white'
                : 'border-rule bg-white hover:border-leaf',
            )}
          >
            {d === 365 ? t('history.year') : t('history.days', { count: d })}
          </button>
        ))}
      </div>

      <div className="space-y-6">
        {!enabled && <EmptyState>{t('history.pickBoth')}</EmptyState>}
        <DemoBanner show={isDemo} />
        {trend.isLoading && <Skeleton className="h-80" />}
        {trend.isError && <ErrorState error={trend.error} onRetry={() => void trend.refetch()} />}
        {data && data.points.length === 0 && <EmptyState>{t('common.noData')}</EmptyState>}
        {data && data.points.length > 0 && (
          <>
            <dl className="grid grid-cols-2 gap-x-6 gap-y-4 border-y-2 border-leaf-dark py-4 sm:grid-cols-5">
              {stats?.map((s) => (
                <div key={s.label}>
                  <dt className="text-sm text-ink-muted">{s.label}</dt>
                  <dd className={cn('text-2xl font-bold figures', s.tone)}>{s.value}</dd>
                </div>
              ))}
            </dl>
            <p className="text-sm text-ink-muted figures">
              {t('history.observations', { count: data.observations, missing: data.missing_days })}
            </p>
            {!data.sufficient_data && <Notice tone="warning">{t('history.insufficient')}</Notice>}
            <Suspense fallback={<Skeleton className="h-80" />}>
              <PriceLineChart
                points={data.points}
                lang={i18n.language}
                label={t('history.title')}
              />
            </Suspense>
            {data.seasonal_monthly.length > 1 && (
              <section>
                <h2 className="mb-2 text-xl font-bold">{t('history.seasonal')}</h2>
                <table className="w-full max-w-md text-left figures">
                  <tbody>
                    {data.seasonal_monthly.map((m) => (
                      <tr key={m.month} className="border-b border-rule">
                        <th scope="row" className="py-1.5 font-normal">
                          {months.format(new Date(2024, m.month - 1, 1))}
                        </th>
                        <td className="py-1.5 text-right font-semibold">
                          ₹{kgPrice(m.average_modal_price_per_kg)}/kg
                        </td>
                        <td className="py-1.5 pl-4 text-right text-sm text-ink-muted">
                          n={m.observations}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            )}
            <p className="measure text-sm text-ink-muted">{data.note}</p>
          </>
        )}
      </div>
    </Page>
  )
}

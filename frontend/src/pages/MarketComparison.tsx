import { useQuery } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { Page, PageHeader } from '@/components/layout/AppLayout'
import { PriceTable } from '@/components/market/PriceTable'
import { DemoBanner, EmptyState, ErrorState, Skeleton } from '@/components/ui/feedback'
import { Field, Select } from '@/components/ui/form'
import { useCommodities } from '@/hooks/useReference'
import { endpoints } from '@/services/endpoints'
import { commodityLabel, kgPrice } from '@/utils/format'

const MarketBarChart = lazy(() =>
  import('@/components/charts/Charts').then((m) => ({ default: m.MarketBarChart })),
)

export default function MarketComparison() {
  const { t, i18n } = useTranslation()
  const [params, setParams] = useSearchParams()
  const commodities = useCommodities()
  const commodityId = params.get('commodity_id')
    ? Number(params.get('commodity_id'))
    : (commodities.data?.[0]?.id ?? null)

  const compare = useQuery({
    queryKey: ['compare', commodityId],
    queryFn: () => endpoints.compare({ commodity_id: commodityId }),
    enabled: commodityId !== null,
  })
  const items = compare.data?.items ?? []
  // One bar per market: the most common variety is already first per market from the API sort.
  const byMarket = new Map<string, { market: string; price: number; demo: boolean }>()
  for (const p of items)
    if (!byMarket.has(p.market_name))
      byMarket.set(p.market_name, {
        market: p.market_name,
        price: p.modal_price_per_kg,
        demo: p.is_demo,
      })
  const rows = [...byMarket.values()].sort((a, b) => b.price - a.price)

  return (
    <Page>
      <PageHeader title={t('compare.title')} lede={t('compare.lede')}>
        <Field label={t('compare.pick')} className="w-full sm:w-72">
          {(p) => (
            <Select
              {...p}
              value={commodityId ?? ''}
              onChange={(e) => setParams({ commodity_id: e.target.value }, { replace: true })}
            >
              {commodities.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {commodityLabel(c, i18n.language)}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </PageHeader>

      <div className="space-y-6">
        <DemoBanner show={items.some((i) => i.is_demo)} />
        {compare.isLoading && <Skeleton className="h-72" />}
        {compare.isError && (
          <ErrorState error={compare.error} onRetry={() => void compare.refetch()} />
        )}
        {compare.data && rows.length === 0 && <EmptyState>{t('common.noData')}</EmptyState>}
        {rows.length > 0 && (
          <>
            <div className="grid gap-2 text-lg sm:grid-cols-2">
              <p className="border-l-4 border-turmeric pl-3 font-semibold">
                {t('compare.highest', { market: rows[0]!.market, price: kgPrice(rows[0]!.price) })}
              </p>
              <p className="border-l-4 border-leaf pl-3 font-semibold">
                {t('compare.lowest', {
                  market: rows.at(-1)!.market,
                  price: kgPrice(rows.at(-1)!.price),
                })}
              </p>
            </div>
            <Suspense fallback={<Skeleton className="h-72" />}>
              <MarketBarChart rows={rows} label={t('compare.chartLabel')} />
            </Suspense>
            <PriceTable items={items} />
            <p className="measure text-sm text-ink-muted">{t('common.disclaimer')}</p>
          </>
        )}
      </div>
    </Page>
  )
}

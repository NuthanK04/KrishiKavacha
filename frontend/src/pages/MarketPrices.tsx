import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { Page, PageHeader } from '@/components/layout/AppLayout'
import { PriceTable } from '@/components/market/PriceTable'
import { Button } from '@/components/ui/button'
import { DemoBanner, EmptyState, ErrorState, Skeleton } from '@/components/ui/feedback'
import { Field, Input, Select } from '@/components/ui/form'
import { useCommodities, useDistricts, useMarkets } from '@/hooks/useReference'
import { endpoints } from '@/services/endpoints'
import { commodityLabel } from '@/utils/format'

const CATEGORIES = ['vegetable', 'fruit', 'grain', 'pulse', 'oilseed', 'spice', 'other']
const PAGE_SIZE = 25

export default function MarketPrices() {
  const { t, i18n } = useTranslation()
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState(params.get('q') ?? '')
  const num = (k: string) => (params.get(k) ? Number(params.get(k)) : undefined)
  const filters = {
    q: params.get('q') ?? undefined,
    district_id: num('district_id'),
    market_id: num('market_id'),
    commodity_id: num('commodity_id'),
    category: params.get('category') ?? undefined,
    sort: params.get('sort') ?? 'commodity',
    page: num('page') ?? 1,
  }
  const set = (key: string, value: string | number | undefined) => {
    const next = new URLSearchParams(params)
    if (value === undefined || value === '') next.delete(key)
    else next.set(key, String(value))
    if (key !== 'page') next.delete('page')
    setParams(next, { replace: true })
  }

  const districts = useDistricts()
  const markets = useMarkets(filters.district_id ? { district_id: filters.district_id } : {})
  const commodities = useCommodities()
  const prices = useQuery({
    queryKey: ['latest', filters],
    queryFn: () => endpoints.latest({ ...filters, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  })
  const data = prices.data
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1

  return (
    <Page>
      <PageHeader title={t('prices.title')} lede={t('prices.lede')} />

      <form
        role="search"
        className="mb-6 grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-6"
        onSubmit={(e) => {
          e.preventDefault()
          set('q', q.trim())
        }}
      >
        <Field label={t('common.search')} className="col-span-2">
          {(p) => (
            <Input
              {...p}
              type="search"
              value={q}
              placeholder={t('common.searchPlaceholder')}
              onChange={(e) => setQ(e.target.value)}
              onBlur={() => set('q', q.trim())}
            />
          )}
        </Field>
        <Field label={t('common.district')}>
          {(p) => (
            <Select
              {...p}
              value={filters.district_id ?? ''}
              onChange={(e) => set('district_id', e.target.value)}
            >
              <option value="">{t('common.all')}</option>
              {districts.data?.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t('common.market')}>
          {(p) => (
            <Select
              {...p}
              value={filters.market_id ?? ''}
              onChange={(e) => set('market_id', e.target.value)}
            >
              <option value="">{t('common.allMarkets')}</option>
              {markets.data?.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t('common.commodity')}>
          {(p) => (
            <Select
              {...p}
              value={filters.commodity_id ?? filters.category ?? ''}
              onChange={(e) => {
                const v = e.target.value
                const next = new URLSearchParams(params)
                next.delete('commodity_id')
                next.delete('category')
                next.delete('page')
                if (CATEGORIES.includes(v)) next.set('category', v)
                else if (v) next.set('commodity_id', v)
                setParams(next, { replace: true })
              }}
            >
              <option value="">{t('common.allCrops')}</option>
              <optgroup label="—">
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {t(`common.category.${c}`)}
                  </option>
                ))}
              </optgroup>
              <optgroup label={t('common.commodity')}>
                {commodities.data?.map((c) => (
                  <option key={c.id} value={c.id}>
                    {commodityLabel(c, i18n.language)}
                  </option>
                ))}
              </optgroup>
            </Select>
          )}
        </Field>
        <Field label={t('prices.sort')}>
          {(p) => (
            <Select {...p} value={filters.sort} onChange={(e) => set('sort', e.target.value)}>
              <option value="commodity">{t('prices.sortCommodity')}</option>
              <option value="market">{t('prices.sortMarket')}</option>
              <option value="price_desc">{t('prices.sortHigh')}</option>
              <option value="price_asc">{t('prices.sortLow')}</option>
              <option value="date_desc">{t('prices.sortDate')}</option>
            </Select>
          )}
        </Field>
      </form>

      <div className="space-y-4">
        <DemoBanner show={!!data?.items.some((i) => i.is_demo)} />
        {prices.isLoading && (
          <div className="space-y-2">
            {Array.from({ length: 8 }, (_, i) => (
              <Skeleton key={i} className="h-16" />
            ))}
          </div>
        )}
        {prices.isError && (
          <ErrorState error={prices.error} onRetry={() => void prices.refetch()} />
        )}
        {data && data.items.length === 0 && <EmptyState>{t('common.noData')}</EmptyState>}
        {data && data.items.length > 0 && (
          <>
            <p className="text-sm text-ink-muted figures" aria-live="polite">
              {t('prices.count', { count: data.total })}
            </p>
            <div className={prices.isFetching ? 'opacity-60' : undefined}>
              <PriceTable items={data.items} />
            </div>
            {pages > 1 && (
              <nav aria-label="Pagination" className="flex items-center justify-between gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={filters.page <= 1}
                  onClick={() => set('page', filters.page - 1)}
                >
                  {t('common.prev')}
                </Button>
                <span className="text-sm figures">
                  {t('common.page', { page: filters.page, pages })}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={filters.page >= pages}
                  onClick={() => set('page', filters.page + 1)}
                >
                  {t('common.next')}
                </Button>
              </nav>
            )}
            <p className="measure text-sm text-ink-muted">{t('common.disclaimer')}</p>
          </>
        )}
      </div>
    </Page>
  )
}

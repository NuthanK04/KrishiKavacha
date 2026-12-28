import { useQuery } from '@tanstack/react-query'
import { ArrowDownRight, ArrowUpRight, LineChart as LineChartIcon } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { PriceLineChart } from '@/components/charts/Charts'
import { Page, PageHeader } from '@/components/layout/AppLayout'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/disclosure'
import { Badge, EmptyState, ErrorState, Notice, Skeleton } from '@/components/ui/feedback'
import { Field, Select } from '@/components/ui/form'
import { useCommodities, useMarkets } from '@/hooks/useReference'
import { endpoints } from '@/services/endpoints'
import { commodityLabel, kgPrice, shortDate } from '@/utils/format'

const CATEGORIES = ['vegetable', 'fruit', 'grain', 'pulse', 'oilseed', 'spice', 'other'] as const

export default function MarketInsights() {
  const { t, i18n } = useTranslation()
  const [days, setDays] = useState(30)
  const [category, setCategory] = useState('')
  const [direction, setDirection] = useState<'all' | 'up' | 'down'>('all')
  const [marketId, setMarketId] = useState<string>('')
  const [commodityId, setCommodityId] = useState<string>('')

  const anomalies = useQuery({
    queryKey: ['anomalies', days, category],
    queryFn: () =>
      endpoints.anomalies({
        days,
        category: category || undefined,
        exclude_livestock: true,
      }),
  })

  const forecasts = useQuery({
    queryKey: ['forecasts', marketId, commodityId],
    queryFn: () =>
      endpoints.forecasts({
        market_id: marketId ? Number(marketId) : undefined,
        commodity_id: commodityId ? Number(commodityId) : undefined,
      }),
  })

  const markets = useMarkets()
  const commodities = useCommodities(true)

  const spikes = (anomalies.data?.price_spikes ?? []).filter((s) =>
    direction === 'all' ? true : direction === 'up' ? s.change_percent > 0 : s.change_percent < 0,
  )

  const forecastPoints = (forecasts.data?.items ?? []).map((f) => ({
    price_date: f.forecast_date,
    modal_price_per_kg: f.predicted_price_per_kg,
    minimum_price_per_kg: f.lower_bound,
    maximum_price_per_kg: f.upper_bound,
  }))

  return (
    <Page>
      <PageHeader title={t('insights.title')} lede={t('insights.lede')} />

      <Tabs defaultValue="anomalies">
        <TabsList>
          <TabsTrigger value="anomalies">{t('insights.anomaliesTab')}</TabsTrigger>
          <TabsTrigger value="forecasts">{t('insights.forecastsTab')}</TabsTrigger>
        </TabsList>

        <TabsContent value="anomalies" className="space-y-6 pt-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap gap-2" role="group" aria-label={t('insights.filter')}>
              {(['all', 'up', 'down'] as const).map((key) => (
                <Button
                  key={key}
                  type="button"
                  size="sm"
                  variant={direction === key ? 'primary' : 'outline'}
                  onClick={() => setDirection(key)}
                >
                  {t(`insights.dir.${key}`)}
                </Button>
              ))}
            </div>
            <div className="flex flex-wrap gap-3">
              <div className="w-44">
                <Field label={t('common.commodity')}>
                  {(p) => (
                    <Select {...p} value={category} onChange={(e) => setCategory(e.target.value)}>
                      <option value="">{t('common.allCrops')}</option>
                      {CATEGORIES.map((cat) => (
                        <option key={cat} value={cat}>
                          {t(`common.category.${cat}`)}
                        </option>
                      ))}
                    </Select>
                  )}
                </Field>
              </div>
              <div className="w-40">
                <Field label={t('history.range')}>
                  {(p) => (
                    <Select
                      {...p}
                      value={String(days)}
                      onChange={(e) => setDays(Number(e.target.value))}
                    >
                      <option value="7">{t('history.days', { count: 7 })}</option>
                      <option value="30">{t('history.days', { count: 30 })}</option>
                      <option value="90">{t('history.days', { count: 90 })}</option>
                    </Select>
                  )}
                </Field>
              </div>
            </div>
          </div>

          {anomalies.isLoading && (
            <div className="space-y-3">
              <Skeleton className="h-16" />
              <Skeleton className="h-16" />
              <Skeleton className="h-16" />
            </div>
          )}
          {anomalies.isError && (
            <ErrorState error={anomalies.error} onRetry={() => void anomalies.refetch()} />
          )}

          {anomalies.data && (
            <>
              <Notice tone="info">{anomalies.data.note}</Notice>

              <section className="space-y-3">
                <h2 className="text-2xl font-bold text-leaf-dark">
                  {t('insights.spikesTitle')} ({spikes.length})
                </h2>
                {spikes.length === 0 ? (
                  <EmptyState>{t('insights.noSpikes')}</EmptyState>
                ) : (
                  <div className="overflow-x-auto rounded-md border border-rule bg-white">
                    <table className="w-full text-left text-sm">
                      <thead className="border-b border-rule bg-paper text-ink-muted">
                        <tr>
                          <th className="px-4 py-3 font-semibold">{t('common.commodity')}</th>
                          <th className="px-4 py-3 font-semibold">{t('common.market')}</th>
                          <th className="px-4 py-3 font-semibold">{t('common.date')}</th>
                          <th className="px-4 py-3 text-right font-semibold">
                            {t('insights.prevPrice')}
                          </th>
                          <th className="px-4 py-3 text-right font-semibold">
                            {t('insights.newPrice')}
                          </th>
                          <th className="px-4 py-3 text-right font-semibold">
                            {t('history.change')}
                          </th>
                          <th className="px-4 py-3" />
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-rule">
                        {spikes.map((s) => {
                          const isUp = s.change_percent >= 0
                          return (
                            <tr
                              key={`${s.market_id}-${s.commodity_id}-${s.variety}-${s.price_date}`}
                              className="hover:bg-paper/60"
                            >
                              <td className="px-4 py-3 font-semibold text-ink">
                                {commodityLabel(s, i18n.language)}
                                {s.variety && s.variety !== s.commodity_name && (
                                  <span className="ml-1 text-xs font-normal text-ink-muted">
                                    ({s.variety})
                                  </span>
                                )}
                              </td>
                              <td className="px-4 py-3">{s.market_name}</td>
                              <td className="px-4 py-3 whitespace-nowrap figures">
                                {shortDate(s.price_date, i18n.language)}
                              </td>
                              <td className="px-4 py-3 text-right figures text-ink-muted">
                                ₹{kgPrice(s.previous_modal_price_per_kg)}
                              </td>
                              <td className="px-4 py-3 text-right font-bold figures">
                                ₹{kgPrice(s.modal_price_per_kg)}
                              </td>
                              <td className="px-4 py-3 text-right">
                                <Badge tone={isUp ? 'good' : 'bad'} className="gap-0.5 figures">
                                  {isUp ? (
                                    <ArrowUpRight aria-hidden className="size-3.5" />
                                  ) : (
                                    <ArrowDownRight aria-hidden className="size-3.5" />
                                  )}
                                  {isUp ? '+' : ''}
                                  {s.change_percent.toFixed(1)}%
                                </Badge>
                              </td>
                              <td className="px-4 py-3 text-right whitespace-nowrap">
                                <Link
                                  to={`/history?market_id=${s.market_id}&commodity_id=${s.commodity_id}`}
                                  className="text-sm font-semibold text-leaf hover:underline"
                                >
                                  {t('prices.viewHistory')}
                                </Link>
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              <section className="space-y-3 pt-4">
                <h2 className="text-2xl font-bold text-leaf-dark">{t('insights.offersTitle')}</h2>
                {anomalies.data.offer_groups.length === 0 ? (
                  <EmptyState>{t('insights.noOfferGroups')}</EmptyState>
                ) : (
                  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                    {anomalies.data.offer_groups.map((g) => (
                      <div
                        key={`${g.market_id}-${g.commodity_id}`}
                        className="rounded-md border border-rule bg-white p-4 shadow-xs"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <h3 className="font-bold text-ink">
                              {commodityLabel(g, i18n.language)}
                            </h3>
                            <p className="text-sm text-ink-muted">{g.market_name}</p>
                          </div>
                          <Badge tone="bad" className="figures">
                            {g.unusually_low_checks}/{g.total_checks}
                          </Badge>
                        </div>
                        {g.median_percent_below !== null && (
                          <p className="mt-2 text-sm text-ink figures">
                            {t('insights.medianBelow', { pct: g.median_percent_below.toFixed(1) })}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          )}
        </TabsContent>

        <TabsContent value="forecasts" className="space-y-6 pt-6">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('common.market')}>
              {(p) => (
                <Select {...p} value={marketId} onChange={(e) => setMarketId(e.target.value)}>
                  <option value="">{t('common.allMarkets')}</option>
                  {(markets.data ?? []).map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field label={t('common.commodity')}>
              {(p) => (
                <Select {...p} value={commodityId} onChange={(e) => setCommodityId(e.target.value)}>
                  <option value="">{t('common.allCrops')}</option>
                  {(commodities.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>

          {forecasts.isLoading && <Skeleton className="h-64" />}
          {forecasts.isError && (
            <ErrorState error={forecasts.error} onRetry={() => void forecasts.refetch()} />
          )}

          {forecasts.data && (
            <>
              <Notice tone="info">{forecasts.data.note}</Notice>
              {forecasts.data.items.length === 0 ? (
                <EmptyState>
                  <LineChartIcon aria-hidden className="mx-auto mb-2 size-8 text-leaf/60" />
                  <p className="font-medium text-ink">{t('insights.noForecastsTitle')}</p>
                  <p className="mt-1 text-sm">{t('insights.noForecastsBody')}</p>
                </EmptyState>
              ) : (
                <div className="space-y-6">
                  {marketId && commodityId && (
                    <div className="rounded-md border border-rule bg-white p-4">
                      <PriceLineChart
                        points={forecastPoints}
                        lang={i18n.language}
                        label={t('insights.forecastsTab')}
                      />
                    </div>
                  )}
                  <div className="overflow-x-auto rounded-md border border-rule bg-white">
                    <table className="w-full text-left text-sm">
                      <thead className="border-b border-rule bg-paper text-ink-muted">
                        <tr>
                          <th className="px-4 py-3 font-semibold">{t('common.commodity')}</th>
                          <th className="px-4 py-3 font-semibold">{t('common.market')}</th>
                          <th className="px-4 py-3 font-semibold">{t('common.date')}</th>
                          <th className="px-4 py-3 text-right font-semibold">
                            {t('insights.predicted')}
                          </th>
                          <th className="px-4 py-3 text-right font-semibold">
                            {t('insights.range')}
                          </th>
                          <th className="px-4 py-3 font-semibold">{t('insights.model')}</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-rule">
                        {forecasts.data.items.map((f) => (
                          <tr
                            key={`${f.market_id}-${f.commodity_id}-${f.forecast_date}-${f.horizon_days}`}
                          >
                            <td className="px-4 py-3 font-semibold">
                              {commodityLabel(f, i18n.language)}
                            </td>
                            <td className="px-4 py-3">{f.market_name}</td>
                            <td className="px-4 py-3 whitespace-nowrap figures">
                              {shortDate(f.forecast_date, i18n.language)}
                            </td>
                            <td className="px-4 py-3 text-right font-bold figures">
                              ₹{kgPrice(f.predicted_price_per_kg)}/kg
                            </td>
                            <td className="px-4 py-3 text-right text-ink-muted figures">
                              {f.lower_bound !== null && f.upper_bound !== null
                                ? `₹${kgPrice(f.lower_bound)} – ₹${kgPrice(f.upper_bound)}`
                                : '—'}
                            </td>
                            <td className="px-4 py-3">
                              <Badge>{f.model_version}</Badge>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </TabsContent>
      </Tabs>
    </Page>
  )
}

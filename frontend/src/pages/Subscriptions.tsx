import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CropMarketPicker } from '@/components/market/CropMarketPicker'
import { Freshness, Trend } from '@/components/market/PriceBits'
import { Button } from '@/components/ui/button'
import { Badge, EmptyState, ErrorState, Notice, Skeleton } from '@/components/ui/feedback'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import type { Price, Subscription } from '@/types/api'
import { commodityLabel, kgPrice } from '@/utils/format'

/** The farmer's followed crops with their latest prices, plus add/pause/remove. */
export default function Subscriptions() {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const subs = useQuery({ queryKey: ['subscriptions'], queryFn: endpoints.subscriptions })
  const marketIds = [...new Set(subs.data?.map((s) => s.market_id) ?? [])]
  const prices = useQuery({
    queryKey: ['sub-prices', marketIds],
    queryFn: async () =>
      (
        await Promise.all(
          marketIds.map((id) => endpoints.latest({ market_id: id, page_size: 100 })),
        )
      ).flatMap((p) => p.items),
    enabled: marketIds.length > 0,
  })
  const priceFor = (s: Subscription): Price | undefined =>
    prices.data?.find((p) => p.market_id === s.market_id && p.commodity_id === s.commodity_id)

  const [commodityId, setCommodityId] = useState<number | null>(null)
  const [marketId, setMarketId] = useState<number | null>(null)
  const refresh = () => qc.invalidateQueries({ queryKey: ['subscriptions'] })
  const add = useMutation({
    mutationFn: () => endpoints.addSubscription(commodityId!, marketId!),
    onSuccess: () => {
      setCommodityId(null)
      setMarketId(null)
      void refresh()
    },
  })
  const toggle = useMutation({
    mutationFn: (s: Subscription) => endpoints.toggleSubscription(s.id, !s.is_active),
    onSuccess: refresh,
  })
  const remove = useMutation({
    mutationFn: (id: number) => endpoints.removeSubscription(id),
    onSuccess: refresh,
  })

  return (
    <section aria-labelledby="following" className="space-y-5">
      <h2 id="following" className="text-2xl font-bold">
        {t('dashboard.following')}
      </h2>
      {subs.isLoading && <Skeleton className="h-32" />}
      {subs.isError && <ErrorState error={subs.error} onRetry={() => void subs.refetch()} />}
      {subs.data?.length === 0 && <EmptyState>{t('dashboard.emptyFollowing')}</EmptyState>}
      {!!subs.data?.length && (
        <ul className="divide-y divide-rule border-y border-rule">
          {subs.data.map((s) => {
            const p = priceFor(s)
            return (
              <li
                key={s.id}
                className="grid gap-3 py-4 sm:grid-cols-[1fr_auto_auto] sm:items-center"
              >
                <div>
                  <p className="text-lg font-semibold">
                    {commodityLabel(
                      { name: s.commodity_name, kannada_name: s.commodity_kannada_name },
                      i18n.language,
                    )}{' '}
                    {!s.is_active && <Badge>{t('dashboard.paused')}</Badge>}
                  </p>
                  <p className="text-sm text-ink-muted">
                    {s.market_name}, {s.district_name}
                  </p>
                </div>
                <div className="sm:text-right">
                  {p ? (
                    <>
                      <p className="text-2xl font-bold text-leaf-dark figures">
                        ₹{kgPrice(p.modal_price_per_kg)}
                        <span className="text-sm font-normal text-ink-muted">
                          {t('common.perKg')}
                        </span>
                      </p>
                      <p className="text-sm">
                        <Freshness price={p} /> <Trend price={p} />
                      </p>
                    </>
                  ) : prices.isLoading ? (
                    <Skeleton className="h-10 w-24" />
                  ) : (
                    <p className="text-sm text-ink-muted">{t('common.noData')}</p>
                  )}
                </div>
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" onClick={() => toggle.mutate(s)}>
                    {s.is_active ? t('dashboard.pause') : t('dashboard.resume')}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-alert"
                    onClick={() => remove.mutate(s.id)}
                  >
                    {t('common.remove')}
                  </Button>
                </div>
              </li>
            )
          })}
        </ul>
      )}

      <div className="rounded-md border-2 border-rule bg-white p-4">
        <h3 className="mb-3 font-bold">{t('dashboard.follow')}</h3>
        <CropMarketPicker
          commodityId={commodityId}
          marketId={marketId}
          onCommodity={(id) => {
            setCommodityId(id)
            setMarketId(null)
          }}
          onMarket={setMarketId}
        />
        {add.isError && (
          <Notice tone="error" className="mt-3">
            {errorMessage(add.error)}
          </Notice>
        )}
        <Button
          className="mt-4"
          disabled={!commodityId || !marketId || add.isPending}
          onClick={() => add.mutate()}
        >
          {t('dashboard.add')}
        </Button>
      </div>
    </section>
  )
}

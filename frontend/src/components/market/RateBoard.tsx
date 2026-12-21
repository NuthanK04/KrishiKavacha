import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useMarkets } from '@/hooks/useReference'
import { endpoints } from '@/services/endpoints'
import { commodityLabel, kgPrice, shortDate } from '@/utils/format'
import { Trend } from './PriceBits'

/**
 * The home hero: an APMC rate board, the painted board every mandi displays.
 * Big yellow figures, the market name and an unmissable report date.
 */
export function RateBoard() {
  const { t, i18n } = useTranslation()
  const markets = useMarkets()
  const [marketId, setMarketId] = useState<number | null>(null)
  const selected = marketId ?? markets.data?.[0]?.id ?? null
  const market = markets.data?.find((m) => m.id === selected)

  const prices = useQuery({
    queryKey: ['board', selected],
    queryFn: () => endpoints.latest({ market_id: selected, page_size: 8, sort: 'commodity' }),
    enabled: selected !== null,
  })
  const items = prices.data?.items ?? []
  const asOf = prices.data?.data_as_of
  const isDemo = items.some((i) => i.is_demo)

  return (
    <section
      aria-labelledby="board-title"
      className="relative overflow-hidden rounded-md bg-board text-chalk shadow-[inset_0_0_0_6px_#0d2f1a,inset_0_0_0_8px_#3d6b4d]"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-board-line px-5 pt-5 pb-4 sm:px-7">
        <div>
          <h2 id="board-title" className="text-2xl font-bold text-white sm:text-[1.7rem]">
            {market ? (
              t('home.boardTitle', { market: market.name })
            ) : (
              <span className="opacity-60">APMC</span>
            )}
          </h2>
          {asOf && (
            <p className="mt-1 text-[0.95rem] text-turmeric">
              {t('home.boardAsOf', { date: shortDate(asOf, i18n.language) })}
            </p>
          )}
        </div>
        {markets.data && markets.data.length > 1 && (
          <label className="text-sm">
            <span className="sr-only">{t('home.boardMarket')}</span>
            <select
              value={selected ?? ''}
              onChange={(e) => setMarketId(Number(e.target.value))}
              className="min-h-11 rounded-sm border border-board-line bg-[#0d2f1a] px-2 text-chalk"
            >
              {markets.data.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {isDemo && (
        <p className="border-b border-board-line bg-turmeric px-5 py-2 text-sm font-bold text-ink sm:px-7">
          {t('common.demoBanner')}
        </p>
      )}

      <div className="px-5 py-3 sm:px-7" aria-busy={prices.isLoading || markets.isLoading}>
        {(prices.isLoading || markets.isLoading) && (
          <ul className="divide-y divide-board-line">
            {Array.from({ length: 6 }, (_, i) => (
              <li key={i} className="flex h-14 items-center justify-between">
                <span className="h-4 w-28 rounded-sm bg-board-line" />
                <span className="h-6 w-16 rounded-sm bg-board-line" />
              </li>
            ))}
          </ul>
        )}
        {!prices.isLoading && !markets.isLoading && items.length === 0 && (
          <p className="py-10 text-center text-chalk/80">{t('home.boardEmpty')}</p>
        )}
        {items.length > 0 && (
          <ul className="divide-y divide-dashed divide-board-line">
            {items.map((p) => (
              <li key={p.id} className="grid grid-cols-[1fr_auto] items-center gap-x-4 py-2.5">
                <div className="min-w-0">
                  <p className="truncate text-lg font-semibold text-white">
                    {commodityLabel(p, i18n.language)}
                  </p>
                  <p className="truncate text-sm text-chalk/70">
                    {[p.variety, p.grade].filter(Boolean).join(', ')}
                    {p.freshness.is_stale &&
                      ` · ${t('common.stale', { age: p.freshness.age_days })}`}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-[1.9rem] leading-none font-bold text-turmeric figures">
                    <span className="mr-0.5 align-top text-lg">₹</span>
                    {kgPrice(p.modal_price_per_kg)}
                    <span className="ml-1 text-base font-semibold text-chalk/80">
                      {t('common.perKg')}
                    </span>
                  </p>
                  <div className="mt-1 [&_*]:!text-chalk/80">
                    <Trend price={p} />
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-board-line px-5 py-3 text-sm text-chalk/75 sm:px-7">
        <span>
          {t('common.source')}: {isDemo ? 'DEMO' : 'AGMARKNET'}
        </span>
        <Link
          to={selected ? `/prices?market_id=${selected}` : '/prices'}
          className="font-semibold text-turmeric underline underline-offset-4"
        >
          {t('home.boardMore')}
        </Link>
      </div>
    </section>
  )
}

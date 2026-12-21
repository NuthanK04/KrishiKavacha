import { LineChart } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import type { Price } from '@/types/api'
import { commodityLabel, kgPrice } from '@/utils/format'
import { Freshness, Trend } from './PriceBits'

/** Table on wide screens, stacked rows on phones. Per-kg price leads; source unit is kept. */
export function PriceTable({ items }: { items: Price[] }) {
  const { t, i18n } = useTranslation()
  return (
    <>
      <table className="hidden w-full border-collapse text-left md:table">
        <thead>
          <tr className="border-b-2 border-ink text-sm text-ink-muted">
            <th scope="col" className="py-2 pr-3 font-semibold">
              {t('common.commodity')}
            </th>
            <th scope="col" className="py-2 pr-3 font-semibold">
              {t('common.market')}
            </th>
            <th scope="col" className="py-2 pr-3 text-right font-semibold">
              {t('common.modal')}
            </th>
            <th scope="col" className="py-2 pr-3 text-right font-semibold">
              {t('common.min')} – {t('common.max')}
            </th>
            <th scope="col" className="py-2 pr-3 font-semibold">
              {t('common.date')}
            </th>
            <th scope="col" className="py-2 font-semibold">
              <span className="sr-only">{t('prices.viewHistory')}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((p) => (
            <tr key={p.id} className="border-b border-rule align-top">
              <td className="py-3 pr-3">
                <p className="font-semibold">{commodityLabel(p, i18n.language)}</p>
                <p className="text-sm text-ink-muted">
                  {[p.variety, p.grade].filter(Boolean).join(', ')}
                </p>
              </td>
              <td className="py-3 pr-3">
                <p>{p.market_name}</p>
                <p className="text-sm text-ink-muted">{p.district_name}</p>
              </td>
              <td className="py-3 pr-3 text-right">
                <p className="text-xl font-bold text-leaf-dark figures">
                  ₹{kgPrice(p.modal_price_per_kg)}
                  <span className="text-sm font-normal text-ink-muted">{t('common.perKg')}</span>
                </p>
                <Trend price={p} />
              </td>
              <td className="py-3 pr-3 text-right text-ink-muted figures">
                ₹{kgPrice(p.minimum_price_per_kg)} – ₹{kgPrice(p.maximum_price_per_kg)}
                {p.original_unit === 'rs/quintal' && (
                  <p className="text-xs">{t('prices.originalUnit', { value: p.modal_price })}</p>
                )}
              </td>
              <td className="py-3 pr-3 text-sm">
                <Freshness price={p} />
                <p className="text-xs text-ink-muted">{p.source}</p>
              </td>
              <td className="py-3">
                <Link
                  to={`/history?market_id=${p.market_id}&commodity_id=${p.commodity_id}`}
                  className="inline-flex min-h-10 items-center gap-1 text-sm font-semibold text-leaf underline-offset-4 hover:underline"
                >
                  <LineChart aria-hidden className="size-4" /> {t('prices.viewHistory')}
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <ul className="divide-y divide-rule border-y border-rule md:hidden">
        {items.map((p) => (
          <li key={p.id} className="py-3">
            <Link
              to={`/history?market_id=${p.market_id}&commodity_id=${p.commodity_id}`}
              className="grid grid-cols-[1fr_auto] gap-x-3"
            >
              <div className="min-w-0">
                <p className="font-semibold">{commodityLabel(p, i18n.language)}</p>
                <p className="truncate text-sm text-ink-muted">
                  {p.market_name}
                  {p.variety && `, ${p.variety}`}
                </p>
                <p className="mt-1 text-sm">
                  <Freshness price={p} />
                </p>
              </div>
              <div className="text-right">
                <p className="text-2xl font-bold text-leaf-dark figures">
                  ₹{kgPrice(p.modal_price_per_kg)}
                </p>
                <p className="text-xs text-ink-muted">{t('common.perKg')}</p>
                <Trend price={p} />
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </>
  )
}

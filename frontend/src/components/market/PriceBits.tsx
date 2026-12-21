import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Badge } from '@/components/ui/feedback'
import type { Price } from '@/types/api'
import { shortDate } from '@/utils/format'

/** Shows the report date; flags stale or demo data so it is never mistaken for today's price. */
export function Freshness({
  price,
}: {
  price: Pick<Price, 'price_date' | 'freshness' | 'is_demo'>
}) {
  const { t, i18n } = useTranslation()
  const { freshness } = price
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <time dateTime={price.price_date} className="figures">
        {freshness.is_today
          ? t('common.today')
          : freshness.age_days === 1
            ? t('common.yesterday')
            : shortDate(price.price_date, i18n.language)}
      </time>
      {freshness.is_stale && (
        <Badge tone="stale">{t('common.stale', { age: freshness.age_days })}</Badge>
      )}
      {price.is_demo && <Badge tone="demo">{t('common.demoBadge')}</Badge>}
    </span>
  )
}

export function Trend({ price }: { price: Pick<Price, 'trend' | 'change_percent'> }) {
  const { t } = useTranslation()
  const pct = price.change_percent === null ? '' : Math.abs(price.change_percent).toFixed(1)
  const map = {
    up: { Icon: ArrowUpRight, cls: 'text-leaf' },
    down: { Icon: ArrowDownRight, cls: 'text-alert' },
    flat: { Icon: Minus, cls: 'text-ink-muted' },
    unknown: { Icon: null, cls: 'text-ink-muted' },
  }[price.trend]
  return (
    <span className={`inline-flex items-center gap-0.5 text-sm font-semibold figures ${map.cls}`}>
      {map.Icon && <map.Icon aria-hidden className="size-4" />}
      {t(`prices.trend.${price.trend}`, { pct })}
    </span>
  )
}

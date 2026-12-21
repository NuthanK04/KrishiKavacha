import { useMutation } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Page, PageHeader } from '@/components/layout/AppLayout'
import { Button } from '@/components/ui/button'
import { Badge, Notice } from '@/components/ui/feedback'
import { Field, Input, Select } from '@/components/ui/form'
import { useCommodities, useMarkets } from '@/hooks/useReference'
import { cn } from '@/lib/utils'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import { commodityLabel, rupees, shortDate } from '@/utils/format'

interface Row {
  market_id: number
  transportation_cost: number
  commission_percent: number
  market_fees: number
}

export default function BestMarket() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const commodities = useCommodities()
  const [commodityId, setCommodityId] = useState<number | null>(null)
  const [quantity, setQuantity] = useState(500)
  const [rows, setRows] = useState<Row[]>([])
  const markets = useMarkets(commodityId ? { commodity_id: commodityId } : {})
  const compare = useMutation({ mutationFn: endpoints.bestMarket })
  const unused = markets.data?.filter((m) => !rows.some((r) => r.market_id === m.id)) ?? []
  const name = (id: number) => markets.data?.find((m) => m.id === id)?.name ?? `#${id}`

  const updateRow = (i: number, patch: Partial<Row>) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)))
  const submit = () => {
    if (!commodityId) return
    compare.mutate({ commodity_id: commodityId, quantity_kg: quantity, candidates: rows })
  }

  return (
    <Page>
      <PageHeader title={t('best.title')} lede={t('best.lede')} />
      <div className="grid gap-10 lg:grid-cols-[minmax(0,30rem)_1fr]">
        <div className="space-y-5">
          <Field label={t('common.commodity')}>
            {(p) => (
              <Select
                {...p}
                value={commodityId ?? ''}
                onChange={(e) => {
                  setCommodityId(e.target.value ? Number(e.target.value) : null)
                  setRows([])
                  compare.reset()
                }}
              >
                <option value="">{t('common.choose')}</option>
                {commodities.data?.map((c) => (
                  <option key={c.id} value={c.id}>
                    {commodityLabel(c, lang)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t('common.quantity')}>
            {(p) => (
              <Input
                {...p}
                type="number"
                inputMode="decimal"
                min={1}
                value={quantity}
                onChange={(e) => setQuantity(Number(e.target.value))}
              />
            )}
          </Field>

          {rows.map((row, i) => (
            <fieldset key={row.market_id} className="rounded-md border-2 border-rule bg-white p-4">
              <legend className="flex items-center gap-2 px-1 font-semibold">
                {t('best.costsFor', { market: name(row.market_id) })}
              </legend>
              <div className="grid gap-3 sm:grid-cols-3 sm:items-end">
                <Field label={t('check.transport')}>
                  {(p) => (
                    <Input
                      {...p}
                      type="number"
                      inputMode="decimal"
                      min={0}
                      value={row.transportation_cost}
                      onChange={(e) =>
                        updateRow(i, { transportation_cost: Number(e.target.value) })
                      }
                    />
                  )}
                </Field>
                <Field label={t('check.commission')}>
                  {(p) => (
                    <Input
                      {...p}
                      type="number"
                      inputMode="decimal"
                      min={0}
                      max={100}
                      value={row.commission_percent}
                      onChange={(e) => updateRow(i, { commission_percent: Number(e.target.value) })}
                    />
                  )}
                </Field>
                <Field label={t('check.fees')}>
                  {(p) => (
                    <Input
                      {...p}
                      type="number"
                      inputMode="decimal"
                      min={0}
                      value={row.market_fees}
                      onChange={(e) => updateRow(i, { market_fees: Number(e.target.value) })}
                    />
                  )}
                </Field>
              </div>
              <Button
                variant="link"
                size="sm"
                className="mt-2 text-alert"
                onClick={() => setRows((rs) => rs.filter((_, j) => j !== i))}
              >
                <Trash2 aria-hidden /> {t('common.remove')}
              </Button>
            </fieldset>
          ))}

          {commodityId && unused.length > 0 && (
            <Field label={t('best.addMarket')}>
              {(p) => (
                <Select
                  {...p}
                  value=""
                  onChange={(e) =>
                    e.target.value &&
                    setRows((rs) => [
                      ...rs,
                      {
                        market_id: Number(e.target.value),
                        transportation_cost: 0,
                        commission_percent: 0,
                        market_fees: 0,
                      },
                    ])
                  }
                >
                  <option value="">{t('common.choose')}</option>
                  {unused.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
          {rows.length === 0 && commodityId && (
            <p className="text-sm text-ink-muted">
              <Plus aria-hidden className="mr-1 inline size-4" />
              {t('best.noMarkets')}
            </p>
          )}

          <Button
            size="lg"
            className="w-full"
            disabled={!commodityId || quantity <= 0 || compare.isPending}
            onClick={submit}
          >
            {compare.isPending ? t('common.loading') : t('best.submit')}
          </Button>
        </div>

        <div aria-live="polite" className="space-y-4">
          {compare.isError && <Notice tone="error">{errorMessage(compare.error)}</Notice>}
          {compare.data && (
            <>
              <p className="border-l-4 border-turmeric pl-4 text-xl font-semibold">
                {compare.data.recommendation}
              </p>
              {compare.data.options.some((o) => o.is_demo) && (
                <Notice tone="warning">{t('common.demoBanner')}</Notice>
              )}
              <ol className="divide-y divide-rule border-y-2 border-leaf-dark">
                {compare.data.options.map((o) => (
                  <li
                    key={o.market_id}
                    className={cn(
                      'grid grid-cols-[auto_1fr_auto] items-start gap-4 py-4',
                      o.rank === 1 && 'bg-leaf-light/50',
                    )}
                  >
                    <span
                      className={cn(
                        'flex size-10 items-center justify-center rounded-full font-bold figures',
                        o.rank === 1 ? 'bg-turmeric text-ink' : 'border-2 border-rule',
                      )}
                    >
                      {o.rank}
                    </span>
                    <div className="min-w-0">
                      <p className="text-lg font-bold">
                        {o.market_name}{' '}
                        <span className="text-sm font-normal text-ink-muted">
                          {o.district_name !== o.market_name && o.district_name}
                        </span>
                      </p>
                      <p className="text-sm text-ink-muted figures">
                        ₹{o.reported_price_per_kg}/kg · {shortDate(o.price_date, lang)}{' '}
                        {o.is_stale && (
                          <Badge tone="stale">{t('common.stale', { age: o.age_days })}</Badge>
                        )}{' '}
                        {o.is_demo && <Badge tone="demo">{t('common.demoBadge')}</Badge>}
                      </p>
                      <p className="mt-1 text-sm figures">
                        {t('best.gross')} {rupees(o.gross_revenue, lang)}
                        {o.costs_provided
                          ? ` − ${rupees(o.transportation_cost + o.commission + o.market_fees + o.other_costs, lang)}`
                          : ` · ${t('best.noCosts')}`}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-xs text-ink-muted">{t('best.net')}</p>
                      <p className="text-xl font-bold text-leaf-dark figures">
                        {rupees(o.estimated_net_earnings, lang, 0)}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
              {compare.data.unavailable_market_ids.length > 0 && (
                <p className="text-sm text-ink-muted">
                  {t('best.unavailable', {
                    markets: compare.data.unavailable_market_ids.map(name).join(', '),
                  })}
                </p>
              )}
              <p className="text-sm text-ink-muted">{compare.data.disclaimer}</p>
            </>
          )}
        </div>
      </div>
    </Page>
  )
}

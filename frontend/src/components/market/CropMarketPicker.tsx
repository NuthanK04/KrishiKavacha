import { useTranslation } from 'react-i18next'
import { Field, Select } from '@/components/ui/form'
import { useCommodities, useMarkets } from '@/hooks/useReference'
import { commodityLabel } from '@/utils/format'

interface Props {
  commodityId: number | null
  marketId: number | null
  onCommodity: (id: number | null) => void
  onMarket: (id: number | null) => void
  commodityError?: string
  marketError?: string
  allowAll?: boolean
  className?: string
}

/** Crop first, then only the markets that report that crop. */
export function CropMarketPicker({
  commodityId,
  marketId,
  onCommodity,
  onMarket,
  commodityError,
  marketError,
  allowAll,
  className,
}: Props) {
  const { t, i18n } = useTranslation()
  const commodities = useCommodities()
  const markets = useMarkets(commodityId ? { commodity_id: commodityId } : {})

  return (
    <div className={className ?? 'grid gap-4 sm:grid-cols-2'}>
      <Field label={t('common.commodity')} error={commodityError}>
        {(props) => (
          <Select
            {...props}
            value={commodityId ?? ''}
            onChange={(e) => {
              onCommodity(e.target.value ? Number(e.target.value) : null)
            }}
          >
            <option value="">{allowAll ? t('common.allCrops') : t('common.choose')}</option>
            {commodities.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {commodityLabel(c, i18n.language)}
                {i18n.language !== 'en' && commodityLabel(c, i18n.language) !== c.name
                  ? ` (${c.name})`
                  : ''}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Field label={t('common.market')} error={marketError}>
        {(props) => (
          <Select
            {...props}
            value={marketId ?? ''}
            onChange={(e) => onMarket(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">{allowAll ? t('common.allMarkets') : t('common.choose')}</option>
            {markets.data?.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
                {m.district_name !== m.name ? ` (${m.district_name})` : ''}
              </option>
            ))}
          </Select>
        )}
      </Field>
    </div>
  )
}

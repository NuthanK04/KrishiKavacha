import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { useForm, useWatch } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Notice } from '@/components/ui/feedback'
import { Field, Input } from '@/components/ui/form'
import { offerSchema, type OfferInput, type OfferValues } from '@/schemas/forms'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import { CropMarketPicker } from './CropMarketPicker'
import { OfferResult } from './OfferResult'

export function OfferForm({
  compact = false,
  defaults,
}: {
  compact?: boolean
  defaults?: Partial<OfferInput>
}) {
  const { t } = useTranslation()
  const form = useForm<OfferInput, unknown, OfferValues>({
    resolver: zodResolver(offerSchema),
    defaultValues: {
      quantity_kg: 500,
      transportation_cost: 0,
      commission_percent: 0,
      market_fees: 0,
      other_costs: 0,
      ...defaults,
    },
  })
  const {
    register,
    handleSubmit,
    control,
    setValue,
    formState: { errors },
  } = form
  const check = useMutation({ mutationFn: endpoints.verifyOffer })
  const commodityId = useWatch({ control, name: 'commodity_id' }) as number | undefined
  const marketId = useWatch({ control, name: 'market_id' }) as number | undefined

  const onSubmit = handleSubmit((values) => check.mutate({ ...values, save: true }))

  return (
    <div className="space-y-6">
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <CropMarketPicker
          commodityId={commodityId ? Number(commodityId) : null}
          marketId={marketId ? Number(marketId) : null}
          onCommodity={(id) => {
            setValue('commodity_id', id ?? undefined, { shouldValidate: !!errors.commodity_id })
            setValue('market_id', undefined)
          }}
          onMarket={(id) =>
            setValue('market_id', id ?? undefined, { shouldValidate: !!errors.market_id })
          }
          commodityError={errors.commodity_id?.message}
          marketError={errors.market_id?.message}
          className={compact ? 'grid gap-4' : undefined}
        />
        <div className="grid gap-4 sm:grid-cols-2 sm:items-end">
          <Field label={t('check.offered')} error={errors.offered_price_per_kg?.message}>
            {(p) => (
              <Input
                {...p}
                type="number"
                inputMode="decimal"
                step="0.01"
                min="0"
                placeholder="8"
                {...register('offered_price_per_kg')}
              />
            )}
          </Field>
          <Field label={t('common.quantity')} error={errors.quantity_kg?.message}>
            {(p) => (
              <Input
                {...p}
                type="number"
                inputMode="decimal"
                min="0"
                {...register('quantity_kg')}
              />
            )}
          </Field>
        </div>

        {!compact && (
          <fieldset className="rounded-md border-2 border-rule p-4">
            <legend className="px-1 font-semibold">{t('check.costsTitle')}</legend>
            <p className="mb-3 text-sm text-ink-muted">{t('check.costsHint')}</p>
            <div className="grid gap-4 sm:grid-cols-2 sm:items-end">
              <Field label={t('check.transport')} error={errors.transportation_cost?.message}>
                {(p) => (
                  <Input
                    {...p}
                    type="number"
                    inputMode="decimal"
                    min="0"
                    {...register('transportation_cost')}
                  />
                )}
              </Field>
              <Field label={t('check.commission')} error={errors.commission_percent?.message}>
                {(p) => (
                  <Input
                    {...p}
                    type="number"
                    inputMode="decimal"
                    min="0"
                    max="100"
                    step="0.1"
                    {...register('commission_percent')}
                  />
                )}
              </Field>
              <Field label={t('check.fees')} error={errors.market_fees?.message}>
                {(p) => (
                  <Input
                    {...p}
                    type="number"
                    inputMode="decimal"
                    min="0"
                    {...register('market_fees')}
                  />
                )}
              </Field>
              <Field label={t('check.other')} error={errors.other_costs?.message}>
                {(p) => (
                  <Input
                    {...p}
                    type="number"
                    inputMode="decimal"
                    min="0"
                    {...register('other_costs')}
                  />
                )}
              </Field>
            </div>
          </fieldset>
        )}

        <Button type="submit" size="lg" className="w-full sm:w-auto" disabled={check.isPending}>
          {check.isPending
            ? t('common.loading')
            : compact
              ? t('home.quickSubmit')
              : t('check.submit')}
        </Button>
      </form>

      {check.isError && <Notice tone="error">{errorMessage(check.error)}</Notice>}
      {check.data && (
        <OfferResult
          result={check.data}
          ids={{ commodity_id: Number(commodityId), market_id: Number(marketId) }}
        />
      )}
    </div>
  )
}

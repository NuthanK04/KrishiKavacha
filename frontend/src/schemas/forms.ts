import { z } from 'zod'

const money = z.coerce.number().min(0, 'Cannot be negative').max(100_000_000).default(0)

export const offerSchema = z.object({
  commodity_id: z.coerce.number({ error: 'Choose a crop' }).int().positive('Choose a crop'),
  market_id: z.coerce.number({ error: 'Choose a market' }).int().positive('Choose a market'),
  quantity_kg: z.coerce.number().positive('Enter the quantity in kg').max(10_000_000),
  offered_price_per_kg: z.coerce.number().positive('Enter the offered price per kg').max(100_000),
  transportation_cost: money,
  commission_percent: z.coerce.number().min(0).max(100, 'Must be 100 or less').default(0),
  market_fees: money,
  other_costs: money,
})
export type OfferInput = z.input<typeof offerSchema>
export type OfferValues = z.output<typeof offerSchema>

export const indianMobile = z
  .string()
  .transform((v) => v.replace(/\D/g, '').replace(/^(91|0)(?=\d{10}$)/, ''))
  .refine((v) => /^[6-9]\d{9}$/.test(v), 'Enter a valid 10-digit mobile number')

export const registerSchema = z.object({
  full_name: z.string().trim().min(1, 'Enter your name').max(120),
  phone_number: indianMobile,
  district_id: z.coerce
    .number()
    .int()
    .positive()
    .optional()
    .or(z.literal('').transform(() => undefined)),
  village: z.string().max(120).optional(),
  preferred_language: z.enum(['kn', 'hi', 'en']),
  sms_consent: z.boolean(),
})
export type RegisterInput = z.input<typeof registerSchema>
export type RegisterValues = z.output<typeof registerSchema>

export const otpSchema = z.object({
  code: z.string().regex(/^\d{4,8}$/, 'Enter the code from the SMS'),
})

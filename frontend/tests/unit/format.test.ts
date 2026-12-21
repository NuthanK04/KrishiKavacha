import { describe, expect, it } from 'vitest'
import { indianMobile, offerSchema, registerSchema } from '@/schemas/forms'
import { commodityLabel, kgPrice, rupees, shortDate } from '@/utils/format'

describe('format', () => {
  it('uses Indian digit grouping for rupees', () => {
    expect(rupees(123456, 'en')).toBe('₹1,23,456')
    expect(rupees(7522.5, 'en')).toBe('₹7,522.50')
    expect(rupees(null)).toBe('—')
  })

  it('formats per-kg prices compactly', () => {
    expect(kgPrice(22)).toBe('22')
    expect(kgPrice(18.5)).toBe('18.50')
    expect(kgPrice(null)).toBe('—')
  })

  it('formats ISO dates without timezone drift', () => {
    expect(shortDate('2026-12-19', 'en')).toBe('19 Dec 2026')
  })

  it('picks the commodity name for the language', () => {
    const c = { name: 'Tomato', kannada_name: 'ಟೊಮೇಟೊ', hindi_name: 'टमाटर' }
    expect(commodityLabel(c, 'kn')).toBe('ಟೊಮೇಟೊ')
    expect(commodityLabel(c, 'hi')).toBe('टमाटर')
    expect(commodityLabel(c, 'en')).toBe('Tomato')
    expect(commodityLabel({ name: 'Ragi', kannada_name: null }, 'kn')).toBe('Ragi')
  })
})

describe('form validation', () => {
  it('normalises Indian mobile numbers', () => {
    expect(indianMobile.parse('+91 98765 43210')).toBe('9876543210')
    expect(indianMobile.parse('09876543210')).toBe('9876543210')
    expect(indianMobile.safeParse('12345').success).toBe(false)
    expect(indianMobile.safeParse('5876543210').success).toBe(false)
  })

  it('requires crop, market, quantity and offer for an offer check', () => {
    const r = offerSchema.safeParse({ quantity_kg: 0, offered_price_per_kg: '' })
    expect(r.success).toBe(false)
    const paths = r.error!.issues.map((i) => i.path[0])
    expect(paths).toEqual(
      expect.arrayContaining(['commodity_id', 'market_id', 'quantity_kg', 'offered_price_per_kg']),
    )
  })

  it('accepts a valid offer and defaults costs to zero', () => {
    const v = offerSchema.parse({
      commodity_id: '1',
      market_id: '2',
      quantity_kg: '500',
      offered_price_per_kg: '8',
    })
    expect(v).toMatchObject({
      commodity_id: 1,
      market_id: 2,
      quantity_kg: 500,
      offered_price_per_kg: 8,
      transportation_cost: 0,
    })
  })

  it('rejects commission above 100%', () => {
    expect(
      offerSchema.safeParse({
        commodity_id: 1,
        market_id: 1,
        quantity_kg: 1,
        offered_price_per_kg: 1,
        commission_percent: 120,
      }).success,
    ).toBe(false)
  })

  it('validates registration', () => {
    expect(
      registerSchema.safeParse({
        full_name: '',
        phone_number: '9876543210',
        preferred_language: 'kn',
        sms_consent: true,
      }).success,
    ).toBe(false)
    expect(
      registerSchema.parse({
        full_name: 'Asha',
        phone_number: '98765 43210',
        preferred_language: 'kn',
        sms_consent: true,
        district_id: '',
      }).district_id,
    ).toBeUndefined()
  })
})

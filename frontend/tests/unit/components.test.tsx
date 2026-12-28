import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { VoiceAssistant } from '@/components/farmer/VoiceAssistant'
import { AppLayout } from '@/components/layout/AppLayout'
import { LanguageSwitcher } from '@/components/layout/LanguageSwitcher'
import { OfferForm } from '@/components/market/OfferForm'
import { PriceTable } from '@/components/market/PriceTable'
import { DemoBanner, ErrorState } from '@/components/ui/feedback'
import i18n from '@/lib/i18n'
import MarketInsights from '@/pages/MarketInsights'
import { endpoints } from '@/services/endpoints'
import type { OfferCheck } from '@/types/api'
import { price, renderWithProviders } from './helpers'

vi.mock('@/services/endpoints', () => ({
  endpoints: {
    commodities: vi.fn(),
    markets: vi.fn(),
    verifyOffer: vi.fn(),
    createReport: vi.fn(),
    anomalies: vi.fn(),
    forecasts: vi.fn(),
    voiceQuery: vi.fn(),
    me: vi.fn(),
  },
}))
const mocked = vi.mocked(endpoints)

beforeEach(() => {
  vi.clearAllMocks()
  mocked.commodities.mockResolvedValue([
    {
      id: 1,
      name: 'Tomato',
      kannada_name: 'ಟೊಮೇಟೊ',
      hindi_name: 'टमाटर',
      category: 'vegetable',
      is_active: true,
    },
  ])
  mocked.markets.mockResolvedValue([
    {
      id: 7,
      name: 'Kolar',
      district_id: 1,
      district_name: 'Kolar',
      state_id: 1,
      state_name: 'Karnataka',
      is_active: true,
    },
  ])
})

describe('PriceTable', () => {
  it('shows per-kg price, original unit and trend', () => {
    renderWithProviders(<PriceTable items={[price()]} />)
    const table = screen.getByRole('table')
    expect(within(table).getByText('Tomato')).toBeInTheDocument()
    expect(within(table).getByText(/Reported as ₹2200 per quintal/)).toBeInTheDocument()
    expect(within(table).getByText('Up 10.0%')).toBeInTheDocument()
    expect(within(table).getAllByText('Today').length).toBeGreaterThan(0)
  })

  it('labels stale and demo prices so they are never mistaken for today', () => {
    renderWithProviders(
      <PriceTable
        items={[
          price({
            is_demo: true,
            price_date: '2026-12-15',
            freshness: { age_days: 4, is_today: false, is_stale: true, label: '4 days old' },
          }),
        ]}
      />,
    )
    const table = screen.getByRole('table')
    expect(within(table).getByText('4 days old')).toBeInTheDocument()
    expect(within(table).getByText('Demo')).toBeInTheDocument()
    expect(within(table).queryByText('Today')).not.toBeInTheDocument()
  })
})

describe('feedback states', () => {
  it('renders the demo banner only when needed', () => {
    const { rerender } = renderWithProviders(<DemoBanner show={false} />)
    expect(screen.queryByText(/Demonstration data/)).not.toBeInTheDocument()
    rerender(<DemoBanner show />)
    expect(screen.getByText(/not official market prices/)).toBeInTheDocument()
  })

  it('error state offers a retry', async () => {
    const retry = vi.fn()
    renderWithProviders(<ErrorState error={new Error('x')} onRetry={retry} />)
    await userEvent.click(screen.getByRole('button', { name: /try again/i }))
    expect(retry).toHaveBeenCalled()
  })
})

describe('language switching', () => {
  it('switches the interface to Kannada and Hindi', async () => {
    renderWithProviders(
      <>
        <LanguageSwitcher />
        <AppLayout />
      </>,
    )
    expect(screen.getAllByText('Market prices').length).toBeGreaterThan(0)
    await userEvent.click(screen.getAllByRole('button', { name: 'ಕನ್ನಡ' })[0]!)
    expect(await screen.findAllByText('ಮಾರುಕಟ್ಟೆ ದರಗಳು')).not.toHaveLength(0)
    expect(document.documentElement.lang).toBe('kn')
    await userEvent.click(screen.getAllByRole('button', { name: 'हिंदी' })[0]!)
    expect(await screen.findAllByText('मंडी भाव')).not.toHaveLength(0)
    expect(i18n.resolvedLanguage).toBe('hi')
  })
})

describe('navigation', () => {
  it('opens the mobile menu with all main sections', async () => {
    renderWithProviders(<AppLayout />)
    await userEvent.click(screen.getByRole('button', { name: 'Menu' }))
    const menu = document.getElementById('mobile-menu')!
    for (const name of [
      'Market prices',
      'Compare markets',
      'Price history',
      'Check an offer',
      'Best market',
      'Insights',
    ])
      expect(within(menu).getByRole('link', { name })).toBeInTheDocument()
    expect(within(menu).getByRole('link', { name: 'Get SMS alerts' })).toHaveAttribute(
      'href',
      '/register',
    )
  })
})

describe('offer calculator', () => {
  const result: OfferCheck = {
    check_id: 1,
    assessment: 'unusually_low',
    reference: {
      market_price_id: 1,
      market_name: 'Kolar',
      variety: 'Local',
      grade: 'FAQ',
      modal_price_per_kg: 22,
      minimum_price_per_kg: 18,
      maximum_price_per_kg: 26,
      price_date: '2026-12-19',
      age_days: 0,
      is_stale: false,
      source: 'DATA_GOV',
      is_demo: false,
      matched_on: [],
    },
    historical_range: {
      days: 30,
      observations: 20,
      lowest_modal_per_kg: 18,
      highest_modal_per_kg: 25,
      average_modal_per_kg: 21,
    },
    quantity_kg: 500,
    offered_price_per_kg: 8,
    price_difference_per_kg: 14,
    percentage_below_reference: 63.64,
    gross_revenue_at_offer: 4000,
    gross_revenue_at_reference: 11000,
    gross_revenue_difference: 7000,
    total_selling_costs: 0,
    estimated_net_at_market: 11000,
    estimated_net_difference: 7000,
    potential_additional_earnings: 7000,
    reasons: ['The offer is 63.64% below the reported modal price.'],
    disclaimer: 'The reported modal price is a market reference, not a guaranteed selling price.',
  }

  it('shows validation errors before calling the API', async () => {
    renderWithProviders(<OfferForm />)
    await userEvent.click(screen.getByRole('button', { name: 'Check offer' }))
    expect(await screen.findByText('Choose a crop')).toBeInTheDocument()
    expect(screen.getByText('Enter the offered price per kg')).toBeInTheDocument()
    expect(mocked.verifyOffer).not.toHaveBeenCalled()
  })

  it('submits the offer and shows the explained result', async () => {
    mocked.verifyOffer.mockResolvedValue(result)
    renderWithProviders(<OfferForm />)
    const user = userEvent.setup()
    await waitFor(() => expect(screen.getByRole('option', { name: 'Tomato' })).toBeInTheDocument())
    await user.selectOptions(screen.getByLabelText('Crop'), '1')
    await waitFor(() => expect(screen.getByRole('option', { name: 'Kolar' })).toBeInTheDocument())
    await user.selectOptions(screen.getByLabelText('Market'), '7')
    await user.type(screen.getByLabelText('Offered price (₹ per kg)'), '8')
    await user.type(screen.getByLabelText('Transport cost to market (₹)'), '{selectall}600')
    await user.click(screen.getByRole('button', { name: 'Check offer' }))

    await waitFor(() => expect(mocked.verifyOffer).toHaveBeenCalled())
    expect(mocked.verifyOffer.mock.calls[0]![0]).toMatchObject({
      commodity_id: 1,
      market_id: 7,
      quantity_kg: 500,
      offered_price_per_kg: 8,
      transportation_cost: 600,
      save: true,
    })
    expect(
      await screen.findByText('The offer is unusually low. Worth checking.'),
    ).toBeInTheDocument()
    expect(screen.getByText('63.64%')).toBeInTheDocument()
    expect(screen.getAllByText('₹7,000').length).toBeGreaterThan(0)
    expect(screen.getByText(/not a guaranteed selling price/)).toBeInTheDocument()

    mocked.createReport.mockResolvedValue({} as never)
    await user.click(screen.getByRole('button', { name: /Report this low offer/ }))
    expect(await screen.findByText(/saved without your name/)).toBeInTheDocument()
    expect(mocked.createReport.mock.calls[0]![0]).toMatchObject({
      anonymous: true,
      offered_price_per_kg: 8,
    })
  })
})

describe('VoiceAssistant', () => {
  it('opens dialog, submits a query, and renders grounded answer', async () => {
    mocked.voiceQuery.mockResolvedValue({
      answer: 'Tomato Kolar APMC: Rs.17/kg. Source: AGMARKNET',
      language: 'en',
      intent: 'price_query',
      commodity_id: 1,
      market_id: 7,
      price_date: '2026-12-21',
      grounded: true,
    })
    await i18n.changeLanguage('en')
    renderWithProviders(<VoiceAssistant />)
    const user = userEvent.setup()

    await user.click(screen.getByRole('button', { name: 'Voice assistant' }))
    expect(await screen.findByText('Ask about market prices')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Tomato price in Kolar' }))

    await waitFor(() =>
      expect(mocked.voiceQuery).toHaveBeenCalledWith('Tomato price in Kolar', 'en'),
    )
    expect(
      await screen.findByText('Tomato Kolar APMC: Rs.17/kg. Source: AGMARKNET'),
    ).toBeInTheDocument()
    expect(screen.getByText('From market records')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /View price history/ })).toHaveAttribute(
      'href',
      '/history?market_id=7&commodity_id=1',
    )
  })
})

describe('MarketInsights', () => {
  it('renders localized crop names, filters spikes, and handles empty forecasts', async () => {
    mocked.anomalies.mockResolvedValue({
      days: 30,
      offer_groups: [],
      price_spikes: [
        {
          market_id: 7,
          market_name: 'Kolar APMC',
          commodity_id: 1,
          commodity_name: 'Tomato',
          commodity_kannada_name: 'ಟೊಮೇಟೊ',
          commodity_hindi_name: 'टमाटर',
          category: 'vegetable',
          variety: 'Tomato',
          price_date: '2026-12-26',
          modal_price_per_kg: 18,
          previous_modal_price_per_kg: 12,
          change_percent: 50,
        },
        {
          market_id: 8,
          market_name: 'Bangarpet APMC',
          commodity_id: 2,
          commodity_name: 'Cucumber',
          commodity_kannada_name: 'ಸೌತೆಕಾಯಿ',
          commodity_hindi_name: 'खीरा',
          category: 'vegetable',
          variety: 'Cucumbar',
          price_date: '2026-12-24',
          modal_price_per_kg: 13,
          previous_modal_price_per_kg: 26,
          change_percent: -50,
        },
      ],
      note: 'Spikes may be real market moves or source data errors.',
    })
    mocked.forecasts.mockResolvedValue({
      items: [],
      note: 'Forecasts are model estimates, not official prices.',
    })

    await i18n.changeLanguage('kn')
    renderWithProviders(<MarketInsights />)
    expect(await screen.findByText('ಟೊಮೇಟೊ')).toBeInTheDocument()
    expect(screen.getByText('ಸೌತೆಕಾಯಿ')).toBeInTheDocument()
    expect(mocked.anomalies).toHaveBeenCalledWith({
      days: 30,
      category: undefined,
      exclude_livestock: true,
    })

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'ಏರಿಕೆ' }))
    expect(screen.getByText('ಟೊಮೇಟೊ')).toBeInTheDocument()
    expect(screen.queryByText('ಸೌತೆಕಾಯಿ')).not.toBeInTheDocument()

    await user.click(screen.getByRole('tab', { name: 'ದರ ಮುನ್ಸೂಚನೆ' }))
    expect(await screen.findByText('ಇನ್ನೂ ಪ್ರಕಟಿತ ಮುನ್ಸೂಚನೆಗಳಿಲ್ಲ')).toBeInTheDocument()
    await i18n.changeLanguage('en')
  })
})

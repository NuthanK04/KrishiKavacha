import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { AuthProvider } from '@/contexts/AuthContext'
import type { Price } from '@/types/api'

export function renderWithProviders(ui: ReactNode, { route = '/' } = {}) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  )
}

export function price(overrides: Partial<Price> = {}): Price {
  return {
    id: 1,
    market_id: 1,
    market_name: 'Kolar',
    district_name: 'Kolar',
    state_name: 'Karnataka',
    commodity_id: 1,
    commodity_name: 'Tomato',
    commodity_kannada_name: 'ಟೊಮೇಟೊ',
    commodity_hindi_name: 'टमाटर',
    category: 'vegetable',
    variety: 'Local',
    grade: 'FAQ',
    minimum_price: 1500,
    maximum_price: 2600,
    modal_price: 2200,
    original_unit: 'rs/quintal',
    normalized_unit: 'rs/kg',
    minimum_price_per_kg: 15,
    maximum_price_per_kg: 26,
    modal_price_per_kg: 22,
    price_date: '2026-12-19',
    source: 'DATA_GOV',
    retrieved_at: '2026-12-19T03:00:00Z',
    is_demo: false,
    freshness: { age_days: 0, is_today: true, is_stale: false, label: 'today' },
    previous_modal_price_per_kg: 20,
    previous_price_date: '2026-12-18',
    change_percent: 10,
    trend: 'up',
    ...overrides,
  }
}

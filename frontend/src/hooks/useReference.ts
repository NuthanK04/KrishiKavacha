import { useQuery } from '@tanstack/react-query'
import { endpoints } from '@/services/endpoints'

const DAY = 24 * 60 * 60_000

/** Markets and commodities change rarely: cache them for the session. */
export function useMarkets(params: { commodity_id?: number; district_id?: number } = {}) {
  return useQuery({
    queryKey: ['markets', params],
    queryFn: () => endpoints.markets({ with_prices: true, ...params }),
    staleTime: DAY,
  })
}

export function useCommodities(withPrices = true) {
  return useQuery({
    queryKey: ['commodities', withPrices],
    queryFn: () => endpoints.commodities({ with_prices: withPrices }),
    staleTime: DAY,
  })
}

export function useDistricts() {
  return useQuery({ queryKey: ['districts'], queryFn: () => endpoints.districts(), staleTime: DAY })
}

export function useSummary() {
  return useQuery({ queryKey: ['summary'], queryFn: endpoints.summary, staleTime: 10 * 60_000 })
}

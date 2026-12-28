import { api } from '@/services/api'
import type {
  AdminDashboard,
  AdminFarmer,
  AnomalyResponse,
  BestMarket,
  Commodity,
  District,
  FarmerProfile,
  ForecastResponse,
  IngestionLog,
  Market,
  Me,
  OfferCheck,
  OtpResponse,
  Preferences,
  Price,
  PriceHistory,
  PricePage,
  PriceSummary,
  PriceTrend,
  Report,
  SmsLog,
  State,
  Subscription,
  SystemHealth,
  Tokens,
  VoiceAnswer,
} from '@/types/api'

type Params = Record<string, string | number | boolean | number[] | undefined | null>

const clean = (params: Params) =>
  Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''),
  )

const get = async <T>(url: string, params: Params = {}) =>
  (await api.get<T>(url, { params: clean(params), paramsSerializer: { indexes: null } })).data
const post = async <T>(url: string, body?: unknown) => (await api.post<T>(url, body)).data
const patch = async <T>(url: string, body?: unknown) => (await api.patch<T>(url, body)).data

export interface SellingCosts {
  transportation_cost?: number
  commission_amount?: number
  commission_percent?: number
  market_fees?: number
  other_costs?: number
}

export const endpoints = {
  // reference data
  states: () => get<State[]>('/states'),
  districts: (state_id?: number) => get<District[]>('/districts', { state_id }),
  markets: (
    p: {
      state_id?: number
      district_id?: number
      commodity_id?: number
      with_prices?: boolean
    } = {},
  ) => get<Market[]>('/markets', p),
  commodities: (p: { category?: string; q?: string; with_prices?: boolean } = {}) =>
    get<Commodity[]>('/commodities', p),

  // prices
  latest: (p: Params) => get<PricePage>('/prices/latest', p),
  history: (p: Params) => get<PriceHistory>('/prices/history', p),
  compare: (p: Params) => get<PricePage>('/prices/compare', p),
  trends: (p: Params) => get<PriceTrend>('/prices/trends', p),
  summary: () => get<PriceSummary>('/prices/summary'),

  // intelligence
  verifyOffer: (
    body: SellingCosts & {
      commodity_id: number
      market_id: number
      quantity_kg: number
      offered_price_per_kg: number
      variety?: string
      grade?: string
      save?: boolean
    },
  ) => post<OfferCheck>('/intelligence/verify-offer', body),
  bestMarket: (body: {
    commodity_id: number
    quantity_kg: number
    candidates: (SellingCosts & { market_id: number })[]
    state_id?: number
  }) => post<BestMarket>('/intelligence/best-market', body),
  anomalies: (
    p: { days?: number; min_checks?: number; category?: string; exclude_livestock?: boolean } = {},
  ) => get<AnomalyResponse>('/intelligence/anomalies', p),
  forecasts: (p: { market_id?: number; commodity_id?: number } = {}) =>
    get<ForecastResponse>('/intelligence/forecasts', p),
  voiceQuery: (text: string, language?: string) =>
    post<VoiceAnswer>('/voice/query', { text, language }),

  // auth
  register: (body: {
    phone_number: string
    full_name: string
    district_id?: number
    village?: string
    preferred_language: string
    sms_consent: boolean
  }) => post<OtpResponse>('/auth/register', body),
  requestOtp: (phone_number: string) => post<OtpResponse>('/auth/request-otp', { phone_number }),
  verifyOtp: (phone_number: string, code: string) =>
    post<Tokens>('/auth/verify-otp', { phone_number, code }),
  login: (email: string, password: string) => post<Tokens>('/auth/login', { email, password }),
  logout: (refresh_token: string) => post('/auth/logout', { refresh_token }),
  me: () => get<Me>('/auth/me'),

  // farmer
  profile: () => get<FarmerProfile>('/farmers/profile'),
  updateProfile: (
    body: Partial<
      Pick<FarmerProfile, 'full_name' | 'district_id' | 'village' | 'preferred_language'>
    >,
  ) => patch<FarmerProfile>('/farmers/profile', body),
  preferences: () => get<Preferences>('/farmers/preferences'),
  updatePreferences: (body: Partial<Preferences>) =>
    patch<Preferences>('/farmers/preferences', body),
  deleteAccount: async () => (await api.delete('/farmers/account')).data,
  subscriptions: () => get<Subscription[]>('/subscriptions'),
  addSubscription: (commodity_id: number, market_id: number) =>
    post<Subscription>('/subscriptions', { commodity_id, market_id }),
  toggleSubscription: (id: number, is_active: boolean) =>
    patch<Subscription>(`/subscriptions/${id}`, { is_active }),
  removeSubscription: async (id: number) => (await api.delete(`/subscriptions/${id}`)).data,
  createReport: (body: {
    market_id: number
    commodity_id: number
    offered_price_per_kg: number
    description?: string
    anonymous: boolean
  }) => post<Report>('/reports', body),

  // admin
  adminDashboard: () => get<AdminDashboard>('/admin/dashboard'),
  adminFarmers: (page = 1) =>
    get<{ items: AdminFarmer[]; total: number }>('/admin/farmers', { page }),
  adminIngestion: () => get<IngestionLog[]>('/admin/ingestion-logs', { page_size: 50 }),
  adminSms: (delivery_status?: string) =>
    get<SmsLog[]>('/admin/sms-logs', { page_size: 50, delivery_status }),
  adminReports: (review_status = 'pending') => get<Report[]>('/admin/reports', { review_status }),
  reviewReport: (id: number, review_status: string, admin_notes?: string) =>
    patch<Report>(`/admin/reports/${id}`, { review_status, admin_notes }),
  refreshPrices: () => post<{ message: string }>('/admin/refresh-prices'),
  systemHealth: () => get<SystemHealth>('/admin/system-health'),
}

export type { Price }

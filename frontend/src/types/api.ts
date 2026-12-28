/** Types mirroring the backend response schemas (app/schemas). */

export type Language = 'en' | 'kn' | 'hi'

export interface ApiError {
  error: { code: string; message: string; details: unknown }
  request_id: string
}

export interface Freshness {
  age_days: number
  is_today: boolean
  is_stale: boolean
  label: string
}

export interface Price {
  id: number
  market_id: number
  market_name: string
  district_name: string
  state_name: string
  commodity_id: number
  commodity_name: string
  commodity_kannada_name: string | null
  commodity_hindi_name: string | null
  category: string
  variety: string
  grade: string
  minimum_price: number | null
  maximum_price: number | null
  modal_price: number
  original_unit: string
  normalized_unit: string
  minimum_price_per_kg: number | null
  maximum_price_per_kg: number | null
  modal_price_per_kg: number
  price_date: string
  source: string
  retrieved_at: string
  is_demo: boolean
  freshness: Freshness
  previous_modal_price_per_kg: number | null
  previous_price_date: string | null
  change_percent: number | null
  trend: 'up' | 'down' | 'flat' | 'unknown'
}

export interface PricePage {
  items: Price[]
  total: number
  page: number
  page_size: number
  data_as_of: string | null
  disclaimer: string
}

export interface PriceSummary {
  latest_price_date: string | null
  markets_with_data: number
  commodities_with_data: number
  price_records: number
  official_records: number
  demo_records: number
  last_ingestion_at: string | null
  last_ingestion_status: string | null
  is_stale: boolean
  stale_after_days: number
}

export interface HistoryPoint {
  price_date: string
  minimum_price_per_kg: number | null
  maximum_price_per_kg: number | null
  modal_price_per_kg: number
  source: string
  is_demo: boolean
}

export interface PriceHistory {
  market_id: number
  market_name: string
  commodity_id: number
  commodity_name: string
  start_date: string
  end_date: string
  series: { variety: string; grade: string; points: HistoryPoint[] }[]
  note: string
}

export interface PriceTrend {
  period_days: number
  observations: number
  missing_days: number
  first_price: number | null
  last_price: number | null
  change_percent: number | null
  minimum: number | null
  maximum: number | null
  average: number | null
  volatility_percent: number | null
  points: { price_date: string; modal_price_per_kg: number }[]
  seasonal_monthly: { month: number; average_modal_price_per_kg: number; observations: number }[]
  sufficient_data: boolean
  note: string
}

export interface State {
  id: number
  name: string
  code: string | null
}
export interface District {
  id: number
  state_id: number
  name: string
}
export interface Market {
  id: number
  name: string
  district_id: number
  district_name: string
  state_id: number
  state_name: string
  is_active: boolean
}
export interface Commodity {
  id: number
  name: string
  kannada_name: string | null
  hindi_name: string | null
  category: string
  is_active: boolean
}

export interface ReferencePrice {
  market_price_id: number
  market_name: string
  variety: string
  grade: string
  modal_price_per_kg: number
  minimum_price_per_kg: number | null
  maximum_price_per_kg: number | null
  price_date: string
  age_days: number
  is_stale: boolean
  source: string
  is_demo: boolean
  matched_on: string[]
}

export type Assessment =
  'no_reference' | 'above_reference' | 'close_to_reference' | 'below_reference' | 'unusually_low'

export interface OfferCheck {
  check_id: number | null
  assessment: Assessment
  reference: ReferencePrice | null
  historical_range: {
    days: number
    observations: number
    lowest_modal_per_kg: number | null
    highest_modal_per_kg: number | null
    average_modal_per_kg: number | null
  } | null
  quantity_kg: number
  offered_price_per_kg: number
  price_difference_per_kg: number | null
  percentage_below_reference: number | null
  gross_revenue_at_offer: number
  gross_revenue_at_reference: number | null
  gross_revenue_difference: number | null
  total_selling_costs: number
  estimated_net_at_market: number | null
  estimated_net_difference: number | null
  potential_additional_earnings: number | null
  reasons: string[]
  disclaimer: string
}

export interface MarketOption {
  rank: number
  market_id: number
  market_name: string
  district_name: string
  variety: string
  reported_price_per_kg: number
  price_date: string
  age_days: number
  is_stale: boolean
  is_demo: boolean
  distance_km: number | null
  gross_revenue: number
  transportation_cost: number
  commission: number
  market_fees: number
  other_costs: number
  estimated_net_earnings: number
  costs_provided: boolean
  explanation: string
}

export interface BestMarket {
  commodity_id: number
  commodity_name: string
  quantity_kg: number
  options: MarketOption[]
  unavailable_market_ids: number[]
  recommendation: string
  disclaimer: string
}

export interface Tokens {
  access_token: string
  refresh_token: string
  token_type: 'bearer'
  expires_in: number
  role: 'farmer' | 'admin'
}

export interface OtpResponse {
  message: string
  expires_in_seconds: number
  debug_otp: string | null
}

export interface Me {
  id: number
  full_name: string | null
  phone_number_masked: string | null
  email: string | null
  role: 'farmer' | 'admin'
  is_active: boolean
  is_verified: boolean
  created_at: string
}

export interface FarmerProfile {
  user_id: number
  full_name: string | null
  phone_number_masked: string
  state_id: number | null
  state_name: string | null
  district_id: number | null
  district_name: string | null
  village: string | null
  preferred_language: Language
  is_verified: boolean
  created_at: string
}

export interface Preferences {
  preferred_language: Language
  notification_time: string
  timezone: string
  frequency: 'daily' | 'weekly' | 'on_change'
  price_change_threshold: number
  send_last_available: boolean
  sms_enabled: boolean
  consent_at: string | null
  unsubscribed_at: string | null
}

export interface Subscription {
  id: number
  commodity_id: number
  commodity_name: string
  commodity_kannada_name: string | null
  market_id: number
  market_name: string
  district_name: string
  is_active: boolean
  created_at: string
}

export interface Report {
  id: number
  market_id: number
  market_name: string
  commodity_id: number
  commodity_name: string
  offered_price: number
  reference_price: number | null
  description: string | null
  review_status: string
  created_at: string
}

export interface AdminDashboard {
  total_farmers: number
  verified_farmers: number
  active_subscriptions: number
  markets_covered: number
  commodities_covered: number
  price_records: number
  demo_price_records: number
  stale_markets: number
  latest_ingestion: {
    source: string
    status: string
    started_at: string
    completed_at: string | null
    records_inserted: number
    records_updated: number
    records_rejected: number
    error_message: string | null
  } | null
  sms_last_24h: Record<string, number>
  sms_estimated_cost_last_24h: number
  pending_reports: number
  sms_mode: 'live' | 'mock'
}

export interface IngestionLog {
  id: number
  source: string
  trigger: string
  status: string
  started_at: string
  completed_at: string | null
  records_fetched: number
  records_inserted: number
  records_updated: number
  records_rejected: number
  error_message: string | null
  details: Record<string, unknown> | null
}

export interface SmsLog {
  id: number
  phone_number_masked: string
  direction: string
  message_type: string
  message: string
  language: string
  encoding: string
  segments: number
  estimated_cost: number
  provider: string
  delivery_status: string
  retry_count: number
  sent_at: string | null
  delivered_at: string | null
  error_message: string | null
  created_at: string
}

export interface AdminFarmer {
  id: number
  full_name: string | null
  phone_number_masked: string
  district_name: string | null
  preferred_language: string | null
  is_verified: boolean
  is_active: boolean
  sms_enabled: boolean
  subscriptions: number
  created_at: string
}

export interface SystemHealth {
  database: { ok: boolean; detail: string }
  data_freshness: {
    latest_official_price_date: string | null
    age_days: number | null
    is_stale: boolean
  }
  ingestion_failures_last_24h: number
  government_api_key_configured: boolean
  sms: { provider: string; sending_enabled: boolean }
  environment: string
  version: string
}

export interface AnomalyGroup {
  market_id: number
  market_name: string
  commodity_id: number
  commodity_name: string
  commodity_kannada_name?: string | null
  commodity_hindi_name?: string | null
  category?: string
  unusually_low_checks: number
  total_checks: number
  median_percent_below: number | null
  last_seen: string
}

export interface PriceSpike {
  market_id: number
  market_name: string
  commodity_id: number
  commodity_name: string
  commodity_kannada_name?: string | null
  commodity_hindi_name?: string | null
  category?: string
  variety: string
  price_date: string
  modal_price_per_kg: number
  previous_modal_price_per_kg: number
  change_percent: number
}

export interface AnomalyResponse {
  days: number
  offer_groups: AnomalyGroup[]
  price_spikes: PriceSpike[]
  note: string
}

export interface ForecastItem {
  market_id: number
  market_name: string
  commodity_id: number
  commodity_name: string
  commodity_kannada_name?: string | null
  commodity_hindi_name?: string | null
  category?: string
  forecast_date: string
  horizon_days: number
  predicted_price_per_kg: number
  lower_bound: number | null
  upper_bound: number | null
  model_version: string
  metrics: Record<string, unknown> | null
  generated_at: string
}

export interface ForecastResponse {
  items: ForecastItem[]
  note: string
}

export interface VoiceAnswer {
  answer: string
  language: string
  intent: string
  commodity_id: number | null
  market_id: number | null
  price_date: string | null
  grounded: boolean
}

# Database design

PostgreSQL 16+ via SQLAlchemy 2 and Alembic. Schema source of truth: `backend/app/models`.
Migrations: `backend/alembic/versions`. CI runs `alembic upgrade head`, `alembic check`
(models and migrations agree) and `alembic downgrade base`.

## Tables

| Table | Purpose | Key constraints |
|---|---|---|
| `users` | Farmers (OTP) and admins (Argon2 password) | unique `phone_number` (E.164), unique `email` |
| `farmer_profiles` | District, village, UI language | unique `user_id`, cascade delete |
| `states`, `districts` | Locations, created from source names | unique (`state_id`, `name`) |
| `markets` | APMC markets, created from source records | unique (`district_id`, `name`) |
| `commodities`, `commodity_aliases` | Crops + Kannada/Hindi/source/SMS aliases | unique `name`, unique normalized `alias` |
| `market_prices` | Every reported observation, original and per-kg | unique (market, commodity, variety, grade, date, source); indexes on (commodity, date) and (market, date) |
| `subscriptions` | Farmer follows crop at market | unique (farmer, commodity, market) |
| `notification_preferences` | Time, frequency, threshold, consent, unsubscribe | unique `farmer_id` |
| `sms_logs` | Outbound and inbound SMS | unique `deduplication_key`; index (status, created_at) |
| `trader_offer_checks` | Offer checks for anonymous aggregation | farmer nullable (SET NULL) |
| `price_reports` | Optional low-offer reports | farmer nullable; `review_status` index |
| `ingestion_logs` | One row per ingestion run, with rejection reasons | — |
| `price_forecasts` | Batch model outputs | unique (market, commodity, forecast_date, model_version) |
| `refresh_tokens` | SHA-256 of refresh tokens, rotation family | unique `token_hash` |
| `otp_challenges` | HMAC of OTP codes, attempts, expiry | index `phone_number` |
| `audit_logs` | Security-relevant actions | — |
| `webhook_events` | Idempotency for provider webhooks | unique (provider, event_type, external_id) |

## Rules

- **Money and prices are `NUMERIC`** (12,2 for source values, 12,4 per kg).
- **Timestamps are `timestamptz`**, stored in UTC; business dates (`price_date`) are `date`.
- **Upserts** use `INSERT … ON CONFLICT … DO UPDATE … WHERE values changed`, so re-runs
  are no-ops and source corrections update in place.
- **No raw secrets**: OTPs are HMAC-SHA256 (keyed with the JWT secret), refresh
  tokens SHA-256. The raw values exist only in the SMS and the client.
- **Personal data minimised**: phone, optional name and village. Account deletion
  deletes the user (cascading profile, preferences, subscriptions, tokens), scrubs
  phone numbers from SMS logs and unlinks offer checks and reports.

## Retention (job `retention`, daily 03:30 IST)

| Data | Kept |
|---|---|
| SMS logs | `SMS_LOG_RETENTION_DAYS` (default 365) |
| OTP challenges | 1 day |
| Expired refresh tokens | 1 day after expiry |
| Market prices | Indefinitely (public data, needed for history and forecasting) |

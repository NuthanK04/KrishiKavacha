# KrishiKavach — progress checklist

Legend: [x] built and tested · [~] built, needs verification on your side · [ ] not started

## Phase 1–3: Foundation, data, database
- [x] FastAPI app, validated settings, JSON logs with phone masking, error envelope, security headers
- [x] `/`, `/health`, `/ready` (real DB check)
- [x] 19 tables, Alembic migration, `alembic check` clean, downgrade/upgrade
- [x] Seed: Karnataka, 31 crops with Kannada/Hindi names, 176 aliases incl. AGMARKNET spellings
- [x] Ingestion: normalise (quintal→kg, original values kept), validate, duplicate-safe upsert, corrections update, rejection reasons, ingestion logs, advisory lock
- [x] data.gov.in client: pagination, filters, timeouts, retries with backoff, Retry-After, tolerant field names (mocked HTTP tests)
- [x] CSV import fallback (AGMARKNET export headers)
- [~] Live data.gov.in access (run `scripts/check_data_gov.py` with your key)

## Phase 4: Market intelligence
- [x] Latest prices with trend, freshness, demo flag, search (incl. Kannada), filters, sort, pagination
- [x] History (no invented days), comparison, trends (change, volatility, monthly seasonality), summary
- [x] Offer verification with costs, variety/grade matching, 30-day range
- [x] Net earnings calculator; best market ranked by net earnings
- [x] Rule-based anomaly assessment (no fraud labels), anonymous aggregated anomaly view, price spikes

## Phase 5: Farmers
- [x] Registration with consent, OTP (hashed, expiry, attempts, rate limit), JWT + rotating refresh with reuse detection, admin password login, RBAC
- [x] Profile, preferences, subscriptions, reports (anonymous by default), account deletion with log scrubbing

## Phase 6: SMS
- [x] Provider abstraction, mock provider, MSG91 provider (Flow API)
- [x] Kannada/Hindi/English templates, Unicode segment counting, cost estimate
- [x] Daily / weekly / on-change alerts, cutoff wait, dated last-available prices, demo never sent, DB-unique dedup
- [x] Delivery webhook (idempotent), retries that respect unsubscribe, STOP/START
- [x] Two-way commands PRICE / CHECK / HELP / STOP / START with aliases, rate limit, webhook signature
- [~] MSG91 live test after DLT registration (docs/sms-integration.md)

## Phase 7: Frontend
- [x] Home (rate board hero, offer check, how it works, SMS, FAQ), prices, compare, history, offer check, best market
- [x] Register, OTP login, admin login, farmer dashboard (crops, SMS preferences, profile, delete account)
- [x] Admin: overview, ingestion, SMS log, reports review, farmers, system health
- [x] Kannada, Hindi, English (lazy-loaded), mobile-first, keyboard focus, reduced motion, loading/empty/error states, demo/stale labels
- [x] 17 Vitest tests; ESLint, Prettier, TypeScript clean; production build
- [~] Playwright smoke tests written (`npm run test:e2e`, needs `npx playwright install chromium`)

## Phase 8: Production readiness
- [x] Dockerfiles, docker-compose (validated), nginx config, Vercel config
- [~] Build the images (`docker compose up --build`)
- [x] GitHub Actions: backend (Postgres service, migrations check), ML, frontend
- [x] Docs: architecture, API, database, data sources, SMS, security, deployment (incl. backup/restore)

## Phase 9: Advanced
- [x] Two-way SMS
- [x] Voice text-query endpoint grounded in DB (Kannada place/crop names)
- [ ] Speech-to-text / text-to-speech provider (choose one, e.g. Bhashini, Google, Azure)
- [x] ML pipeline: chronological split, naive/MA/RF/LightGBM/XGBoost, MAE/RMSE/MAPE, uncertainty band, refuses demo data and models that don't beat naive
- [ ] Publish forecasts once enough real history exists (months)
- [ ] Transport cost / distance data (needs a reliable source; manual entry for now)

## Phase 10: Pilot
- [ ] DLT registration, privacy notice, legal review
- [ ] Small consenting farmer group, compare official prices with what farmers are offered, collect feedback

## Known limitations
- Rate limits are per API process; use Redis when running more than one API instance.
- `latest_official_price` picks one variety per crop for SMS when a market reports several.
- Market coordinates are empty (no reliable source yet), so distance is not shown.

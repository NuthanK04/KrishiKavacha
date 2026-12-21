# API documentation

Interactive docs (OpenAPI/Swagger) are generated from the code at
**http://127.0.0.1:8000/docs** when `APP_ENV` is not `production`. This page is
a map; the Swagger UI has every field.

All endpoints are under `/api/v1` except the service endpoints. Errors always look like:

```json
{ "error": { "code": "validation_error", "message": "Request validation failed", "details": [...] },
  "request_id": "5f0c..." }
```

Authenticated requests send `Authorization: Bearer <access_token>`. Access tokens
last 30 minutes; refresh tokens 7 days and rotate on every use.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/`, `/health`, `/ready` | — | Identity, liveness, readiness (DB check) |
| POST | `/auth/register` | — | Create farmer (unverified) and send OTP |
| POST | `/auth/request-otp` | — | Send login OTP (5 per number per hour) |
| POST | `/auth/verify-otp` | — | Exchange OTP for tokens (5 attempts) |
| POST | `/auth/login` | — | Admin email + password |
| POST | `/auth/refresh` | — | Rotate refresh token (reuse revokes the family) |
| POST | `/auth/logout` | — | Revoke refresh token family |
| GET | `/auth/me` | user | Current user (phone masked) |
| GET/PATCH | `/farmers/profile` | farmer | Profile (district, village, language) |
| GET/PATCH | `/farmers/preferences` | farmer | SMS time, frequency, threshold, consent |
| DELETE | `/farmers/account` | farmer | Delete account and scrub personal data |
| GET | `/states`, `/districts`, `/markets`, `/markets/{id}` | — | Locations (from source data) |
| GET | `/commodities`, `/commodities/{id}` | — | Crops with Kannada/Hindi names and aliases |
| GET | `/prices/latest` | — | Latest price per market/crop/variety; filters, search, sort, pages |
| GET | `/prices/history` | — | Reported prices between dates (no filled gaps) |
| GET | `/prices/compare` | — | One crop across markets |
| GET | `/prices/trends` | — | Change, min/max/avg, volatility, monthly seasonality |
| GET | `/prices/summary` | — | Coverage and freshness overview |
| GET/POST | `/subscriptions` | farmer | Followed crop-market pairs |
| PATCH/DELETE | `/subscriptions/{id}` | farmer | Pause/resume, remove |
| POST | `/intelligence/verify-offer` | optional | Compare a trader offer with the reference price |
| POST | `/intelligence/best-market` | — | Rank markets by estimated net earnings |
| POST | `/intelligence/net-earnings` | — | Gross → net calculator |
| GET | `/intelligence/anomalies` | — | Aggregated, anonymous unusual-offer groups and price spikes |
| GET | `/intelligence/forecasts` | — | Stored model forecasts (estimates) |
| POST | `/reports` | optional | Report a low offer (anonymous by default) |
| GET | `/reports/me` | farmer | Your non-anonymous reports |
| POST | `/notifications/unsubscribe` | user or token | Stop SMS immediately |
| POST | `/webhooks/sms/incoming` | signature | Two-way SMS commands |
| POST | `/webhooks/sms/delivery` | signature | Delivery reports |
| POST | `/voice/query` | — | Text of a spoken question → grounded answer |
| GET | `/admin/dashboard` | admin | Counts, SMS stats, latest ingestion |
| GET | `/admin/farmers` | admin | Farmers (phones masked) |
| GET | `/admin/ingestion-logs` | admin | Ingestion runs with rejection reasons |
| GET | `/admin/sms-logs` | admin | SMS log (phones masked, OTPs redacted) |
| GET/PATCH | `/admin/reports`, `/admin/reports/{id}` | admin | Review offer reports |
| POST | `/admin/refresh-prices` | admin | Start ingestion now |
| GET | `/admin/system-health` | admin | DB, freshness, failures, config |

## Example: verify an offer (PowerShell)

```powershell
$body = @{ commodity_id = 1; market_id = 1; quantity_kg = 500; offered_price_per_kg = 8;
           transportation_cost = 600; commission_percent = 5 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/intelligence/verify-offer `
  -ContentType 'application/json' -Body $body
```

## Example: test two-way SMS with the mock webhook

```powershell
$sms = @{ message_id = "test-1"; sender = "919876543210"; text = "PRICE TOMATO KOLAR" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/webhooks/sms/incoming `
  -ContentType 'application/json' -Body $sms
```

Outside production the response includes `replies` so you can see the SMS text.

# Security and privacy

| Area | Implementation |
|---|---|
| Admin passwords | Argon2id (`pwdlib`), constant-time failure path |
| Farmer login | 6-digit OTP, 5-minute expiry, 5 attempts, 5 requests per number per hour, stored as HMAC |
| Tokens | JWT access (30 min, HS256), opaque refresh (7 days) stored as SHA-256, rotated on use; reuse revokes the whole family |
| Authorization | Role checks (`farmer`, `admin`) as FastAPI dependencies; farmers can only touch their own records |
| Rate limiting | Per-IP limits on register, OTP, verify, login, offer checks, reports, voice. In-process; move to Redis when running several API instances |
| Input validation | Pydantic schemas on every request; numeric bounds; phone normalisation |
| SQL injection | SQLAlchemy parameterised queries only |
| CORS | Only `FRONTEND_URL` and `EXTRA_CORS_ORIGINS` |
| Headers | `nosniff`, `X-Frame-Options: DENY`, referrer policy, permissions policy; HSTS in production |
| Webhooks | HMAC-SHA256 signature header or secret token query parameter; idempotent by provider message ID |
| Secrets | Environment variables only; `SecretStr` so they never print; `.env` git-ignored |
| Startup checks | Production refuses DEBUG, placeholder/short JWT secret, OTP echo, SMS without credentials or webhook secret |
| Logs | JSON, request IDs; Indian mobile numbers masked in every log line; OTP never logged or stored |
| Audit | Logins, consent changes, account deletion, admin actions in `audit_logs` |
| Personal data | Phone, optional name and village only; account deletion erases and scrubs SMS logs |
| Docs exposure | `/docs` and `/openapi.json` disabled in production |

## Compliance notes (not legal advice)

- **Digital Personal Data Protection Act, 2023**: collect only what is needed, take
  clear consent (the registration checkbox), let people withdraw consent (STOP,
  dashboard) and erase their data (account deletion). Publish a privacy notice in
  Kannada, Hindi and English before launch.
- **TRAI TCCCPR / DLT**: register entity, header and templates; send only to
  consenting users. See `sms-integration.md`.
- Get legal review before the pilot.

## Reporting a vulnerability

Add a `SECURITY.md` with a contact email before going public.

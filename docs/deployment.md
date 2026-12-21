# Deployment

Nothing in this repository deploys automatically or creates paid resources.
These steps are for when you decide to go live.

## Recommended layout

| Part | Service | Notes |
|---|---|---|
| Frontend | Vercel (free tier fine) | Root directory `frontend`, build `npm run build`, output `dist`. `vercel.json` handles SPA routing. Set `VITE_API_BASE_URL` to the API URL. |
| API | Render or Railway web service | Docker, `backend/Dockerfile`. Health check path `/health`. |
| Scheduler | Render/Railway background worker | Same image, command `python -m app.jobs.scheduler`. **One instance only.** |
| Database | Managed PostgreSQL (Render, Railway, Neon, Supabase) | Enable daily backups and point-in-time recovery if offered. |
| Redis | Optional | Only needed once you run more than one API instance (shared rate limits). |

Keep all services in the same region, ideally India (e.g. Mumbai/Singapore).

## Environment (production)

```env
APP_ENV=production
DEBUG=false
DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>:5432/<db>
JWT_SECRET_KEY=<48+ random characters>
OTP_DEBUG_ECHO=false
FRONTEND_URL=https://<your-frontend-domain>
DATA_GOV_API_KEY=<key>
ADMIN_EMAIL=<you>
ADMIN_PASSWORD=<strong password>   # remove after first seed if you prefer
SMS_PROVIDER=mock                  # switch only after DLT approval
SMS_ENABLED=false
```

The API refuses to start with unsafe combinations (see `docs/security.md`).

## Release steps

1. CI green on `main` (backend, ML and frontend workflows).
2. Run migrations once: `alembic upgrade head` (Render "pre-deploy command" or a one-off job).
3. Seed reference data once: `python -m app.cli seed`.
4. Deploy the API, then the scheduler, then the frontend.
5. Check `GET /ready` returns `"database": {"status": "ok"}`, then log in as admin
   and press **Fetch prices now**. Check the ingestion log.

## Backups and recovery

**Managed PostgreSQL**: turn on automated daily backups; test a restore into a
new database every quarter.

**Manual backup (PowerShell, PostgreSQL client tools installed):**

```powershell
$env:PGPASSWORD = "<password>"
$stamp = Get-Date -Format "yyyyMMdd-HHmm"
pg_dump -h <host> -U <user> -d krishikavach -Fc -f "krishikavach-$stamp.dump"
```

**Restore into a fresh database:**

```powershell
createdb -h <host> -U <user> krishikavach_restore
pg_restore -h <host> -U <user> -d krishikavach_restore --no-owner "krishikavach-<stamp>.dump"
```

Then point `DATABASE_URL` at the restored database and run `alembic upgrade head`
(no-op if already current). Market prices can also be rebuilt from source by
re-running ingestion, but farmer accounts and consent records cannot, so back
them up.

## Monitoring

- Uptime check on `/health` (liveness) and `/ready` (DB).
- Logs are JSON on stdout; send them to the platform's log search.
- Watch the admin **System health** tab: stale data, ingestion failures, SMS failures.

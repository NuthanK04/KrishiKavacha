# KrishiKavach · ಕೃಷಿ ಕವಚ

**Right Price. Fair Trade. Empowered Farmers.**

Official APMC market prices for farmers in Karnataka: a web app in Kannada, Hindi
and English; daily SMS alerts that work on keypad phones; two-way SMS price
enquiries; trader-offer checks; and best-market comparisons by net earnings.

> **Status:** all modules are built and tested locally on demonstration data.
> Live government data, real SMS sending and Docker images still need checking on
> your side. See [Status](#status) below.

---

## What's inside

```text
KrishiKavach/
├── backend/        FastAPI + SQLAlchemy + Alembic + APScheduler (Python 3.12+)
├── frontend/       React 19 + TypeScript + Vite 8 + Tailwind 4 + shadcn-style UI
├── ml/             Forecasting pipeline (naive, moving average, RF, LightGBM, XGBoost)
├── scripts/        setup.ps1 (one-time Windows setup), dev.ps1 (start everything)
├── docs/           architecture, API, database, data sources, SMS, security, deployment
├── datasets/       raw / processed / samples (git-ignored except samples)
├── .github/        CI: backend + ML (with PostgreSQL), frontend
└── docker-compose.yml
```

---

## Windows quick start (PowerShell)

### 1. Install the tools (once)

| Tool | Version | Download |
|---|---|---|
| Python | 3.12 or 3.13 | https://www.python.org/downloads/ (tick **Add python.exe to PATH**) |
| Node.js | 22 LTS | https://nodejs.org/ |
| Git | latest | https://git-scm.com/download/win |
| PostgreSQL | 16 or 17 | https://www.postgresql.org/download/windows/ (remember the `postgres` password; add `C:\Program Files\PostgreSQL\17\bin` to PATH) |

Open a **new** PowerShell window afterwards so PATH changes apply.

### 2. Get the code and run setup

```powershell
cd C:\Projects
# Unzip KrishiKavach here, then:
cd KrishiKavach
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
.\scripts\setup.ps1 -WithDemoData
```

`setup.ps1` creates the virtual environment, installs everything, writes
`backend\.env` with a random JWT secret, creates the `krishikavach` and
`krishikavach_test` databases, runs migrations, seeds crops and (with
`-WithDemoData`) loads clearly labelled synthetic prices so the screens have
something to show.

<details>
<summary>Prefer to do it by hand?</summary>

```powershell
# Databases
psql -U postgres -c "CREATE DATABASE krishikavach"
psql -U postgres -c "CREATE DATABASE krishikavach_test"

# Backend
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste into JWT_SECRET_KEY
notepad .env                                                    # set DATABASE_URL password
alembic upgrade head
python -m app.cli seed
python -m app.cli demo load        # optional demonstration prices

# Frontend
cd ..\frontend
npm install
```
</details>

### 3. Create your admin account

Edit `backend\.env`:

```env
ADMIN_EMAIL=you@example.in
ADMIN_PASSWORD=a-long-password-12+
```

then `cd backend; .\.venv\Scripts\Activate.ps1; python -m app.cli seed`.

### 4. Start it

```powershell
.\scripts\dev.ps1
```

This opens three windows: API (http://127.0.0.1:8000/docs), scheduler, and the
website (**http://localhost:5173**). In development the login screen shows the
OTP on screen ("Development mode: your code is …"), because SMS is mocked.

### 5. Run the tests

```powershell
# Backend: 157 tests against the krishikavach_test database
cd backend; .\.venv\Scripts\Activate.ps1
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:<password>@localhost:5432/krishikavach_test"
python -m pytest
ruff check .

# Frontend: 17 tests, lint, types, production build
cd ..\frontend
npm test; npm run lint; npm run typecheck; npm run build

# ML: 6 tests (separate environment)
cd ..\ml
py -3 -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest tests
```

`setup.ps1` saves `TEST_DATABASE_URL` for your user, so new windows have it.

---

## Connecting real government data

1. Get a free API key at https://data.gov.in (**My Account → API key**).
2. Put it in `backend\.env` as `DATA_GOV_API_KEY=...`.
3. Check what the API really returns:

   ```powershell
   cd backend; .\.venv\Scripts\Activate.ps1
   python scripts\check_data_gov.py --state Karnataka --limit 5
   ```

4. If it works, ingest: `python -m app.cli ingest` (the scheduler also does this
   every `PRICE_FETCH_INTERVAL_MINUTES`).
5. Remove demo data: `python -m app.cli demo clear`.

**Read [`docs/data-sources.md`](docs/data-sources.md) first.** The data.gov.in
page for the resource ID in the original brief says that API no longer exists.
The file lists the alternative to try. If no API works, download CSV reports
from agmarknet.gov.in and import them:
`python -m app.cli import-csv path\to\report.csv`.

---

## Useful commands (backend, venv active)

| Command | What it does |
|---|---|
| `python -m app.cli seed` | Karnataka + 31 crops with Kannada/Hindi names + admin |
| `python -m app.cli ingest` | Fetch prices from data.gov.in now |
| `python -m app.cli import-csv FILE` | Import an AGMARKNET CSV export |
| `python -m app.cli demo load` / `demo clear` | Add / remove labelled synthetic prices |
| `python -m app.cli alerts` | Run the SMS alert job once (mock unless SMS is enabled) |
| `python -m app.cli retry-sms` | Retry failed SMS |
| `python -m app.cli retention` | Apply data-retention cleanup |
| `alembic revision --autogenerate -m "msg"` | New migration after a model change |
| `python -m app.jobs.scheduler` | Run the background scheduler |

Try two-way SMS locally:

```powershell
$sms = @{ message_id = "t1"; sender = "919876543210"; text = "PRICE TOMATO KOLAR" } | ConvertTo-Json
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/v1/webhooks/sms/incoming -ContentType 'application/json' -Body $sms
```

---

## Docker (optional)

```powershell
docker compose up --build
```

Frontend at http://localhost:8080, API at http://localhost:8000. PostgreSQL is
exposed on port 5433 so it doesn't clash with a local install.

---

## Status

| Area | State |
|---|---|
| Backend API, all brief endpoints | Built; 157 automated tests pass on PostgreSQL 16 |
| Migrations | Apply, match models (`alembic check`), downgrade cleanly |
| Ingestion pipeline (normalise, validate, upsert, logs, CSV) | Tested with fixtures and demo data |
| data.gov.in client | Tested with mocked HTTP; **live API not verified** (blocked from the build machine; see data-sources.md) |
| SMS: mock, alerts, dedup, freshness, consent, STOP, retries, two-way, webhooks | Tested |
| MSG91 provider | Written to documented API; **not tested against a live account** |
| Frontend: all pages, Kannada/Hindi/English, mobile | Built; 17 tests; checked in Chrome at 390px and 1366px |
| Voice | Text-query endpoint grounded in the database is tested; speech-to-text / text-to-speech **not connected** |
| ML forecasting | Pipeline and 6 tests on synthetic data; needs months of real data before publishing |
| Docker / docker-compose | Files written, compose validated; **images not built** (registry blocked from the build machine) |
| `scripts/*.ps1` | Written for Windows PowerShell; **not run** (no Windows on the build machine) |
| GitHub Actions | Written; runs on first push |

See [`docs/progress.md`](docs/progress.md) for the full checklist.

## License

MIT (see `LICENSE`). Change it if you prefer another licence.

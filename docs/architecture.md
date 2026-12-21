# Architecture

KrishiKavach is a **modular monolith**: one FastAPI codebase, one PostgreSQL
database, and two process types (API and scheduler) built from the same image.
No microservices or Kubernetes until load requires them.

```text
data.gov.in API / AGMARKNET CSV
          │
          ▼
  integrations/government  ──►  ingestion/normalizer ─► ingestion/validator ─► ingestion/pipeline
  (client, retries, paging)      (units, Decimal)        (business rules)       (upsert + log)
                                                                                   │
                                                                                   ▼
                                                                             PostgreSQL
                                                                                   │
        ┌──────────────────────────────┬───────────────────────────┬──────────────┤
        ▼                              ▼                           ▼              ▼
  services/price_service      services/offer_verification   notification_service  ml/ (batch)
  services/analytics          market_recommendation          sms_commands          price_forecasts
        │                     anomaly_detection              │
        ▼                              ▼                     ▼
  api/v1/endpoints (REST)  ◄── React frontend          integrations/sms (mock | MSG91)
                                                             │
                                                     farmers' phones (SMS, two-way)
```

## Processes

| Process | Command | Notes |
|---|---|---|
| API | `uvicorn app.main:app` | Stateless; scale horizontally. |
| Scheduler | `python -m app.jobs.scheduler` | **Exactly one** instance. Runs ingestion, alerts, retries, retention. |
| Migrations | `alembic upgrade head` | Run once per deploy, before the API starts. |
| ML batch | `python -m training.train --write` (in `ml/`) | Optional, nightly. |

Jobs are idempotent: ingestion uses a PostgreSQL advisory lock and duplicate-safe
upserts; alerts use a unique deduplication key per farmer per period, so a
double-run sends nothing twice.

## Layers (backend/app)

| Folder | Responsibility | Depends on |
|---|---|---|
| `api/` | HTTP routing, request/response schemas, auth dependencies | services |
| `services/` | Business logic (pricing, offers, SMS composition, auth) | repositories, models, integrations |
| `repositories/` | Reusable queries and get-or-create for reference data | models |
| `models/` | SQLAlchemy tables | — |
| `integrations/` | External systems behind interfaces (government data, SMS) | — |
| `ingestion/` | Normalize → validate → upsert pipeline | integrations, repositories |
| `jobs/` | Scheduled entry points | services, ingestion |
| `core/` | Config, security, logging, errors, middleware, i18n | — |
| `utils/` | Pure helpers (units, SMS segments, dates, phone) | — |

## Key decisions

- **Prices are stored twice**: as reported (`modal_price` + `original_unit`) and
  normalized (`modal_price_per_kg`). Unknown units are rejected, never guessed.
- **Decimal everywhere** for money; JSON responses send numbers for convenience.
- **Demo data is flagged** (`is_demo`), labelled in every UI surface, excluded
  from SMS, voice answers and ML publishing.
- **Freshness is explicit**: every price response carries `price_date` and a
  freshness object; stale prices are flagged, not hidden or relabelled.
- **Grounded answers**: SMS replies and voice answers are templates filled from
  database rows. No language model generates prices.
- **Offers are assessed, not judged**: rule-based reasons, no trader identity
  stored, aggregated anomaly views hide small groups.

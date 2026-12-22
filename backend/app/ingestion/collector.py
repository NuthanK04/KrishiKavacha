"""Builds and runs the configured official and mirror sources."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.seed import normalize_alias
from app.ingestion.pipeline import ingest
from app.integrations.government.csv_importer import CsvPriceSource
from app.integrations.government.data_gov import DataGovClient
from app.integrations.government.mandi_api import MandiApiClient
from app.models import CommodityAlias, IngestionLog
from app.models.enums import IngestionStatus
from app.utils.date_utils import today_in, utcnow


def collect_data_gov(
    session: Session,
    settings: Settings,
    *,
    trigger: str = "scheduled",
    arrival_date: str | None = None,
) -> list[IngestionLog]:
    logs: list[IngestionLog] = []
    if not settings.data_gov_configured:
        log = IngestionLog(
            source=DataGovClient.name,
            trigger=trigger,
            status=IngestionStatus.FAILED,
            started_at=utcnow(),
            completed_at=utcnow(),
            error_message="DATA_GOV_API_KEY is not configured",
        )
        session.add(log)
        session.flush()
        return [log]
    for state in settings.ingestion_states:
        client = DataGovClient(settings, state=state, arrival_date=arrival_date)
        logs.append(
            ingest(
                session,
                client.fetch(),
                source=client.name,
                trigger=trigger,
                today=today_in(settings.timezone),
            )
        )
        session.commit()
    return logs


def _matching_mirror_commodities(session: Session, available: list[str]) -> list[str]:
    """Select mirror commodity names that match seeded aliases (keeps syncs fast & multilingual)."""
    known_aliases = set(
        session.scalars(select(CommodityAlias.alias).where(CommodityAlias.language == "en"))
    )
    if not known_aliases:
        return available[:40]
    matched = [name for name in available if normalize_alias(name) in known_aliases]
    return matched


def collect_mandi_api(
    session: Session,
    settings: Settings,
    *,
    trigger: str = "scheduled",
) -> list[IngestionLog]:
    logs: list[IngestionLog] = []
    for state in settings.ingestion_states:
        probe = MandiApiClient(settings, state=state)
        try:
            available = probe.list_commodities()
            commodities = _matching_mirror_commodities(session, available)
        except Exception:
            commodities = []
        client = MandiApiClient(settings, state=state, commodities=commodities)
        logs.append(
            ingest(
                session,
                client.fetch(),
                source=client.name,
                trigger=trigger,
                today=today_in(settings.timezone),
            )
        )
        session.commit()
    return logs


def collect_live_prices(
    session: Session,
    settings: Settings,
    *,
    trigger: str = "scheduled",
    arrival_date: str | None = None,
) -> list[IngestionLog]:
    """Prefer official api.data.gov.in; fall back to keyless AGMARKNET mirror when enabled."""
    if settings.data_gov_configured:
        return collect_data_gov(session, settings, trigger=trigger, arrival_date=arrival_date)
    if settings.mandi_api_enabled:
        return collect_mandi_api(session, settings, trigger=trigger)
    return collect_data_gov(session, settings, trigger=trigger, arrival_date=arrival_date)


def import_csv(
    session: Session,
    settings: Settings,
    path: Path,
    *,
    source: str = "AGMARKNET_CSV",
    default_state: str | None = None,
    is_demo: bool = False,
) -> IngestionLog:
    csv_source = CsvPriceSource(path, source=source, default_state=default_state)
    return ingest(
        session,
        csv_source.fetch(),
        source=source,
        trigger="csv",
        today=today_in(settings.timezone),
        is_demo=is_demo,
    )

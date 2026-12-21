"""Builds and runs the configured official sources."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.ingestion.pipeline import ingest
from app.integrations.government.csv_importer import CsvPriceSource
from app.integrations.government.data_gov import DataGovClient
from app.models import IngestionLog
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

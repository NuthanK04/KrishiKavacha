"""KrishiKavach command line.

python -m app.cli seed                    # reference data + bootstrap admin
python -m app.cli ingest                  # fetch from data.gov.in now
python -m app.cli import-csv FILE [--state Karnataka] [--source AGMARKNET_CSV]
python -m app.cli demo load [--days 120]  # clearly labelled DEMONSTRATION prices
python -m app.cli demo clear              # remove all demonstration data
python -m app.cli alerts                  # run the alert job once (mock SMS by default)
python -m app.cli retry-sms
python -m app.cli retention
"""

from __future__ import annotations

import argparse
import json
import logging
import random
from datetime import timedelta
from pathlib import Path

from sqlalchemy import delete, exists, select, update

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.database.seed import ensure_admin, seed_reference_data
from app.database.session import build_session_factory, session_scope
from app.ingestion.collector import import_csv
from app.ingestion.pipeline import ingest
from app.integrations.government.base import RawPriceRecord
from app.jobs.daily_alerts import run_alerts
from app.jobs.fetch_prices import run_fetch_prices
from app.jobs.retry_notifications import run_retention, run_retries
from app.models import (
    District,
    Market,
    MarketPrice,
    PriceReport,
    Subscription,
    TraderOfferCheck,
)
from app.utils.date_utils import today_in

logger = logging.getLogger("krishikavach.cli")

DEMO_SOURCE = "DEMO"
# (district, market) pairs styled like AGMARKNET names. Prices are SYNTHETIC.
DEMO_MARKETS = [
    ("Kolar", "Kolar"),
    ("Bangalore", "Bangalore"),
    ("Mysore", "Mysore (Bandipalya)"),
    ("Chikkaballapur", "Chikkaballapura"),
    ("Dharwad", "Hubli (Amaragol)"),
    ("Belgaum", "Belgaum"),
    ("Mandya", "Mandya"),
    ("Tumkur", "Tumkur"),
]
# commodity -> (variety, typical modal Rs/quintal)
DEMO_COMMODITIES = {
    "Tomato": ("Local", 1800),
    "Onion": ("Big", 2600),
    "Potato": ("Local", 2000),
    "Carrot": ("Other", 2800),
    "Beans": ("Other", 3500),
    "Cabbage": ("Other", 900),
    "Brinjal": ("Round", 2200),
    "Green Chilli": ("Other", 3200),
    "Banana": ("Elakki Bale", 4500),
    "Mango": ("Badami", 6000),
    "Ragi": ("Local", 3800),
    "Maize": ("Local", 2200),
}


def _demo_records(days: int, today) -> list[RawPriceRecord]:
    rng = random.Random(20261219)  # noqa: S311 - deterministic synthetic data
    records: list[RawPriceRecord] = []
    for district, market in DEMO_MARKETS:
        market_factor = rng.uniform(0.85, 1.15)
        for commodity, (variety, base) in DEMO_COMMODITIES.items():
            if rng.random() < 0.25:
                continue  # not every market trades every crop
            level = base * market_factor
            for offset in range(days, -1, -1):
                day = today - timedelta(days=offset)
                level *= 1 + rng.gauss(0, 0.04)
                level = min(max(level, base * 0.3), base * 3)
                if day.weekday() == 6 or rng.random() < 0.08:
                    continue  # markets closed / not reported
                modal = round(level / 10) * 10
                spread = rng.uniform(0.1, 0.3)
                records.append(
                    RawPriceRecord(
                        state="Karnataka",
                        district=district,
                        market=market,
                        commodity=commodity,
                        variety=variety,
                        grade="FAQ",
                        arrival_date=day.strftime("%d/%m/%Y"),
                        min_price=str(round(modal * (1 - spread) / 10) * 10),
                        max_price=str(round(modal * (1 + spread) / 10) * 10),
                        modal_price=str(modal),
                        unit="rs/quintal",
                        source=DEMO_SOURCE,
                    )
                )
    return records


def cmd_seed(_: argparse.Namespace) -> None:
    settings = get_settings()
    with session_scope(build_session_factory(settings)) as s:
        print(
            json.dumps(
                {"seeded": seed_reference_data(s), "admin_created": ensure_admin(s, settings)}
            )
        )


def cmd_ingest(_: argparse.Namespace) -> None:
    settings = get_settings()
    print(
        json.dumps(
            run_fetch_prices(settings, build_session_factory(settings), trigger="manual"),
            indent=2,
            default=str,
        )
    )


def cmd_import_csv(args: argparse.Namespace) -> None:
    settings = get_settings()
    with session_scope(build_session_factory(settings)) as s:
        log = import_csv(s, settings, Path(args.file), source=args.source, default_state=args.state)
        print(
            json.dumps(
                {
                    "status": log.status,
                    "fetched": log.records_fetched,
                    "inserted": log.records_inserted,
                    "updated": log.records_updated,
                    "rejected": log.records_rejected,
                    "details": log.details,
                    "error": log.error_message,
                },
                indent=2,
                default=str,
            )
        )


def cmd_demo(args: argparse.Namespace) -> None:
    settings = get_settings()
    factory = build_session_factory(settings)
    if args.action == "load":
        with session_scope(factory) as s:
            seed_reference_data(s)
            log = ingest(
                s,
                _demo_records(args.days, today_in(settings.timezone)),
                source=DEMO_SOURCE,
                trigger="csv",
                today=today_in(settings.timezone),
                is_demo=True,
            )
            print(
                json.dumps(
                    {
                        "demo_rows_inserted": log.records_inserted,
                        "updated": log.records_updated,
                        "warning": "These are SYNTHETIC prices for development. They are "
                        "flagged is_demo=true, labelled in the UI and never "
                        "sent by SMS.",
                    },
                    indent=2,
                )
            )
    else:
        with session_scope(factory) as s:
            demo_price_ids = select(MarketPrice.id).where(MarketPrice.is_demo.is_(True))
            s.execute(
                update(TraderOfferCheck)
                .where(TraderOfferCheck.market_price_id.in_(demo_price_ids))
                .values(market_price_id=None)
            )
            removed = s.execute(delete(MarketPrice).where(MarketPrice.is_demo.is_(True))).rowcount
            orphan_markets = s.execute(
                delete(Market).where(
                    ~exists().where(MarketPrice.market_id == Market.id),
                    ~exists().where(Subscription.market_id == Market.id),
                    ~exists().where(TraderOfferCheck.market_id == Market.id),
                    ~exists().where(PriceReport.market_id == Market.id),
                )
            ).rowcount
            orphan_districts = s.execute(
                delete(District).where(~exists().where(Market.district_id == District.id))
            ).rowcount
            print(
                json.dumps(
                    {
                        "demo_prices_removed": removed,
                        "markets_removed": orphan_markets,
                        "districts_removed": orphan_districts,
                    }
                )
            )


def cmd_alerts(_: argparse.Namespace) -> None:
    settings = get_settings()
    print(json.dumps(run_alerts(settings, build_session_factory(settings)), indent=2))


def cmd_retry(_: argparse.Namespace) -> None:
    settings = get_settings()
    print(json.dumps({"retried": run_retries(settings, build_session_factory(settings))}))


def cmd_retention(_: argparse.Namespace) -> None:
    settings = get_settings()
    print(json.dumps(run_retention(settings, build_session_factory(settings))))


def main(argv: list[str] | None = None) -> None:
    configure_logging(get_settings().log_level)
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed").set_defaults(func=cmd_seed)
    sub.add_parser("ingest").set_defaults(func=cmd_ingest)
    p = sub.add_parser("import-csv")
    p.add_argument("file")
    p.add_argument("--state", default="Karnataka")
    p.add_argument("--source", default="AGMARKNET_CSV")
    p.set_defaults(func=cmd_import_csv)
    p = sub.add_parser("demo")
    p.add_argument("action", choices=["load", "clear"])
    p.add_argument("--days", type=int, default=120)
    p.set_defaults(func=cmd_demo)
    sub.add_parser("alerts").set_defaults(func=cmd_alerts)
    sub.add_parser("retry-sms").set_defaults(func=cmd_retry)
    sub.add_parser("retention").set_defaults(func=cmd_retention)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()

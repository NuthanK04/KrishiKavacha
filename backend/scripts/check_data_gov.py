"""Probe the data.gov.in mandi price resource and print what it actually returns.

This does not store anything. It answers three questions before we build the
ingestion pipeline in Phase 2:
  1. Is the resource reachable?
  2. Does our API key work?
  3. What fields, units and record counts does it really return for Karnataka?

Usage (from the backend folder, with the virtual environment active):
    python scripts/check_data_gov.py
    python scripts/check_data_gov.py --state Karnataka --limit 5
    python scripts/check_data_gov.py --save ..\\datasets\\samples\\data_gov_probe.json

The API key is read from DATA_GOV_API_KEY in backend/.env (never pass it on the command line).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--state", default="Karnataka")
    parser.add_argument("--commodity", default=None, help="e.g. Tomato")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument(
        "--resource-id",
        default=None,
        help="override DATA_GOV_RESOURCE_ID, e.g. to test the variety-wise daily price resource",
    )
    parser.add_argument("--save", type=Path, default=None, help="write raw JSON response here")
    args = parser.parse_args()

    settings = get_settings()
    api_key = settings.data_gov_api_key.get_secret_value()
    if not api_key:
        print("DATA_GOV_API_KEY is empty in backend/.env.")
        print("Register at https://data.gov.in (My Account -> API key) and add it, then rerun.")
        return 2

    resource_id = args.resource_id or settings.data_gov_resource_id
    url = f"{settings.data_gov_base_url}/resource/{resource_id}"
    params: dict[str, str | int] = {
        "api-key": api_key,
        "format": "json",
        "limit": args.limit,
        "offset": 0,
        "filters[state]": args.state,
    }
    if args.commodity:
        params["filters[commodity]"] = args.commodity

    print(f"GET {url}")
    print(f"filters: state={args.state!r} commodity={args.commodity!r} limit={args.limit}")
    try:
        response = httpx.get(url, params=params, timeout=30.0)
    except httpx.HTTPError as exc:
        print(f"Request failed: {type(exc).__name__}: {exc}")
        return 1

    print(f"HTTP {response.status_code}  content-type={response.headers.get('content-type')}")
    try:
        data = response.json()
    except ValueError:
        print("Response is not JSON. First 500 characters:")
        print(response.text[:500])
        return 1

    if response.status_code != 200:
        print(json.dumps(data, indent=2, ensure_ascii=False)[:1500])
        return 1

    records = data.get("records", [])
    print(f"title: {data.get('title')}")
    print(f"updated: {data.get('updated_date') or data.get('updated')}")
    print(f"total matching records: {data.get('total')}  returned: {len(records)}")
    fields = data.get("field") or data.get("fields") or []
    if fields:
        print("fields:", ", ".join(f"{f.get('id')} ({f.get('type')})" for f in fields))
    for i, record in enumerate(records, start=1):
        print(f"--- record {i} ---")
        print(json.dumps(record, indent=2, ensure_ascii=False))

    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Saved raw response to {args.save}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

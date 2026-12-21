# Data sources

Status of each official source KrishiKavach plans to use. Nothing here is marked
"working" until it has been tested with a real request.

## data.gov.in: Current Daily Price of Various Commodities (Mandi)

| Item | Value |
|---|---|
| Resource ID in the brief | `9ef84268-d588-465a-a308-a864a43d0070` |
| Endpoint | `GET https://api.data.gov.in/resource/{resource_id}?api-key=...&format=json&limit=N&offset=N&filters[state]=Karnataka` |
| Auth | Free API key from a data.gov.in account (passed as the `api-key` query parameter) |
| Origin of data | AGMARKNET portal: daily wholesale minimum, maximum and modal prices |
| Tested status | **Not yet verified** (see findings below) |

### Findings (2026-12-19)

1. **The cloud build environment cannot reach `api.data.gov.in`**: its network
   allowlist blocks the request. This says nothing about whether the API works.
2. **The public dataset page says this resource has no API.** A stored copy of
   https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi
   says "The API for this resource does not exist" and names
   "Variety-wise Daily Market Price" as the web service it comes from. The copy's
   date is unknown, and the ID has worked in community projects before, so the
   only reliable test is a real request with your key.
3. A likely successor is the **Variety-wise Daily Market Prices Data of Commodity**
   dataset: https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity.
   Its resource ID still has to be copied from that page.

### How to verify (on your machine)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python scripts\check_data_gov.py --state Karnataka --limit 5
# If that fails, try the variety-wise resource (copy its ID from the dataset page):
python scripts\check_data_gov.py --resource-id <ID_FROM_PAGE> --state Karnataka --limit 5
# Save a real response as the fixture for Phase 2 parser tests:
python scripts\check_data_gov.py --limit 20 --save ..\datasets\samples\data_gov_karnataka_probe.json
```

Record the result here: HTTP status, the `total` count, the field names, the unit
(expected: rupees per quintal) and the latest `arrival_date` seen for Karnataka.

If it works with a different resource ID, set `DATA_GOV_RESOURCE_ID` in `backend/.env`
and run `python -m app.cli ingest`. The client maps both naming styles it may meet
(`modal_price` and `Modal_x0020_Price`). If neither resource has an API, use the CSV
fallback below.

## AGMARKNET (agmarknet.gov.in)

The primary publisher. CSV fallback: download a report from agmarknet.gov.in
(price and arrivals, by commodity or market), then:

```powershell
python -m app.cli import-csv C:\Downloads\report.csv --state Karnataka --source AGMARKNET_CSV
```

The importer reads AGMARKNET column names such as `District Name`, `Market Name`,
`Modal Price (Rs./Quintal)` and `Price Date`, and takes the unit from the header.
Tested with a fixture in the same format; not yet with a freshly downloaded file.

## e-NAM (enam.gov.in)

Candidate secondary source for traded prices. Access terms not yet reviewed.

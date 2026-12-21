# Inference

Forecasts are produced in batch by `training/train.py --write` and stored in the
`price_forecasts` table. The API serves them read-only at
`GET /api/v1/intelligence/forecasts`, always labelled as estimates.

There is no online model server on purpose: prices update at most a few times a
day, so a nightly batch run is simpler and cheaper. Schedule it after ingestion,
for example with Windows Task Scheduler or a cron job on the worker:

```powershell
cd ml
.\.venv\Scripts\Activate.ps1
$env:DATABASE_URL = "postgresql+psycopg://..."
python -m training.train --horizon 7 --write
```

Publishing is refused when the best model does not beat the naive baseline, and
always refused for models trained with `--include-demo`.

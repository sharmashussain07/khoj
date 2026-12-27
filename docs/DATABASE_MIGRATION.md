# Database Migration Guide

## Schema Changes (`migrations/versions/002_aggregate_crimes.py`)

1. **`datasets` table extensions** (nullable/defaulted for backward compatibility):
   - `data_mode`: `"aggregate"` | `"individual"` | `"synthetic"`
   - `source_name`: Official publisher name
   - `year_range`: Temporal coverage string
   - `granularity`: `"state_monthly"` | `"district_annual"` | `"case_level"` | `"individual_synthetic"`
   - `limitations`: Known dataset caveats
   - `attribution`: License and attribution string
2. **New `aggregate_crimes` table**:
   - `id`, `dataset_id` (FK -> `datasets.id`), `source_id`, `year`, `month` (nullable), `state`, `district`, `reporting_unit`, `unit_type`, `crime_category`, `original_category`, `legal_code`, `crime_count`, `data_granularity`, `source_url`.
3. **`cases` table**: Preserved unchanged for authorized de-identified case-level records and the synthetic demonstration dataset.

## Running Migrations & Importing Data

```sh
python -m alembic upgrade head
python scripts/import_datasets.py
```

`scripts/import_datasets.py` automatically backs up `app.db` to `app.db.bak` before running `alembic upgrade head` and idempotently imports the processed CSVs.

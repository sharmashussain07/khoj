"""Import preprocessed official aggregate crime datasets into Khoj SQLite/PostgreSQL DB.

Backs up existing SQLite DB before running Alembic migrations, then idempotently
imports the processed official datasets into `datasets` and `aggregate_crimes`.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import delete, select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.db import aggregate_crimes, engine, now, rows, sources, write  # noqa: E402

PROC_DIR = ROOT / "data" / "processed"

DATASETS_TO_IMPORT = [
    {
        "file": PROC_DIR / "karnataka_monthly_crime_reviews.csv",
        "label": "Official · Karnataka Crime Review 2021–2026 (State Monthly)",
        "data_mode": "aggregate",
        "source_name": "Karnataka State Police (Police Computer Wing) via karnataka.data.gov.in",
        "year_range": "2021–2026 (Oct)",
        "granularity": "state_monthly",
        "limitations": (
            "Statewide monthly aggregates for Karnataka. India transitioned from IPC to BNS "
            "in July 2024; 2026 covers January–October only. No case-level FIRs or coordinates."
        ),
        "attribution": "Government Open Data License - India (NDSAP) · Karnataka State Police",
    },
    {
        "file": PROC_DIR / "karnataka_district_ncrb_2022.csv",
        "label": "Official · NCRB Karnataka Districts 2022 (SLL / SC-ST / Juvenile)",
        "data_mode": "aggregate",
        "source_name": "National Crime Records Bureau (NCRB), MHA via data.gov.in",
        "year_range": "2022",
        "granularity": "district_annual",
        "limitations": (
            "Annual district and commissionerate aggregates for Special & Local Laws (SLL), "
            "SC/ST atrocities, and juvenile offences in 2022. Summary total columns excluded."
        ),
        "attribution": "Government Open Data License - India (NDSAP) · NCRB",
    },
    {
        "file": PROC_DIR / "karnataka_district_historical_ipc.csv",
        "label": "Official · NCRB Karnataka Districts Historical IPC (2014)",
        "data_mode": "aggregate",
        "source_name": "National Crime Records Bureau (NCRB) Historical District Archive",
        "year_range": "2014",
        "granularity": "district_annual",
        "limitations": (
            "Historical district-level IPC crime counts (2014). Reflects pre-2021 district "
            "boundaries (prior to Vijayanagara creation)."
        ),
        "attribution": "NCRB Open Government Data Archive",
    },
]


def backup_sqlite_if_exists() -> None:
    db_path = ROOT / "app.db"
    if db_path.exists():
        bak = ROOT / "app.db.bak"
        shutil.copy2(db_path, bak)
        print(f"Backed up existing database to {bak}")


def run_alembic_upgrade() -> None:
    res = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Alembic upgrade failed:\n{res.stderr}\n{res.stdout}")
    print("Alembic migration applied: head")


def upsert_aggregate_dataset(spec: dict) -> None:
    csv_path: Path = spec["file"]
    if not csv_path.exists():
        print(f"Skipping missing file: {csv_path}")
        return

    df = pd.read_csv(csv_path)
    if df.empty:
        print(f"Skipping empty file: {csv_path}")
        return

    # Ensure synthetic dataset has explicit metadata
    write(
        sources.update()
        .where(sources.c.label.like("Synthetic%"))
        .values(
            data_mode="synthetic",
            source_name="Synthetic Demo Generator (Khoj)",
            year_range="2016–2018",
            granularity="individual_synthetic",
            limitations="3,764 deterministic synthetic observations for demonstration only; not real police data.",
            attribution="Khoj Academic Prototype",
        )
    )

    existing = rows(select(sources).where(sources.c.label == spec["label"]))
    if existing:
        ds_id = existing[0]["id"]
        write(delete(aggregate_crimes).where(aggregate_crimes.c.dataset_id == ds_id))
        write(
            sources.update()
            .where(sources.c.id == ds_id)
            .values(
                time=now(),
                records=len(df),
                data_mode=spec["data_mode"],
                source_name=spec["source_name"],
                year_range=spec["year_range"],
                granularity=spec["granularity"],
                limitations=spec["limitations"],
                attribution=spec["attribution"],
            )
        )
    else:
        with engine.begin() as conn:
            ds_id = conn.execute(
                sources.insert().values(
                    label=spec["label"],
                    time=now(),
                    records=len(df),
                    data_mode=spec["data_mode"],
                    source_name=spec["source_name"],
                    year_range=spec["year_range"],
                    granularity=spec["granularity"],
                    limitations=spec["limitations"],
                    attribution=spec["attribution"],
                )
            ).inserted_primary_key[0]

    df["dataset_id"] = ds_id
    df["month"] = df["month"].where(df["month"].notna(), None)
    records = df.astype(object).where(df.notna(), None).to_dict("records")

    # Insert in chunks of 1000 for SQLite efficiency
    with engine.begin() as conn:
        for i in range(0, len(records), 1000):
            conn.execute(aggregate_crimes.insert(), records[i : i + 1000])

    print(f"Imported {len(records):,} aggregate rows into dataset #{ds_id}: {spec['label']}")


def main() -> None:
    backup_sqlite_if_exists()
    run_alembic_upgrade()
    import backend.data  # noqa: F401 (ensures synthetic demo dataset is seeded if DB is empty)
    for spec in DATASETS_TO_IMPORT:
        upsert_aggregate_dataset(spec)
    print("Database import complete.")


if __name__ == "__main__":
    main()

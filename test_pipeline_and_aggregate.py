"""Automated tests for Khoj real-data pipeline, aggregate models, NLP, Geo, and reports."""

import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

os.environ.setdefault("DATABASE_URL", "sqlite:///" + tempfile.mktemp())
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("AI_PROVIDER", "local")

from backend.db import aggregate_crimes, engine, now, sources, write
from backend.main import app
from scripts.download_datasets import normalize_ogd_url, sha256_file, verify_format
from scripts.preprocess_datasets import (
    SUMMARY_ROW_RE,
    TOTAL_COL_RE,
    classify_unit_type,
    detect_legal_code,
    normalize_category,
    normalize_district,
    read_csv_flexible,
)


_ADMIN_CLIENT = None


def _admin_client():
    global _ADMIN_CLIENT
    if _ADMIN_CLIENT is not None:
        return _ADMIN_CLIENT
    c = TestClient(app)
    r = c.post(
        "/api/auth/register",
        json={"name": "root", "password": "temporary-test-only"},
    )
    if r.status_code == 409:
        r = c.post(
            "/api/auth/login",
            json={"name": "root", "password": "temporary-test-only"},
        )
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    _ADMIN_CLIENT = c
    return c


def test_download_format_and_checksum(tmp_path):
    csv_file = tmp_path / "good.csv"
    csv_file.write_text("col1,col2\n1,2\n", encoding="utf-8")
    ok, _ = verify_format(csv_file, "csv")
    assert ok
    assert len(sha256_file(csv_file)) == 64

    html_file = tmp_path / "bad.csv"
    html_file.write_text("<!DOCTYPE html><html>Just a moment...</html>", encoding="utf-8")
    ok_bad, reason = verify_format(html_file, "csv")
    assert not ok_bad and "HTML" in reason

    urls = normalize_ogd_url(
        "https://www.data.gov.in/files/ogd20/ogdpv2dms/s3fs-public/TEST.csv"
    )
    assert urls[0] == "https://www.data.gov.in/sites/default/files/TEST.csv"


def test_csv_banner_parsing_and_normalization(tmp_path):
    banner_csv = tmp_path / "banner.csv"
    banner_csv.write_text(
        "CRIME REVIEW FOR THE MONTH OF OCTOBER - 2024,,,,,\n"
        "Sl. No.,Heads Of Crime,Major Head,Minor Heads,During the current month\n"
        "1,A - IPC Crime,Murder (Sec.302/303 IPC),For gain,5\n"
        "Total IPC Crimes,,,,5\n",
        encoding="utf-8",
    )
    df = read_csv_flexible(banner_csv)
    assert df is not None
    assert "Major Head" in df.columns
    assert len(df) == 2
    assert SUMMARY_ROW_RE.match("Total IPC Crimes")
    assert TOTAL_COL_RE.search("Crime (Total) - Col. (7)")


def test_district_and_category_normalization():
    assert normalize_district("Bangalore City") == "Bengaluru Urban"
    assert normalize_district("Bengaluru District") == "Bengaluru Rural"
    assert normalize_district("Mysore") == "Mysuru"
    assert normalize_district("Gulbarga") == "Kalaburagi"
    assert normalize_district("Chamarajnagar") == "Chamarajanagara"
    assert normalize_district("K.Railways") == "Karnataka Railways"
    assert normalize_district("Total District(s)") is None

    assert classify_unit_type("Bengaluru City") == "Commissionerates"
    assert classify_unit_type("Karnataka Railways") == "Railway Police"
    assert classify_unit_type("Hassan") == "District Police"

    assert normalize_category("Murder (Sec.302/303 IPC/103,104 BNS)") == "Murder"
    assert normalize_category("Auto Theft") == "Theft"
    assert detect_legal_code("Murder (Sec.302/303 IPC/103,104 BNS)", 2025) == "IPC/BNS"
    assert detect_legal_code("The Dowry Prohibition Act, 1961", 2022) == "SLL"


def test_alembic_migration_on_fresh_db(tmp_path):
    db_file = tmp_path / "mig_test.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_file}"
    res = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(Path(__file__).resolve().parent),
        env=env,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    insp = inspect(create_engine(env["DATABASE_URL"]))
    assert "aggregate_crimes" in insp.get_table_names()
    cols = {c["name"] for c in insp.get_columns("aggregate_crimes")}
    for req in (
        "source_id",
        "year",
        "month",
        "state",
        "district",
        "reporting_unit",
        "unit_type",
        "crime_category",
        "crime_count",
        "data_granularity",
        "source_url",
    ):
        assert req in cols


def test_aggregate_mode_stats_nlp_geo_and_reports():
    c = _admin_client()
    with engine.begin() as conn:
        ds_id = conn.execute(
            sources.insert().values(
                label="Test Official · Karnataka 2024-2025",
                time=now(),
                records=3,
                data_mode="aggregate",
                source_name="Karnataka State Police Test",
                year_range="2024–2025",
                granularity="district_annual",
                limitations="Test aggregate limitations.",
                attribution="NDSAP",
            )
        ).inserted_primary_key[0]
        conn.execute(
            aggregate_crimes.insert(),
            [
                {
                    "dataset_id": ds_id,
                    "source_id": "test_1",
                    "year": 2024,
                    "month": None,
                    "state": "Karnataka",
                    "district": "Bengaluru Urban",
                    "reporting_unit": "Bengaluru City",
                    "unit_type": "Commissionerates",
                    "crime_category": "Theft",
                    "original_category": "Theft (IPC/BNS)",
                    "legal_code": "IPC/BNS",
                    "crime_count": 1200,
                    "data_granularity": "district_annual",
                    "source_url": "https://karnataka.data.gov.in/",
                },
                {
                    "dataset_id": ds_id,
                    "source_id": "test_1",
                    "year": 2025,
                    "month": None,
                    "state": "Karnataka",
                    "district": "Bengaluru Urban",
                    "reporting_unit": "Bengaluru City",
                    "unit_type": "Commissionerates",
                    "crime_category": "Theft",
                    "original_category": "Theft (BNS)",
                    "legal_code": "IPC/BNS",
                    "crime_count": 1320,
                    "data_granularity": "district_annual",
                    "source_url": "https://karnataka.data.gov.in/",
                },
                {
                    "dataset_id": ds_id,
                    "source_id": "test_1",
                    "year": 2025,
                    "month": None,
                    "state": "Karnataka",
                    "district": "Mysuru",
                    "reporting_unit": "Mysuru City",
                    "unit_type": "Commissionerates",
                    "crime_category": "Cyber Crime",
                    "original_category": "IT Act",
                    "legal_code": "SLL",
                    "crime_count": 400,
                    "data_granularity": "district_annual",
                    "source_url": "https://karnataka.data.gov.in/",
                },
            ],
        )

    # Stats calculation
    st = c.get(f"/api/dashboard/stats?source={ds_id}").json()
    assert st["total"] == 2920
    assert st["mapped"] == 0
    assert st["data_mode"] == "aggregate"

    # Data source switching
    ds_meta = c.get(f"/api/datasets?source={ds_id}").json()
    assert ds_meta["default_source"] == ds_id
    assert "Bengaluru Urban" in ds_meta["districts"]
    assert "Theft" in ds_meta["categories"]

    # Geo: DBSCAN disabled on aggregate, Choropleth active
    geo_hot = c.get(f"/api/geo/hotspots?source={ds_id}").json()
    assert geo_hot["clusters"] == 0 and geo_hot["points"] == []
    choro = c.get(f"/api/geo/choropleth?source={ds_id}").json()
    assert len(choro["districts"]) == 2
    assert choro["districts"][0]["district"] == "Bengaluru Urban"
    assert choro["districts"][0]["count"] == 2520

    # NLP queries
    q1 = c.post(
        "/api/chat/query",
        json={"text": "Show reported theft statistics in Karnataka in 2025", "filters": {"source": ds_id}, "fresh": True},
    ).json()
    assert "1320 total reported crimes" in q1["text"]
    assert q1["refs"] == []

    q2 = c.post(
        "/api/chat/query",
        json={"text": "Compare Bengaluru crime statistics in 2024 and 2025", "filters": {"source": ds_id}, "fresh": True},
    ).json()
    assert "+10.0%" in q2["text"]

    q3 = c.post(
        "/api/chat/query",
        json={"text": "What is the source of these crime statistics?", "filters": {"source": ds_id}, "fresh": True},
    ).json()
    assert "Karnataka State Police Test" in q3["text"]

    q4 = c.post(
        "/api/chat/query",
        json={"text": "Show the available crime categories", "filters": {"source": ds_id}, "fresh": True},
    ).json()
    assert "Theft" in q4["text"] and "Cyber Crime" in q4["text"]

    # Aggregate explorer & reports
    agg_rows = c.get(f"/api/aggregate?source={ds_id}").json()
    assert len(agg_rows) == 3

    for fmt, prefix in [("pdf", b"%PDF"), ("xlsx", b"PK"), ("csv", b"\xef\xbb\xbf")]:
        rep_id = c.post(
            "/api/reports/generate",
            json={"format": fmt, "filters": {"source": ds_id}},
        ).json()["id"]
        assert c.get(f"/api/reports/{rep_id}/download").content.startswith(prefix)

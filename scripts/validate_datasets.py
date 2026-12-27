"""Dataset validation and visualization pipeline for Khoj.

Generates:
1. data/reports/data_quality_report.json
2. data/reports/data_quality_report.md
3. Validation graphs in data/reports/:
   - district_crime_distribution.png
   - crime_category_distribution.png
   - yearly_crime_trends.png
   - missing_values_heatmap.png
   - dataset_coverage_comparison.png
   - raw_vs_processed_counts.png
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
PROC_CSV = ROOT / "data" / "processed" / "aggregate_crime_stats.csv"
MANIFEST_PATH = ROOT / "data" / "metadata" / "download_manifest.json"
PREP_PATH = ROOT / "data" / "metadata" / "preprocessing_summary.json"
REPORTS_DIR = ROOT / "data" / "reports"


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", palette="deep")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    prep = json.loads(PREP_PATH.read_text(encoding="utf-8"))
    df = pd.read_csv(PROC_CSV)

    # Missing values by column
    missing_by_col = {col: int(df[col].isna().sum()) for col in df.columns}

    # 1. District-wise crime distribution (exclude Statewide aggregate)
    dist_df = (
        df[df["district"] != "Statewide"]
        .groupby("district", as_index=False)["crime_count"]
        .sum()
        .sort_values("crime_count", ascending=False)
    )
    plt.figure(figsize=(11, 7))
    sns.barplot(data=dist_df.head(20), y="district", x="crime_count", color="#3678fa")
    plt.title("Top 20 Karnataka Districts by Reported Crime Count (District-Level Datasets)")
    plt.xlabel("Reported Crime Count")
    plt.ylabel("District")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "district_crime_distribution.png", dpi=150)
    plt.close()

    # 2. Crime category distribution
    cat_df = (
        df.groupby("crime_category", as_index=False)["crime_count"]
        .sum()
        .sort_values("crime_count", ascending=False)
    )
    plt.figure(figsize=(11, 6))
    sns.barplot(data=cat_df, y="crime_category", x="crime_count", color="#10b9ac")
    plt.title("Reported Crime Count by Normalized Category (All Official Sources)")
    plt.xlabel("Total Reported Count")
    plt.ylabel("Normalized Crime Category")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "crime_category_distribution.png", dpi=150)
    plt.close()

    # 3. Year-wise trends (split by data_granularity to avoid mixing state & district sums)
    yr_df = (
        df.groupby(["year", "data_granularity"], as_index=False)["crime_count"]
        .sum()
        .sort_values("year")
    )
    plt.figure(figsize=(10, 5))
    sns.lineplot(data=yr_df, x="year", y="crime_count", hue="data_granularity", marker="o", linewidth=2.5)
    plt.axvline(2024, color="#f37379", linestyle="--", alpha=0.8, label="IPC -> BNS Transition (Jul 2024)")
    plt.title("Year-wise Reported Crime Trends by Granularity")
    plt.xlabel("Year")
    plt.ylabel("Reported Crime Count")
    plt.legend()
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "yearly_crime_trends.png", dpi=150)
    plt.close()

    # 4. Missing value visualization
    miss_df = pd.DataFrame({
        "column": list(missing_by_col.keys()),
        "missing_count": list(missing_by_col.values()),
        "missing_pct": [round(100 * v / len(df), 2) if len(df) else 0 for v in missing_by_col.values()],
    })
    plt.figure(figsize=(10, 5))
    sns.barplot(data=miss_df, y="column", x="missing_pct", color="#f7ae45")
    plt.title("Missing Values Percentage by Column (Processed Aggregate Dataset)")
    plt.xlabel("Missing (%)")
    plt.ylabel("Column")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "missing_values_heatmap.png", dpi=150)
    plt.close()

    # 5. Dataset coverage comparison (records by year & granularity)
    cov_df = (
        df.groupby(["year", "data_granularity"], as_index=False)
        .size()
        .rename(columns={"size": "record_count"})
    )
    plt.figure(figsize=(10, 5))
    sns.barplot(data=cov_df, x="year", y="record_count", hue="data_granularity")
    plt.title("Processed Record Coverage by Year and Granularity")
    plt.xlabel("Year")
    plt.ylabel("Processed Aggregate Rows")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "dataset_coverage_comparison.png", dpi=150)
    plt.close()

    # 6. Raw vs processed record counts
    reconcile_df = pd.DataFrame({
        "stage": ["Raw Rows", "Summary/Total Excluded", "Duplicates Removed", "Invalid/Blank Skipped", "Processed Rows"],
        "count": [
            prep["raw_rows"],
            prep["summary_rows_excluded"],
            prep["duplicate_rows_removed"],
            prep["invalid_rows"] + prep["missing_counts"],
            prep["processed_rows"]["total_combined"],
        ],
    })
    plt.figure(figsize=(10, 5))
    sns.barplot(data=reconcile_df, x="stage", y="count", color="#9276ec")
    plt.title("Raw vs Processed Record Count Reconciliation")
    plt.xlabel("Pipeline Stage")
    plt.ylabel("Row Count")
    plt.xticks(rotation=15, ha="right")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "raw_vs_processed_counts.png", dpi=150)
    plt.close()

    downloaded = [d for d in manifest["datasets"] if d.get("status") in ("downloaded", "cached")]
    report = {
        "downloaded_datasets_count": len(downloaded),
        "failed_datasets_count": manifest["summary"]["failed"],
        "total_download_size_bytes": sum(d.get("size_bytes", 0) for d in downloaded),
        "raw_rows": prep["raw_rows"],
        "processed_rows": prep["processed_rows"],
        "missing_values_by_column": missing_by_col,
        "duplicate_files_skipped": prep["duplicate_files_skipped"],
        "duplicate_rows_removed": prep["duplicate_rows_removed"],
        "invalid_rows": prep["invalid_rows"],
        "summary_rows_excluded": prep["summary_rows_excluded"],
        "district_count": len(prep["districts"]),
        "districts": prep["districts"],
        "crime_category_count": len(prep["crime_categories"]),
        "crime_categories": prep["crime_categories"],
        "years_covered": prep["years_covered"],
        "total_reported_crime_counts": prep["total_reported_crime_counts"],
        "legal_codes": prep["legal_codes"],
        "limitations": [
            "Karnataka Police monthly Crime Review CSVs (2021-2026) on karnataka.data.gov.in are state-level monthly aggregates (Statewide), not district-level.",
            "District-level official open data in this pipeline comes from NCRB Crime in India 2022 (SLL, SC/ST, Juvenile tables) and historical NCRB IPC district records (2014).",
            "data.opencity.in is protected by Cloudflare anti-bot challenge and was not scraped; equivalent Karnataka Police CSVs were retrieved from karnataka.data.gov.in.",
            "India transitioned from IPC to Bharatiya Nyaya Sanhita (BNS) in July 2024; year-over-year comparisons across 2024 reflect legal classification changes as well as reported counts.",
            "2026 Karnataka Crime Review covers January through October 2026 (partial year).",
        ],
        "sources": [
            {
                "source_id": d["source_id"],
                "title": d["title"],
                "catalog": d["catalog"],
                "year": d["year"],
                "size_bytes": d.get("size_bytes"),
                "sha256": d.get("sha256"),
                "source_url": d.get("source_url"),
            }
            for d in downloaded
        ],
    }

    (REPORTS_DIR / "data_quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    md_lines = [
        "# Khoj Data Quality & Validation Report",
        "",
        f"- **Datasets Downloaded**: {report['downloaded_datasets_count']} (Failed: {report['failed_datasets_count']})",
        f"- **Total Raw Size**: {report['total_download_size_bytes']:,} bytes",
        f"- **Raw Rows**: {report['raw_rows']:,}",
        f"- **Processed Rows**: {report['processed_rows']['total_combined']:,}",
        f"- **Districts Covered**: {report['district_count']} canonical Karnataka districts/units",
        f"- **Crime Categories**: {report['crime_category_count']} normalized categories",
        f"- **Years Covered**: {', '.join(map(str, report['years_covered']))}",
        "",
        "## Reconciliation",
        f"- Summary/Total rows excluded to prevent double counting: {report['summary_rows_excluded']}",
        f"- Duplicate files skipped: {report['duplicate_files_skipped']}",
        f"- Duplicate rows removed: {report['duplicate_rows_removed']}",
        f"- Invalid/non-numeric rows skipped: {report['invalid_rows']}",
        "",
        "## Missing Values by Column",
    ]
    for k, v in missing_by_col.items():
        md_lines.append(f"- `{k}`: {v}")
    md_lines += ["", "## Known Limitations"] + [f"- {l}" for l in report["limitations"]]
    (REPORTS_DIR / "data_quality_report.md").write_text("\n".join(md_lines), encoding="utf-8")
    print("Validation report and 6 charts saved to", REPORTS_DIR)


if __name__ == "__main__":
    main()

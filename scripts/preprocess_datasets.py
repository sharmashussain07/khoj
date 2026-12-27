"""Preprocessing pipeline for Khoj real crime statistics.

Implements:
- Column name normalization (including multi-row banner headers)
- District name normalization aligned with Karnataka GeoJSON (30+ districts)
- Reporting-unit classification (Commissionerates, District Police, Railway Police, State Total)
- Crime category normalization + original category preservation
- Explicit IPC / BNS / SLL legal code tracking
- Wide-to-long dataset conversion (NCRB tables)
- Missing value handling, duplicate detection, year/month/count validation
- Double-counting prevention (excludes Total/Sub-Total rows & cumulative YTD columns)
- Provenance & source_id tracking
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
META_DIR = ROOT / "data" / "metadata"
MANIFEST_PATH = META_DIR / "download_manifest.json"
GEOJSON_PATH = ROOT / "frontend" / "karnataka_districts.geojson"

CANONICAL_DISTRICTS = {
    "bagalkot": "Bagalkote",
    "bagalkote": "Bagalkote",
    "ballari": "Ballari",
    "bellary": "Ballari",
    "belagavi": "Belagavi",
    "belagavi city": "Belagavi",
    "belagavi district": "Belagavi",
    "belgaum": "Belagavi",
    "belgaum city": "Belagavi",
    "belgaum district": "Belagavi",
    "bengaluru": "Bengaluru Urban",
    "bengaluru city": "Bengaluru Urban",
    "bengaluru urban": "Bengaluru Urban",
    "bangalore": "Bengaluru Urban",
    "bangalore city": "Bengaluru Urban",
    "bangalore urban": "Bengaluru Urban",
    "bengaluru district": "Bengaluru Rural",
    "bengaluru rural": "Bengaluru Rural",
    "bangalore rural": "Bengaluru Rural",
    "bidar": "Bidar",
    "chamarajanagar": "Chamarajanagara",
    "chamarajanagara": "Chamarajanagara",
    "chamarajnagar": "Chamarajanagara",
    "chamrajnagar": "Chamarajanagara",
    "chickballapur": "Chikkaballapura",
    "chikkaballapur": "Chikkaballapura",
    "chikkaballapura": "Chikkaballapura",
    "chikballapur": "Chikkaballapura",
    "chickmagalur": "Chikkamagaluru",
    "chikmagalur": "Chikkamagaluru",
    "chikkamagaluru": "Chikkamagaluru",
    "chitradurga": "Chitradurga",
    "dakshina kannada": "Dakshina Kannada",
    "dakshin kannad": "Dakshina Kannada",
    "mangaluru": "Dakshina Kannada",
    "mangaluru city": "Dakshina Kannada",
    "mangalore": "Dakshina Kannada",
    "mangalore city": "Dakshina Kannada",
    "davanagere": "Davanagere",
    "davangere": "Davanagere",
    "dharwad": "Dharwad",
    "hubballi dharwad city": "Dharwad",
    "hubli-dharwad": "Dharwad",
    "hubballi-dharwad": "Dharwad",
    "gadag": "Gadag",
    "hassan": "Hassan",
    "haveri": "Haveri",
    "kalaburagi": "Kalaburagi",
    "kalaburagi city": "Kalaburagi",
    "kalaburagi district": "Kalaburagi",
    "kalaburgi": "Kalaburagi",
    "kalaburgi city": "Kalaburagi",
    "gulbarga": "Kalaburagi",
    "kodagu": "Kodagu",
    "coorg": "Kodagu",
    "kolar": "Kolar",
    "kgf": "Kolar",
    "k.g.f.": "Kolar",
    "koppal": "Koppal",
    "mandya": "Mandya",
    "mysuru": "Mysuru",
    "mysuru city": "Mysuru",
    "mysuru district": "Mysuru",
    "mysore": "Mysuru",
    "mysore city": "Mysuru",
    "mysore district": "Mysuru",
    "raichur": "Raichur",
    "ramanagara": "Ramanagara",
    "ramanagar": "Ramanagara",
    "shivamogga": "Shivamogga",
    "shimoga": "Shivamogga",
    "tumakuru": "Tumakuru",
    "tumkur": "Tumakuru",
    "udupi": "Udupi",
    "uttara kannada": "Uttara Kannada",
    "uttar kannad": "Uttara Kannada",
    "karwar": "Uttara Kannada",
    "vijayapura": "Vijayapura",
    "bijapur": "Vijayapura",
    "vijayanagara": "Vijayanagara",
    "yadgir": "Yadgir",
    "yadgiri": "Yadgir",
    "karnataka railways": "Karnataka Railways",
    "k.railways": "Karnataka Railways",
    "k.r.p.": "Karnataka Railways",
    "railways": "Karnataka Railways",
    "cid": "Special Unit (CID)",
    "cyber": "Special Unit (Cyber)",
}

MONTH_MAP = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}

SUMMARY_ROW_RE = re.compile(
    r"^(?:total|sub[\s-]*total|grand\s*total|all\s*india|state\s*total|"
    r"total\s+cognizable|total\s+ipc|total\s+sll|total\s+bns|note|source)",
    re.I,
)

TOTAL_COL_RE = re.compile(
    r"\(total\)|grand\s*total|col\.\s*\d+\s*\+|rate\s+of|population|sl\.?\s*no",
    re.I,
)


def normalize_district(raw: str) -> str | None:
    if not isinstance(raw, str):
        return None
    s = re.sub(r"\s+", " ", raw.strip()).rstrip("*# ")
    if not s or SUMMARY_ROW_RE.match(s):
        return None
    key = s.lower()
    if key in CANONICAL_DISTRICTS:
        return CANONICAL_DISTRICTS[key]
    # Strip trailing " district" or " rural" / " urban" fallback
    cleaned = re.sub(r"\s+(?:district|city)$", "", key).strip()
    if cleaned in CANONICAL_DISTRICTS:
        return CANONICAL_DISTRICTS[cleaned]
    return s.title()


def classify_unit_type(unit: str) -> str:
    u = (unit or "").lower()
    if "statewide" in u or "state total" in u:
        return "State Total"
    if "city" in u or "commissionerate" in u or "hubballi" in u:
        return "Commissionerates"
    if "railway" in u:
        return "Railway Police"
    if "cid" in u or "cyber" in u or "special" in u:
        return "Specialized Police Units"
    return "District Police"


def detect_legal_code(text: str, year: int) -> str:
    t = (text or "").lower()
    has_bns = "bns" in t or "bnss" in t
    has_ipc = "ipc" in t
    has_sll = "sll" in t or "act" in t or "ndps" in t or "arms" in t or "pocso" in t or "dowry" in t
    if has_bns and has_ipc:
        return "IPC/BNS"
    if has_bns:
        return "BNS"
    if has_ipc:
        return "IPC"
    if has_sll:
        return "SLL"
    return "IPC/BNS" if year >= 2024 else "IPC"


def normalize_category(raw: str) -> str:
    t = (raw or "").lower()
    if "murder" in t and "attempt" not in t and "culpable" not in t:
        return "Murder"
    if "attempt to commit murder" in t or "attempt to murder" in t:
        return "Attempt to Murder"
    if "theft" in t or "auto theft" in t or "stealing" in t:
        return "Theft"
    if "burglary" in t or "house breaking" in t or "house-breaking" in t or "lurking" in t:
        return "Burglary"
    if "dacoity" in t:
        return "Dacoity"
    if "robbery" in t:
        return "Robbery"
    if "cyber" in t or "it act" in t or "information technology" in t:
        return "Cyber Crime"
    if "rape" in t or "dowry" in t or "women" in t or "modesty" in t or "cruelty by husband" in t or "immoral traffic" in t or "domestic violence" in t:
        return "Crime Against Women"
    if "pocso" in t or "children" in t or "infanticide" in t or "foeticide" in t or "juvenile" in t:
        return "Crime Against Children"
    if "kidnapping" in t or "abduction" in t:
        return "Kidnapping & Abduction"
    if "cheat" in t or "fraud" in t or "forgery" in t or "counterfeit" in t or "criminal breach of trust" in t:
        return "Fraud & Economic Offences"
    if "hurt" in t or "assault" in t or "grievous" in t:
        return "Assault / Hurt"
    if "riot" in t or "unlawful assembly" in t or "public tranquillity" in t:
        return "Riots & Public Order"
    if "negligence" in t or "road accident" in t or "rash driving" in t:
        return "Death / Hurt by Negligence"
    if "sc/st" in t or "atrocities" in t or "scheduled caste" in t or "scheduled tribe" in t:
        return "SC/ST Atrocities"
    if "ndps" in t or "narcotic" in t or "excise" in t or "prohibition" in t or "arms act" in t or "gambling" in t or "sll" in t or "act," in t:
        return "Special & Local Laws (SLL)"
    return "Other IPC/BNS Offences"


def read_csv_flexible(path: Path) -> pd.DataFrame | None:
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            df = pd.read_csv(path, encoding=enc, dtype=str)
            # Check if row 0 is a banner title and row 1 is the real header
            cols_str = " ".join(str(c).lower() for c in df.columns)
            if "unnamed:" in cols_str and len(df) > 2:
                row0 = " ".join(str(x).lower() for x in df.iloc[0].fillna(""))
                if any(k in row0 for k in ["heads", "major", "minor", "sl.", "crime"]):
                    df.columns = [str(x).strip() for x in df.iloc[0].fillna("")]
                    df = df.iloc[1:].reset_index(drop=True)
            return df
        except Exception:
            continue
    return None


def parse_year_month_from_meta(title: str, path: Path) -> tuple[int | None, int | None]:
    txt = f"{title} {path.name}".lower()
    m_yr = re.search(r"\b(20\d{2})\b", txt)
    yr = int(m_yr.group(1)) if m_yr else None
    mo = None
    for name, num in MONTH_MAP.items():
        if re.search(rf"\b{name}\b|[_-]{name}[_-]", txt):
            mo = num
            break
    return yr, mo


def process_karnataka_monthly(manifest_entries: list[dict[str, Any]], stats: dict[str, Any]) -> pd.DataFrame:
    records = []
    seen_periods: set[tuple[int, int]] = set()

    for entry in manifest_entries:
        p = ROOT / entry["local_path"]
        yr, mo = parse_year_month_from_meta(entry.get("title", ""), p)
        if not yr or not mo:
            stats["invalid_rows"] += 1
            continue
        # Prevent duplicate month files (e.g. July 2025 listed in two catalogs)
        if (yr, mo) in seen_periods:
            stats["duplicate_files_skipped"] += 1
            continue
        seen_periods.add((yr, mo))

        df = read_csv_flexible(p)
        if df is None or df.empty:
            continue
        stats["raw_rows"] += len(df)

        # Normalize columns (map first matching column only to avoid duplicate column names)
        col_map = {}
        assigned = set()
        for c in df.columns:
            cl = re.sub(r"\s+", " ", str(c).strip().lower())
            if cl in ("heads crime", "heads of crime", "heads cirme") and "head_group" not in assigned:
                col_map[c] = "head_group"
                assigned.add("head_group")
            elif "major" in cl and "major_head" not in assigned:
                col_map[c] = "major_head"
                assigned.add("major_head")
            elif "minor" in cl and "minor_head" not in assigned:
                col_map[c] = "minor_head"
                assigned.add("minor_head")
            elif "during the current month" in cl and "current_month_count" not in assigned:
                col_map[c] = "current_month_count"
                assigned.add("current_month_count")
        df = df.rename(columns=col_map)
        df = df.loc[:, ~df.columns.duplicated()]
        if "current_month_count" not in df.columns:
            # Fallback: last non-unnamed column
            non_unnamed = [c for c in df.columns if not str(c).startswith("Unnamed") and str(c).strip()]
            if non_unnamed:
                df = df.rename(columns={non_unnamed[-1]: "current_month_count"})
            else:
                continue

        for _, row in df.iterrows():
            major = str(row.get("major_head") or "").strip()
            minor = str(row.get("minor_head") or "").strip()
            head_grp = str(row.get("head_group") or "").strip()
            if major.lower() in ("nan", "none"):
                major = ""
            if minor.lower() in ("nan", "none"):
                minor = ""
            if head_grp.lower() in ("nan", "none"):
                head_grp = ""

            # Skip summary/total rows to prevent double counting
            if any(SUMMARY_ROW_RE.match(x) for x in (head_grp, major, minor) if x):
                stats["summary_rows_excluded"] += 1
                continue

            raw_val = str(row.get("current_month_count") or "").strip().replace(",", "")
            if not raw_val or raw_val.lower() in ("nan", "none", "-", "na", "nil"):
                stats["missing_counts"] += 1
                continue
            try:
                cnt = int(float(raw_val))
            except ValueError:
                stats["invalid_rows"] += 1
                continue
            if cnt < 0:
                stats["invalid_rows"] += 1
                continue

            orig_cat = " - ".join(x for x in (major, minor) if x) or head_grp
            if not orig_cat:
                stats["invalid_rows"] += 1
                continue

            records.append({
                "source_id": entry["source_id"],
                "year": yr,
                "month": mo,
                "state": "Karnataka",
                "district": "Statewide",
                "reporting_unit": "Karnataka State Police (Statewide)",
                "unit_type": "State Total",
                "crime_category": normalize_category(orig_cat),
                "original_category": orig_cat[:240],
                "legal_code": detect_legal_code(f"{head_grp} {orig_cat}", yr),
                "crime_count": cnt,
                "data_granularity": "state_monthly",
                "source_url": entry["source_url"],
            })

    out = pd.DataFrame(records)
    if not out.empty:
        before = len(out)
        out = out.drop_duplicates(
            subset=["year", "month", "state", "district", "reporting_unit", "original_category"]
        )
        stats["duplicate_rows_removed"] += before - len(out)
    return out


def process_ncrb_district_2022(manifest_entries: list[dict[str, Any]], stats: dict[str, Any]) -> pd.DataFrame:
    records = []
    for entry in manifest_entries:
        p = ROOT / entry["local_path"]
        if "District" not in p.name:
            continue
        df = read_csv_flexible(p)
        if df is None or df.empty:
            continue
        stats["raw_rows"] += len(df)

        # Find State/UT and District columns
        state_col = next((c for c in df.columns if "state" in c.lower() and "district" not in c.lower()), None)
        dist_col = next((c for c in df.columns if "district" in c.lower()), None)
        if not state_col or not dist_col:
            continue

        ka_df = df[df[state_col].astype(str).str.strip().str.lower() == "karnataka"].copy()
        if ka_df.empty:
            continue

        metric_cols = [
            c for c in ka_df.columns
            if c not in (state_col, dist_col) and not TOTAL_COL_RE.search(c)
        ]

        for _, row in ka_df.iterrows():
            raw_unit = str(row.get(dist_col) or "").strip()
            norm_dist = normalize_district(raw_unit)
            if not norm_dist:
                stats["summary_rows_excluded"] += 1
                continue
            unit_type = classify_unit_type(raw_unit)

            for mc in metric_cols:
                raw_val = str(row.get(mc) or "").strip().replace(",", "")
                if not raw_val or raw_val.lower() in ("nan", "none", "-", "na", "nil"):
                    stats["missing_counts"] += 1
                    continue
                try:
                    cnt = int(float(raw_val))
                except ValueError:
                    stats["invalid_rows"] += 1
                    continue
                if cnt < 0:
                    stats["invalid_rows"] += 1
                    continue

                # Clean NCRB column suffix " - Col. ( 3)"
                orig_cat = re.sub(r"\s*-\s*\(?\s*Col\.\s*\(?\s*\d+\s*\)?$", "", mc, flags=re.I).strip()
                records.append({
                    "source_id": entry["source_id"],
                    "year": 2022,
                    "month": None,
                    "state": "Karnataka",
                    "district": norm_dist,
                    "reporting_unit": raw_unit,
                    "unit_type": unit_type,
                    "crime_category": normalize_category(orig_cat),
                    "original_category": orig_cat[:240],
                    "legal_code": detect_legal_code(orig_cat, 2022),
                    "crime_count": cnt,
                    "data_granularity": "district_annual",
                    "source_url": entry["source_url"],
                })

    out = pd.DataFrame(records)
    if not out.empty:
        before = len(out)
        out = out.drop_duplicates(
            subset=["source_id", "year", "state", "district", "reporting_unit", "original_category"]
        )
        stats["duplicate_rows_removed"] += before - len(out)
    return out


def process_historical_district_ipc(entry: dict[str, Any], stats: dict[str, Any]) -> pd.DataFrame:
    p = ROOT / entry["local_path"]
    df = read_csv_flexible(p)
    if df is None or df.empty:
        return pd.DataFrame()
    stats["raw_rows"] += len(df)

    ka_df = df[df["States/UTs"].astype(str).str.strip().str.lower() == "karnataka"].copy()
    id_cols = ["States/UTs", "District", "Year"]
    metric_cols = [
        c for c in ka_df.columns
        if c not in id_cols and "total" not in c.lower()
    ]

    records = []
    for _, row in ka_df.iterrows():
        raw_unit = str(row.get("District") or "").strip()
        norm_dist = normalize_district(raw_unit)
        if not norm_dist:
            stats["summary_rows_excluded"] += 1
            continue
        try:
            yr = int(float(str(row.get("Year")).strip()))
        except ValueError:
            stats["invalid_rows"] += 1
            continue
        if not (1990 <= yr <= 2030):
            stats["invalid_rows"] += 1
            continue

        unit_type = classify_unit_type(raw_unit)
        for mc in metric_cols:
            raw_val = str(row.get(mc) or "").strip().replace(",", "")
            if not raw_val or raw_val.lower() in ("nan", "none", "-", "na"):
                stats["missing_counts"] += 1
                continue
            try:
                cnt = int(float(raw_val))
            except ValueError:
                stats["invalid_rows"] += 1
                continue
            if cnt < 0:
                stats["invalid_rows"] += 1
                continue

            orig_cat = mc.replace("_", " ").strip()
            records.append({
                "source_id": entry["source_id"],
                "year": yr,
                "month": None,
                "state": "Karnataka",
                "district": norm_dist,
                "reporting_unit": raw_unit,
                "unit_type": unit_type,
                "crime_category": normalize_category(orig_cat),
                "original_category": orig_cat[:240],
                "legal_code": "IPC",
                "crime_count": cnt,
                "data_granularity": "district_annual",
                "source_url": entry["source_url"],
            })

    out = pd.DataFrame(records)
    if not out.empty:
        before = len(out)
        out = out.drop_duplicates(
            subset=["year", "state", "district", "reporting_unit", "original_category"]
        )
        stats["duplicate_rows_removed"] += before - len(out)
    return out


def main() -> None:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    META_DIR.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    datasets = [d for d in manifest["datasets"] if d.get("status") in ("downloaded", "cached")]

    ka_entries = [d for d in datasets if d["source_id"].startswith("ka_ogd_")]
    ncrb_entries = [d for d in datasets if d["source_id"].startswith("ncrb_202")]
    hist_entries = [d for d in datasets if d["source_id"] == "ncrb_historical_district_ipc"]

    stats: dict[str, Any] = {
        "raw_rows": 0,
        "summary_rows_excluded": 0,
        "missing_counts": 0,
        "invalid_rows": 0,
        "duplicate_files_skipped": 0,
        "duplicate_rows_removed": 0,
    }

    df_ka = process_karnataka_monthly(ka_entries, stats)
    df_ncrb22 = process_ncrb_district_2022(ncrb_entries, stats)
    df_hist = process_historical_district_ipc(hist_entries[0], stats) if hist_entries else pd.DataFrame()

    if not df_ka.empty:
        df_ka.to_csv(PROC_DIR / "karnataka_monthly_crime_reviews.csv", index=False)
    if not df_ncrb22.empty:
        df_ncrb22.to_csv(PROC_DIR / "karnataka_district_ncrb_2022.csv", index=False)
    if not df_hist.empty:
        df_hist.to_csv(PROC_DIR / "karnataka_district_historical_ipc.csv", index=False)

    combined = pd.concat([df_ka, df_ncrb22, df_hist], ignore_index=True)
    combined.to_csv(PROC_DIR / "aggregate_crime_stats.csv", index=False)

    geojson_districts = set()
    if GEOJSON_PATH.exists():
        gj = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
        geojson_districts = {f["properties"]["district"] for f in gj.get("features", [])}

    proc_districts = {d for d in combined["district"].unique() if d != "Statewide"}
    unmatched_geo = sorted(proc_districts - geojson_districts)

    summary = {
        **stats,
        "processed_rows": {
            "karnataka_monthly_crime_reviews": int(len(df_ka)),
            "karnataka_district_ncrb_2022": int(len(df_ncrb22)),
            "karnataka_district_historical_ipc": int(len(df_hist)),
            "total_combined": int(len(combined)),
        },
        "total_reported_crime_counts": {
            "karnataka_monthly_crime_reviews": int(df_ka["crime_count"].sum()) if not df_ka.empty else 0,
            "karnataka_district_ncrb_2022": int(df_ncrb22["crime_count"].sum()) if not df_ncrb22.empty else 0,
            "karnataka_district_historical_ipc": int(df_hist["crime_count"].sum()) if not df_hist.empty else 0,
        },
        "years_covered": sorted(int(y) for y in combined["year"].unique()),
        "districts": sorted(proc_districts),
        "unmatched_with_geojson": unmatched_geo,
        "crime_categories": sorted(combined["crime_category"].unique()),
        "legal_codes": combined["legal_code"].value_counts().to_dict(),
        "granularities": combined["data_granularity"].value_counts().to_dict(),
    }

    out_meta = META_DIR / "preprocessing_summary.json"
    out_meta.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

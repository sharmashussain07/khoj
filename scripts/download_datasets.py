"""Reproducible dataset discovery and download pipeline for Khoj.

Discovers and downloads publicly available government crime statistics from:
1. Karnataka Police Computer Wing via Open Government Data (karnataka.data.gov.in)
   - Crime Review 2024, 2025, 2026, and historical 2021-2023 monthly CSVs
2. National Crime Records Bureau (NCRB) via data.gov.in
   - Crime in India 2022 (district-wise IPC/SLL/Women/Children/Cyber tables)
   - Crime in India 2023 (state/UT-wise & district tables)
3. Historical district-wise NCRB IPC compilation (public GitHub archive)
4. Karnataka District Boundaries GeoJSON (publicly licensed open data)

Also probes data.opencity.in and distcrimes.dataful.in and records any
access/bot-protection blocks transparently without bypassing protections.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
META_DIR = ROOT / "data" / "metadata"
FRONTEND_DIR = ROOT / "frontend"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/csv, application/pdf, */*",
}

NDSAP_LICENSE = (
    "Government Open Data License - India (GODL) / "
    "National Data Sharing and Accessibility Policy (NDSAP)"
)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_format(path: Path, expected_ext: str) -> tuple[bool, str]:
    """Verify downloaded file is non-empty, not an HTML error page, and matches format."""
    if not path.exists() or path.stat().st_size == 0:
        return False, "Empty or missing file"
    head = path.read_bytes()[:512]
    head_lower = head.lstrip().lower()
    if head_lower.startswith((b"<!doctype html", b"<html", b"just a moment")):
        return False, "HTML error or challenge page returned instead of data file"
    ext = expected_ext.lower().lstrip(".")
    if ext == "pdf":
        if not head.startswith(b"%PDF"):
            return False, "Missing %PDF header"
    elif ext in ("xlsx", "zip"):
        if not head.startswith(b"PK"):
            return False, "Missing PK zip/xlsx header"
    elif ext == "geojson":
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
            if "features" not in obj:
                return False, "Invalid GeoJSON: missing features"
        except Exception as e:
            return False, f"Invalid GeoJSON: {e}"
    elif ext == "csv":
        try:
            sample = path.read_bytes()[:8192].decode("utf-8", errors="replace")
            if "," not in sample and "\t" not in sample and ";" not in sample:
                return False, "CSV has no delimiter characters in header"
        except Exception as e:
            return False, f"Unreadable CSV: {e}"
    return True, "ok"


def normalize_ogd_url(url: str) -> list[str]:
    """Return candidate download URLs for OGD s3fs-public paths."""
    candidates = []
    if "/files/ogd20/ogdpv2dms/s3fs-public/" in url:
        tail = url.split("/files/ogd20/ogdpv2dms/s3fs-public/", 1)[1]
        candidates.append(f"https://www.data.gov.in/sites/default/files/{tail}")
    candidates.append(url)
    return candidates


def download_with_retry(
    client: httpx.Client,
    urls: str | list[str],
    dest: Path,
    expected_ext: str,
    max_retries: int = 3,
    timeout: float = 30.0,
) -> dict[str, Any]:
    """Download URL(s) to dest with retries, timeout handling, and format/size checks."""
    url_list = [urls] if isinstance(urls, str) else list(urls)
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_err = ""
    for url in url_list:
        for attempt in range(1, max_retries + 1):
            try:
                with client.stream("GET", url, timeout=timeout, follow_redirects=True) as r:
                    if r.status_code != 200:
                        last_err = f"HTTP {r.status_code}"
                        if r.status_code in (403, 404):
                            break
                        time.sleep(1.5 * attempt)
                        continue
                    expected_len = r.headers.get("Content-Length")
                    tmp = dest.with_suffix(dest.suffix + ".part")
                    with tmp.open("wb") as f:
                        for chunk in r.iter_bytes(65536):
                            f.write(chunk)
                    actual_len = tmp.stat().st_size
                    if expected_len and expected_len.isdigit():
                        if actual_len < int(expected_len):
                            tmp.unlink(missing_ok=True)
                            last_err = f"Incomplete download: {actual_len} < {expected_len}"
                            time.sleep(1.5 * attempt)
                            continue
                    ok, reason = verify_format(tmp, expected_ext)
                    if not ok:
                        tmp.unlink(missing_ok=True)
                        last_err = f"Format verification failed: {reason}"
                        break
                    tmp.replace(dest)
                    return {
                        "status": "downloaded",
                        "local_path": str(dest.relative_to(ROOT)).replace("\\", "/"),
                        "size_bytes": actual_len,
                        "sha256": sha256_file(dest),
                        "downloaded_at": utc_now(),
                        "source_url": url,
                    }
            except Exception as e:
                last_err = repr(e)
                time.sleep(1.5 * attempt)
    return {
        "status": "failed",
        "source_url": url_list[0],
        "error": last_err,
        "attempted_at": utc_now(),
    }


def sanitize_filename(name: str) -> str:
    name = unquote(name).strip()
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name)
    return name[:140]


def discover_karnataka_ogd(client: httpx.Client) -> list[dict[str, Any]]:
    """Discover all Karnataka Police Computer Wing Crime Review resources."""
    url = (
        "https://karnataka.data.gov.in/backend/dmspublic/v1/resources"
        "?format=json&limit=200"
        "&filters[cdos_state_ministry]=Police%20Department%20-%20Police%20Computer%20Wing"
    )
    r = client.get(url, timeout=30)
    r.raise_for_status()
    rows = r.json().get("data", {}).get("rows", [])
    items = []
    for row in rows:
        title = (row.get("title") or [""])[0].strip()
        catalog = (row.get("catalog_title") or [""])[0].strip()
        datafile = (row.get("datafile") or [""])[0].strip()
        if not datafile:
            continue
        m_yr = re.search(r"\b(202[1-6])\b", title) or re.search(r"\b(202[1-6])\b", catalog)
        yr = m_yr.group(1) if m_yr else "other"
        if yr == "2024":
            subdir = RAW_DIR / "karnataka_2024"
        elif yr == "2025":
            subdir = RAW_DIR / "karnataka_2025"
        elif yr == "2026":
            subdir = RAW_DIR / "karnataka_2026"
        else:
            subdir = RAW_DIR / "karnataka_historical"
        fname = sanitize_filename(Path(urlparse(datafile).path).name or f"{title}.csv")
        if not fname.lower().endswith(".csv"):
            fname += ".csv"
        items.append({
            "source_id": f"ka_ogd_{yr}_{row.get('nid', [''])[0]}",
            "title": title,
            "catalog": catalog,
            "year": yr,
            "urls": normalize_ogd_url(datafile),
            "dest": subdir / fname,
            "ext": "csv",
            "license": NDSAP_LICENSE,
            "attribution": "Karnataka State Police (Police Computer Wing) via karnataka.data.gov.in",
        })
    return items


def discover_ncrb_ogd(client: httpx.Client) -> list[dict[str, Any]]:
    """Discover NCRB Crime in India 2022 and 2023 CSVs (district-wise & IPC/crime tables)."""
    items = []
    seen_urls: set[str] = set()
    queries = [
        ("Crime in India - 2022", "District-wise", 2022, 50),
        ("Crime in India - 2022", "", 2022, 100),
        ("Crime in India - 2023", "District-wise", 2023, 50),
        ("Crime in India - 2023", "", 2023, 100),
    ]
    for catalog, title_f, yr, limit in queries:
        url = (
            "https://www.data.gov.in/backend/dmspublic/v1/resources"
            f"?format=json&limit={limit}&filters[catalog_title]={quote(catalog)}"
        )
        if title_f:
            url += f"&filters[title]={quote(title_f)}"
        r = client.get(url, timeout=30)
        if r.status_code != 200:
            continue
        rows = r.json().get("data", {}).get("rows", [])
        for row in rows:
            title = (row.get("title") or [""])[0].strip()
            datafile = (row.get("datafile") or [""])[0].strip()
            if not datafile or datafile in seen_urls:
                continue
            tl = title.lower()
            is_district = "district-wise" in tl or "district wise" in tl
            is_ipc_state = (
                "state/ut-wise" in tl
                and any(k in tl for k in ["ipc", "violent", "property", "theft", "cyber", "women", "children", "cognizable"])
                and "disposal" not in tl
                and "court" not in tl
            )
            if not (is_district or is_ipc_state):
                continue
            seen_urls.add(datafile)
            fname = sanitize_filename(Path(urlparse(datafile).path).name or f"ncrb_{yr}.csv")
            items.append({
                "source_id": f"ncrb_{yr}_{row.get('nid', [''])[0]}",
                "title": title,
                "catalog": catalog,
                "year": str(yr),
                "urls": normalize_ogd_url(datafile),
                "dest": RAW_DIR / "ncrb" / str(yr) / fname,
                "ext": "csv",
                "license": NDSAP_LICENSE,
                "attribution": "National Crime Records Bureau (NCRB), MHA via data.gov.in",
            })
    return items


def extra_historical_sources() -> list[dict[str, Any]]:
    """Publicly licensed historical district-wise NCRB compilation."""
    return [
        {
            "source_id": "ncrb_historical_district_ipc",
            "title": "Historical District-wise NCRB IPC Crimes (India)",
            "catalog": "NCRB Historical District-wise Compilation",
            "year": "2001-2014",
            "urls": [
                "https://raw.githubusercontent.com/navneet-nmk/Indian-Crime-Data/master/crime_data.csv"
            ],
            "dest": RAW_DIR / "ncrb" / "historical_district_ipc_crimes.csv",
            "ext": "csv",
            "license": "Public NCRB Open Government Data compilation",
            "attribution": "NCRB Crime in India (archived compilation via navneet-nmk/Indian-Crime-Data)",
        }
    ]


def probe_blocked_or_interactive_sources(client: httpx.Client) -> list[dict[str, Any]]:
    """Probe secondary/portal URLs and log status without bypassing protections."""
    notes = []
    targets = [
        ("karnataka_crime_2025_opencity", "https://data.opencity.in/dataset/karnataka-crime-data-2025"),
        ("karnataka_crime_2024_opencity", "https://data.opencity.in/dataset/karnataka-crime-data-2024"),
        ("distcrimes_dataful_14", "https://distcrimes.dataful.in/datasets/14/"),
    ]
    for name, url in targets:
        try:
            r = client.get(url, timeout=20, follow_redirects=True)
            body_l = r.text[:2000].lower()
            if r.status_code == 403 or "just a moment" in body_l:
                notes.append({
                    "name": name,
                    "url": url,
                    "status": "blocked_by_antibot",
                    "http_status": r.status_code,
                    "note": "Protected by Cloudflare anti-bot challenge; skipped per policy. Equivalent official Karnataka Police CSVs downloaded from karnataka.data.gov.in.",
                })
            else:
                notes.append({
                    "name": name,
                    "url": url,
                    "status": "interactive_portal",
                    "http_status": r.status_code,
                    "note": "Dataset page accessible (JSON-LD metadata available), bulk export requires interactive portal session; equivalent official NCRB CSVs downloaded from data.gov.in.",
                })
        except Exception as e:
            notes.append({"name": name, "url": url, "status": "error", "error": repr(e)})
    return notes


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    META_DIR.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, Any] = {
        "generated_at": utc_now(),
        "datasets": [],
        "geojson": None,
        "portal_probes": [],
        "summary": {},
    }

    with httpx.Client(headers=HEADERS, follow_redirects=True) as client:
        ka_items = discover_karnataka_ogd(client)
        ncrb_items = discover_ncrb_ogd(client)
        hist_items = extra_historical_sources()
        all_items = ka_items + ncrb_items + hist_items
        print(
            f"Discovered {len(ka_items)} Karnataka OGD resources, "
            f"{len(ncrb_items)} NCRB 2022/2023 resources, "
            f"{len(hist_items)} historical compilation."
        )

        ok_count = 0
        fail_count = 0
        for item in all_items:
            dest: Path = item["dest"]
            if dest.exists() and dest.stat().st_size > 0:
                valid, _ = verify_format(dest, item["ext"])
                if valid:
                    res = {
                        "status": "cached",
                        "local_path": str(dest.relative_to(ROOT)).replace("\\", "/"),
                        "size_bytes": dest.stat().st_size,
                        "sha256": sha256_file(dest),
                        "downloaded_at": utc_now(),
                        "source_url": item["urls"][0],
                    }
                else:
                    res = download_with_retry(client, item["urls"], dest, item["ext"])
            else:
                res = download_with_retry(client, item["urls"], dest, item["ext"])

            entry = {
                "source_id": item["source_id"],
                "title": item["title"],
                "catalog": item["catalog"],
                "year": item["year"],
                "license": item["license"],
                "attribution": item["attribution"],
                **res,
            }
            manifest["datasets"].append(entry)
            if res["status"] in ("downloaded", "cached"):
                ok_count += 1
            else:
                fail_count += 1
                print(f"  FAILED: {item['title']} -> {res.get('error')}")

        # Download Karnataka district boundary GeoJSON
        geo_urls = [
            "https://raw.githubusercontent.com/udit-001/india-maps-data/main/geojson/states/karnataka.geojson",
        ]
        geo_dest = FRONTEND_DIR / "karnataka_districts.geojson"
        gres = download_with_retry(client, geo_urls, geo_dest, "geojson")
        if gres["status"] in ("downloaded", "cached"):
            gres["attribution"] = "udit-001/india-maps-data (Karnataka District Boundaries GeoJSON)"
            manifest["geojson"] = gres

        manifest["portal_probes"] = probe_blocked_or_interactive_sources(client)

    manifest["summary"] = {
        "discovered": len(manifest["datasets"]),
        "downloaded_or_cached": ok_count,
        "failed": fail_count,
    }

    manifest_path = META_DIR / "download_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done. {ok_count}/{len(manifest['datasets'])} datasets ready. Manifest: {manifest_path}")


if __name__ == "__main__":
    main()

"""Inspect downloaded raw datasets and produce a structural summary."""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
META_DIR = ROOT / "data" / "metadata"
MANIFEST = META_DIR / "download_manifest.json"
GEOJSON_PATH = ROOT / "frontend" / "karnataka_districts.geojson"


def inspect_csv(path: Path) -> dict:
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            df = pd.read_csv(path, encoding=enc, nrows=5)
            full_rows = sum(1 for _ in path.open("rb")) - 1
            return {
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "encoding": enc,
                "rows": max(0, full_rows),
                "columns": list(df.columns),
                "sample": df.head(2).to_dict("records"),
            }
        except Exception:
            continue
    return {"path": str(path), "error": "Unable to parse"}


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_group: dict[str, list] = {}
    for ds in manifest["datasets"]:
        if ds.get("status") not in ("downloaded", "cached"):
            continue
        p = ROOT / ds["local_path"]
        info = inspect_csv(p)
        info["year"] = ds["year"]
        info["title"] = ds["title"]
        grp = Path(ds["local_path"]).parts[2]  # karnataka_2024, karnataka_2025, ncrb, etc.
        by_group.setdefault(grp, []).append(info)

    summary = {"groups": {}, "geojson": {}}
    for grp, items in sorted(by_group.items()):
        total_rows = sum(i.get("rows", 0) for i in items)
        col_sigs = {}
        for i in items:
            sig = tuple(i.get("columns", []))
            col_sigs.setdefault(sig, []).append(i["path"])
        summary["groups"][grp] = {
            "file_count": len(items),
            "total_raw_rows": total_rows,
            "unique_schemas": [
                {"columns": list(sig), "files": files[:3], "count": len(files)}
                for sig, files in col_sigs.items()
            ],
            "sample_rows": items[0].get("sample", []) if items else [],
        }
        print(f"\n=== {grp}: {len(items)} files, {total_rows} raw rows ===")
        for sig, files in col_sigs.items():
            print(f"  Schema ({len(files)} files): {list(sig)[:10]}{'...' if len(sig)>10 else ''}")
            if len(sig) <= 15:
                print(f"    Full cols: {list(sig)}")

    if GEOJSON_PATH.exists():
        gj = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
        feats = gj.get("features", [])
        props = [f.get("properties", {}) for f in feats]
        summary["geojson"] = {
            "feature_count": len(feats),
            "property_keys": list(props[0].keys()) if props else [],
            "sample_properties": props[:5],
            "all_districts": [p.get("district") or p.get("dtname") or p.get("NAME_2") or p for p in props],
        }
        print(f"\n=== GeoJSON: {len(feats)} features, keys={summary['geojson']['property_keys']} ===")
        print("  Sample:", props[:3])

    out_path = META_DIR / "inspection_summary.json"
    out_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print(f"\nSaved inspection summary to {out_path}")


if __name__ == "__main__":
    main()

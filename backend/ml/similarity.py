"""Historical record similarity discovery using weighted attribute + spatial distance."""

from __future__ import annotations

import datetime as dt
import math

from sqlalchemy import select

from ..data import cases, dataset_info, rows


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def similar_cases(case_id: int, limit: int = 5) -> dict:
    target_rows = rows(select(cases).where(cases.c.id == case_id))
    if not target_rows:
        return {"case_id": case_id, "similar": [], "message": "Case not found"}
    target = target_rows[0]
    info = dataset_info(target["source"])
    candidates = rows(
        select(cases).where(cases.c.source == target["source"], cases.c.id != case_id)
    )
    if not candidates:
        return {"case_id": case_id, "similar": [], "data_mode": info["data_mode"]}

    try:
        t_date = dt.date.fromisoformat(str(target["date"])[:10])
    except Exception:
        t_date = None

    scored = []
    for c in candidates:
        score = 0.0
        matches = []
        diffs = []

        if c.get("category") == target.get("category"):
            score += 0.35
            matches.append(f"Same category ({c.get('category')})")
        else:
            diffs.append(f"Category: {c.get('category')} vs {target.get('category')}")

        if c.get("district") == target.get("district"):
            score += 0.25
            matches.append(f"Same district ({c.get('district')})")
        else:
            diffs.append(f"District: {c.get('district')} vs {target.get('district')}")

        if target.get("station") and c.get("station") == target.get("station"):
            score += 0.10
            matches.append(f"Same station ({c.get('station')})")
        elif target.get("station") or c.get("station"):
            diffs.append(f"Station: {c.get('station') or 'N/A'} vs {target.get('station') or 'N/A'}")

        if t_date and c.get("date"):
            try:
                c_date = dt.date.fromisoformat(str(c["date"])[:10])
                days = abs((c_date - t_date).days)
                date_sim = max(0.0, 1.0 - days / 365.0)
                score += 0.15 * date_sim
                if days <= 30:
                    matches.append(f"Within {days} days")
                else:
                    diffs.append(f"{days} days apart")
            except Exception:
                pass

        if (
            target.get("lat") is not None
            and target.get("lon") is not None
            and c.get("lat") is not None
            and c.get("lon") is not None
        ):
            d_km = _haversine(float(target["lat"]), float(target["lon"]), float(c["lat"]), float(c["lon"]))
            geo_sim = max(0.0, 1.0 - d_km / 100.0)
            score += 0.15 * geo_sim
            if d_km <= 15:
                matches.append(f"Within {d_km:.1f} km")
            else:
                diffs.append(f"{d_km:.1f} km away")

        scored.append({
            "id": c["id"],
            "date": c.get("date"),
            "district": c.get("district"),
            "category": c.get("category"),
            "station": c.get("station"),
            "similarity_score": round(score, 3),
            "matching_attributes": matches,
            "differences": diffs,
            "explanation": (
                "Matched on " + ", ".join(matches)
                if matches
                else "Low attribute overlap"
            ),
        })

    scored.sort(key=lambda x: x["similarity_score"], reverse=True)
    return {
        "case_id": case_id,
        "data_mode": info["data_mode"],
        "similar": scored[:limit],
        "disclaimer": (
            "Similarity reflects historical attribute and spatial proximity only; "
            "it does not imply that records involve the same individual or operational link."
        ),
    }

"""Temporal pattern analysis: moving averages, seasonality, YoY, and calendar heatmap."""

from __future__ import annotations

import pandas as pd

from ..data import Filters, _validate_filters, agg_query, query, rows

SEASONS = {
    12: "Winter", 1: "Winter", 2: "Winter",
    3: "Summer", 4: "Summer", 5: "Summer",
    6: "Monsoon", 7: "Monsoon", 8: "Monsoon", 9: "Monsoon",
    10: "Post-Monsoon", 11: "Post-Monsoon",
}


def temporal_analysis(f: Filters) -> dict:
    info = _validate_filters(f)
    is_agg = info["data_mode"] == "aggregate"
    r = rows(agg_query(f) if is_agg else query(f))
    if not r:
        return {
            "monthly": [],
            "yearly": [],
            "seasonal": [],
            "calendar_heatmap": [],
            "data_mode": info["data_mode"],
            "missing_periods_note": "No observations in selected scope.",
        }

    df = pd.DataFrame(r)
    if is_agg:
        df["year"] = df["year"].astype(int)
        df["month"] = df["month"].where(df["month"].notna(), None)
        df["count"] = df["crime_count"].astype(int)
    else:
        df["year"] = df["date"].astype(str).str[:4].astype(int)
        df["month"] = df["date"].astype(str).str[5:7].astype(int)
        df["count"] = 1

    # Yearly comparison
    ys = df.groupby("year")["count"].sum().sort_index()
    yearly = [{"year": int(y), "count": int(c)} for y, c in ys.items()]
    for prev, cur in zip(yearly, yearly[1:]):
        if prev["count"] > 0:
            cur["yoy_pct"] = round(100.0 * (cur["count"] / prev["count"] - 1.0), 1)

    # Monthly series + 3-month & 6-month historical moving averages
    m_df = df[df["month"].notna()].copy()
    monthly = []
    seasonal = []
    calendar_heatmap = []
    missing_count = 0

    if not m_df.empty:
        m_df["month"] = m_df["month"].astype(int)
        m_df["ym"] = m_df["year"].astype(str) + "-" + m_df["month"].astype(str).str.zfill(2)
        ms = m_df.groupby(["year", "month", "ym"], as_index=False)["count"].sum().sort_values(["year", "month"])
        ms["ma3"] = ms["count"].rolling(3, min_periods=1).mean().round(1)
        ms["ma6"] = ms["count"].rolling(6, min_periods=1).mean().round(1)
        monthly = [
            {
                "ym": str(row["ym"]),
                "year": int(row["year"]),
                "month": int(row["month"]),
                "count": int(row["count"]),
                "ma3": float(row["ma3"]),
                "ma6": float(row["ma6"]),
            }
            for _, row in ms.iterrows()
        ]

        # Calendar heatmap distinguishing missing periods from confirmed 0
        obs_map = {(int(row["year"]), int(row["month"])): int(row["count"]) for _, row in ms.iterrows()}
        for yr in sorted(m_df["year"].unique()):
            for mo in range(1, 13):
                if (int(yr), mo) in obs_map:
                    calendar_heatmap.append({
                        "year": int(yr),
                        "month": mo,
                        "count": obs_map[(int(yr), mo)],
                        "is_missing": False,
                    })
                else:
                    missing_count += 1
                    calendar_heatmap.append({
                        "year": int(yr),
                        "month": mo,
                        "count": None,
                        "is_missing": True,
                    })

        # Seasonal breakdown
        m_df["season"] = m_df["month"].map(SEASONS)
        ss = m_df.groupby("season")["count"].sum()
        seasonal = [{"season": str(k), "count": int(v)} for k, v in ss.items()]

    return {
        "monthly": monthly,
        "yearly": yearly,
        "seasonal": seasonal,
        "calendar_heatmap": calendar_heatmap,
        "missing_month_slots": missing_count,
        "data_mode": info["data_mode"],
        "disclaimer": (
            "Historical observed counts and moving averages only (no forecasts). "
            "Missing periods are marked separately from confirmed zero counts."
        ),
    }

"""Isolation Forest anomaly detection on aggregated historical crime series.

Computes strictly causal (prior-only) rolling baselines to avoid future-data leakage.
Never classifies individuals or treats statistical anomalies as proof of crime.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from ..data import Filters, _validate_filters, agg_query, query, rows


def _prepare_series(f: Filters) -> tuple[pd.DataFrame, str]:
    info = _validate_filters(f)
    if info["data_mode"] == "aggregate":
        r = rows(agg_query(f))
        if not r:
            return pd.DataFrame(), info["data_mode"]
        df = pd.DataFrame(r)
        df["month"] = df["month"].fillna(0).astype(int)
        grp = (
            df.groupby(["district", "crime_category", "year", "month"], as_index=False)["crime_count"]
            .sum()
            .rename(columns={"crime_category": "category", "crime_count": "count"})
        )
    else:
        r = rows(query(f))
        if not r:
            return pd.DataFrame(), info["data_mode"]
        df = pd.DataFrame(r)
        df["year"] = df["date"].astype(str).str[:4].astype(int)
        df["month"] = df["date"].astype(str).str[5:7].astype(int)
        grp = (
            df.groupby(["district", "category", "year", "month"], as_index=False)
            .size()
            .rename(columns={"size": "count"})
        )

    grp = grp.sort_values(["district", "category", "year", "month"]).reset_index(drop=True)
    # Causal (prior-only) rolling baseline per (district, category) to avoid future leakage
    grp["prior_avg"] = (
        grp.groupby(["district", "category"])["count"]
        .transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    )
    grp["prior_std"] = (
        grp.groupby(["district", "category"])["count"]
        .transform(lambda s: s.shift(1).rolling(3, min_periods=1).std())
        .fillna(0.0)
    )
    grp["prior_avg"] = grp["prior_avg"].fillna(grp["count"].astype(float))
    grp["pct_change"] = np.where(
        grp["prior_avg"] > 0,
        100.0 * (grp["count"] - grp["prior_avg"]) / grp["prior_avg"],
        0.0,
    )
    return grp, info["data_mode"]


def detect_anomalies(
    f: Filters,
    contamination: float = 0.08,
    random_state: int = 42,
    limit: int = 25,
) -> dict:
    grp, data_mode = _prepare_series(f)
    if grp.empty or len(grp) < 6:
        return {
            "anomalies": [],
            "total_periods": int(len(grp)),
            "flagged_count": 0,
            "data_mode": data_mode,
            "disclaimer": "Insufficient historical periods (minimum 6 required) for Isolation Forest baseline.",
        }

    feats = grp[["count", "prior_avg", "pct_change", "prior_std"]].to_numpy(dtype=float)
    model = IsolationForest(
        contamination=min(max(contamination, 0.01), 0.35),
        random_state=random_state,
        n_estimators=100,
    )
    preds = model.fit_predict(feats)
    scores = -model.decision_function(feats)  # higher = more anomalous

    grp["anomaly_score"] = np.round(scores, 4)
    grp["is_anomaly"] = preds == -1

    flagged = grp[grp["is_anomaly"]].sort_values("anomaly_score", ascending=False).head(limit)
    results = []
    for _, row in flagged.iterrows():
        diff = float(row["count"] - row["prior_avg"])
        direction = "above" if diff >= 0 else "below"
        period_str = f"{int(row['year'])}-{int(row['month']):02d}" if int(row["month"]) > 0 else str(int(row["year"]))
        results.append({
            "period": period_str,
            "year": int(row["year"]),
            "month": int(row["month"]) if int(row["month"]) > 0 else None,
            "district": str(row["district"]),
            "category": str(row["category"]),
            "observed_count": int(row["count"]),
            "historical_baseline": round(float(row["prior_avg"]), 2),
            "historical_std": round(float(row["prior_std"]), 2),
            "pct_change": round(float(row["pct_change"]), 1),
            "anomaly_score": float(row["anomaly_score"]),
            "explanation": (
                f"Observed {int(row['count'])} vs prior baseline {row['prior_avg']:.1f} "
                f"({row['pct_change']:+.1f}%, {direction} prior rolling average). "
                "Statistical deviation only; not proof of criminal activity."
            ),
        })

    return {
        "anomalies": results,
        "total_periods": int(len(grp)),
        "flagged_count": int(grp["is_anomaly"].sum()),
        "score_stats": {
            "min": round(float(scores.min()), 4),
            "median": round(float(np.median(scores)), 4),
            "max": round(float(scores.max()), 4),
        },
        "data_mode": data_mode,
        "disclaimer": (
            "Isolation Forest identifies statistical deviations from prior historical baselines. "
            "Never used to classify individuals or imply causation."
        ),
    }

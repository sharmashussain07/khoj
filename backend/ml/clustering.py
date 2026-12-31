"""Advanced hotspot clustering comparison: DBSCAN, HDBSCAN, and K-Means."""

from __future__ import annotations

import numpy as np
from sklearn.cluster import DBSCAN, HDBSCAN, KMeans
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sqlalchemy import func, select

from ..data import Filters, dataset_info, query, rows


def _clustering_metrics(xy_km: np.ndarray, labels: np.ndarray) -> dict:
    mask = labels != -1
    unique_clusters = set(labels[mask])
    n_clusters = len(unique_clusters)
    noise_ratio = round(float((labels == -1).sum() / len(labels)), 4) if len(labels) else 0.0
    if n_clusters < 2 or mask.sum() <= n_clusters:
        return {
            "clusters": n_clusters,
            "noise_ratio": noise_ratio,
            "silhouette": None,
            "davies_bouldin": None,
            "calinski_harabasz": None,
        }
    x_valid = xy_km[mask]
    l_valid = labels[mask]
    return {
        "clusters": n_clusters,
        "noise_ratio": noise_ratio,
        "silhouette": round(float(silhouette_score(x_valid, l_valid)), 4),
        "davies_bouldin": round(float(davies_bouldin_score(x_valid, l_valid)), 4),
        "calinski_harabasz": round(float(calinski_harabasz_score(x_valid, l_valid)), 2),
    }


def _project_km(pts: list[dict]) -> np.ndarray:
    lats = np.array([float(p["lat"]) for p in pts])
    lons = np.array([float(p["lon"]) for p in pts])
    mean_lat = np.radians(lats.mean())
    x_km = lons * 111.32 * np.cos(mean_lat)
    y_km = lats * 110.574
    return np.column_stack([y_km, x_km])


def compare_clustering(
    f: Filters,
    km: float = 16.0,
    minimum: int = 12,
    k: int = 5,
    algorithm: str = "all",
) -> dict:
    info = dataset_info(f.source)
    if info["data_mode"] == "aggregate":
        return {
            "data_mode": "aggregate",
            "algorithms": {},
            "message": "Spatial clustering (DBSCAN, HDBSCAN, K-Means) is disabled for aggregate datasets without legitimate case-level coordinates.",
        }

    sub = query(f).order_by(None).subquery()
    pts = rows(
        select(sub.c.lat, sub.c.lon, func.count().label("count"))
        .where(sub.c.lat != None)
        .group_by(sub.c.lat, sub.c.lon)
        .order_by(sub.c.lat, sub.c.lon)
    )
    if len(pts) < 3:
        return {
            "data_mode": info["data_mode"],
            "algorithms": {},
            "message": "Insufficient coordinate points for clustering comparison.",
        }

    xy_rad = np.radians([[p["lat"], p["lon"]] for p in pts])
    xy_km = _project_km(pts)
    weights = np.array([p["count"] for p in pts])

    algos = {}

    if algorithm in ("all", "dbscan"):
        db_labels = DBSCAN(
            eps=km / 6371.0088,
            min_samples=minimum,
            metric="haversine",
            algorithm="ball_tree",
        ).fit_predict(xy_rad, sample_weight=weights)
        algos["dbscan"] = {
            **_clustering_metrics(xy_km, db_labels),
            "points": [dict(p, cluster=int(l)) for p, l in zip(pts, db_labels)],
        }

    if algorithm in ("all", "hdbscan"):
        min_cs = max(2, min(minimum, max(2, len(pts) // 4)))
        hdb_labels = HDBSCAN(min_cluster_size=min_cs, metric="euclidean").fit_predict(xy_km)
        algos["hdbscan"] = {
            **_clustering_metrics(xy_km, hdb_labels),
            "points": [dict(p, cluster=int(l)) for p, l in zip(pts, hdb_labels)],
        }

    if algorithm in ("all", "kmeans"):
        n_k = min(max(2, k), len(pts) - 1)
        km_labels = KMeans(n_clusters=n_k, random_state=42, n_init=10).fit_predict(
            xy_km, sample_weight=weights
        )
        algos["kmeans"] = {
            **_clustering_metrics(xy_km, km_labels),
            "points": [dict(p, cluster=int(l)) for p, l in zip(pts, km_labels)],
        }

    return {
        "data_mode": info["data_mode"],
        "total_grid_points": len(pts),
        "total_records": int(weights.sum()),
        "algorithms": algos,
    }

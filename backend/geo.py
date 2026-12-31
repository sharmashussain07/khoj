from .data import *
from .data import _validate_filters
from sklearn.cluster import DBSCAN
import threading

_GEO_CACHE: dict[tuple, dict] = {}
_CACHE_LOCK = threading.Lock()
_CACHE_VERSION = 0


def invalidate_geo_cache() -> int:
    global _CACHE_VERSION
    with _CACHE_LOCK:
        _GEO_CACHE.clear()
        _CACHE_VERSION += 1
        return _CACHE_VERSION


def _cache_key(kind: str, f: Filters, extra: tuple = ()) -> tuple:
    info = dataset_info(f.source)
    return (
        _CACHE_VERSION,
        kind,
        f.source,
        info.get("time"),
        f.district,
        f.category,
        str(f.start or ""),
        str(f.end or ""),
        extra,
    )


def _cached(key: tuple, fn):
    with _CACHE_LOCK:
        if key in _GEO_CACHE:
            return _GEO_CACHE[key]
    val = fn()
    with _CACHE_LOCK:
        if len(_GEO_CACHE) > 256:
            _GEO_CACHE.clear()
        _GEO_CACHE[key] = val
    return val


def haversine_km(lat1: float, lon1: float, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    r = 6371.0088
    p1 = np.radians(lat1)
    p2 = np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def cluster(f, km=16, minimum=12):
    info = dataset_info(f.source)
    if info["data_mode"] == "aggregate":
        return dict(
            points=[],
            clusters=0,
            noise=0,
            mode="aggregate",
            message="DBSCAN spatial clustering is disabled for aggregate datasets without legitimate case-level coordinates.",
        )
    key = _cache_key("dbscan", f, (float(km), int(minimum)))

    def compute():
        # Group duplicate grid points before fitting to reduce neighborhood memory.
        sub = query(f).order_by(None).subquery()
        pts = rows(
            select(sub.c.lat, sub.c.lon, func.count().label("count"))
            .where(sub.c.lat != None)
            .group_by(sub.c.lat, sub.c.lon)
            .order_by(sub.c.lat, sub.c.lon)
        )
        if not pts:
            return dict(points=[], clusters=0, noise=0)
        xy = np.radians([[p["lat"], p["lon"]] for p in pts])
        weights = np.array([p["count"] for p in pts])
        labels = DBSCAN(
            eps=km / 6371.0088,
            min_samples=minimum,
            metric="haversine",
            algorithm="ball_tree",
        ).fit_predict(xy, sample_weight=weights)
        for p, l in zip(pts, labels):
            p["cluster"] = int(l)
        return dict(
            points=pts,
            clusters=int(labels.max() + 1),
            noise=int(weights[labels == -1].sum()),
        )

    return _cached(key, compute)


def choropleth(f: Filters):
    info = _validate_filters(f)
    key = _cache_key("choropleth", f)

    def compute():
        if info["data_mode"] == "aggregate":
            q = agg_query(f).order_by(None).subquery()
            res = rows(
                select(q.c.district, func.sum(q.c.crime_count).label("count"))
                .where(q.c.district != "Statewide")
                .group_by(q.c.district)
                .order_by(desc("count"))
            )
            districts = [
                dict(district=r["district"], geo_district=r["district"], count=int(r["count"]))
                for r in res
            ]
        else:
            q = query(f).order_by(None).subquery()
            res = rows(
                select(q.c.district, func.count().label("count"))
                .group_by(q.c.district)
                .order_by(desc("count"))
            )
            geo_map = {
                "Bengaluru": "Bengaluru Urban",
                "Chikkaballapur": "Chikkaballapura",
            }
            districts = [
                dict(
                    district=r["district"],
                    geo_district=geo_map.get(r["district"], r["district"]),
                    count=int(r["count"]),
                )
                for r in res
            ]
        return dict(
            districts=districts,
            data_mode=info["data_mode"],
            granularity=info.get("granularity"),
            source_name=info.get("source_name") or info["label"],
            year_range=info.get("year_range"),
            attribution=info.get("attribution"),
            limitations=info.get("limitations"),
        )

    return _cached(key, compute)


def radius_search(
    lat: float,
    lon: float,
    radius_km: float,
    f: Filters,
) -> dict:
    info = _validate_filters(f)
    if info["data_mode"] == "aggregate":
        return {
            "total": 0,
            "incidents": [],
            "categories": [],
            "trends": [],
            "center": {"lat": lat, "lon": lon},
            "radius_km": radius_km,
            "data_mode": "aggregate",
            "message": "Location radius search requires case-level coordinates; unavailable for aggregate-only datasets.",
        }
    key = _cache_key("radius", f, (round(lat, 4), round(lon, 4), round(radius_km, 2)))

    def compute():
        q = query(f).where(cases.c.lat != None, cases.c.lon != None)
        all_rows = rows(q)
        if not all_rows:
            return {
                "total": 0,
                "incidents": [],
                "categories": [],
                "trends": [],
                "center": {"lat": lat, "lon": lon},
                "radius_km": radius_km,
                "data_mode": info["data_mode"],
            }
        lats = np.array([float(r["lat"]) for r in all_rows])
        lons = np.array([float(r["lon"]) for r in all_rows])
        dists = haversine_km(lat, lon, lats, lons)
        matched = []
        for r, d_km in zip(all_rows, dists):
            if d_km <= radius_km:
                item = dict(r)
                item["distance_km"] = round(float(d_km), 2)
                matched.append(item)
        matched.sort(key=lambda x: (x["distance_km"], x["date"]))
        if not matched:
            return {
                "total": 0,
                "incidents": [],
                "categories": [],
                "trends": [],
                "center": {"lat": lat, "lon": lon},
                "radius_km": radius_km,
                "data_mode": info["data_mode"],
            }
        df = pd.DataFrame(matched)
        cats_bd = [
            {"name": str(k), "value": int(v)}
            for k, v in df["category"].value_counts().items()
        ]
        trends = [
            {"name": str(k), "value": int(v)}
            for k, v in df["date"].astype(str).str[:7].value_counts().sort_index().items()
        ]
        return {
            "total": len(matched),
            "incidents": matched[:200],
            "categories": cats_bd,
            "trends": trends,
            "center": {"lat": lat, "lon": lon},
            "radius_km": radius_km,
            "data_mode": info["data_mode"],
        }

    return _cached(key, compute)


def station_analysis(station_name: str, f: Filters) -> dict:
    info = _validate_filters(f)
    if info["data_mode"] == "aggregate":
        q = agg_query(f).where(aggregate_crimes.c.reporting_unit == station_name)
        r = rows(q)
        if not r:
            return {
                "station": station_name,
                "total": 0,
                "categories": [],
                "trends": [],
                "points": [],
                "comparison": [],
                "data_mode": "aggregate",
                "message": "No matching reporting unit in this aggregate dataset.",
            }
        df = pd.DataFrame(r)
        cats_bd = [
            {"name": str(k), "value": int(v)}
            for k, v in df.groupby("crime_category")["crime_count"].sum().sort_values(ascending=False).items()
        ]
        trends = [
            {"name": str(int(k)), "value": int(v)}
            for k, v in df.groupby("year")["crime_count"].sum().sort_index().items()
        ]
        comp_rows = rows(
            select(
                aggregate_crimes.c.reporting_unit.label("station"),
                func.sum(aggregate_crimes.c.crime_count).label("count"),
            )
            .where(aggregate_crimes.c.dataset_id == f.source, aggregate_crimes.c.reporting_unit != None)
            .group_by(aggregate_crimes.c.reporting_unit)
            .order_by(desc("count"))
            .limit(10)
        )
        return {
            "station": station_name,
            "total": int(df["crime_count"].sum()),
            "categories": cats_bd,
            "trends": trends,
            "points": [],
            "comparison": [dict(x) for x in comp_rows],
            "data_mode": "aggregate",
        }

    q = query(f).where(cases.c.station == station_name)
    r = rows(q)
    if not r:
        return {
            "station": station_name,
            "total": 0,
            "categories": [],
            "trends": [],
            "points": [],
            "comparison": [],
            "data_mode": info["data_mode"],
            "message": "No records with this police station identifier in the selected dataset.",
        }
    df = pd.DataFrame(r)
    cats_bd = [
        {"name": str(k), "value": int(v)}
        for k, v in df["category"].value_counts().items()
    ]
    trends = [
        {"name": str(k), "value": int(v)}
        for k, v in df["date"].astype(str).str[:7].value_counts().sort_index().items()
    ]
    pts_df = df[df["lat"].notna() & df["lon"].notna()]
    points = []
    if not pts_df.empty:
        for (lt, ln), grp in pts_df.groupby(["lat", "lon"]):
            points.append({"lat": float(lt), "lon": float(ln), "count": int(len(grp)), "cluster": 0})
    comp_rows = rows(
        select(cases.c.station, func.count().label("count"))
        .where(cases.c.source == f.source, cases.c.station != None)
        .group_by(cases.c.station)
        .order_by(desc("count"))
        .limit(10)
    )
    return {
        "station": station_name,
        "total": len(r),
        "categories": cats_bd,
        "trends": trends,
        "points": points,
        "comparison": [dict(x) for x in comp_rows],
        "data_mode": info["data_mode"],
    }


if __name__ == "__main__":
    from reportlab.pdfgen.canvas import Canvas

    c = Canvas("docs/sensitivity.pdf")
    for j, km in enumerate([6, 12, 16, 24]):
        d = cluster(Filters(), km)
        y = 780 - j * 190
        c.drawString(
            40,
            y,
            f"Synthetic | {km} km | minimum 12 | clusters {d['clusters']} | noise {d['noise']}",
        )
        for p in d["points"]:
            c.setFillColorRGB(0.45, 0.48, 0.55) if p[
                "cluster"
            ] == -1 else c.setFillColorRGB(0.1, 0.3 + (p["cluster"] % 5) * 0.12, 0.85)
            c.circle(
                55 + 260 * (p["lon"] - 75.7),
                y - 160 + 75 * (p["lat"] - 12),
                2,
                fill=1,
                stroke=0,
            )
        c.setFillColorRGB(0, 0, 0)
    c.save()

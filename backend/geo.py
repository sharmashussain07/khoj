from .data import *
from .data import _validate_filters
from sklearn.cluster import DBSCAN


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


def choropleth(f: Filters):
    info = _validate_filters(f)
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

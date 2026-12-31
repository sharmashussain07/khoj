from .db import *
import pandas as pd, numpy as np, io, zipfile
from pydantic import BaseModel, Field
from fastapi import HTTPException

cities = {
    "Bengaluru": (12.97, 77.59),
    "Mysuru": (12.3, 76.64),
    "Mandya": (12.52, 76.9),
    "Hassan": (13, 76.1),
    "Tumakuru": (13.34, 77.1),
    "Kolar": (13.14, 78.13),
    "Ramanagara": (12.72, 77.28),
    "Chikkaballapur": (13.43, 77.73),
}
cats = ["Theft", "Burglary", "Fraud", "Assault", "Robbery", "Vandalism"]


def save(frame, label, data_mode="individual", source_name="Administrator Upload", year_range="", granularity="case_level", limitations="Authorized de-identified case-level records.", attribution="Khoj"):
    with engine.begin() as c:
        key = c.execute(
            sources.insert().values(
                label=label,
                time=now(),
                records=len(frame),
                data_mode=data_mode,
                source_name=source_name,
                year_range=year_range,
                granularity=granularity,
                limitations=limitations,
                attribution=attribution,
            )
        ).inserted_primary_key[0]
        c.execute(cases.insert(), frame.assign(source=key).to_dict("records"))


if not rows(select(sources)):
    rng = np.random.default_rng(417)
    sample = []
    for i in range(3764):
        d = rng.choice(list(cities), p=[0.34, 0.18, 0.12, 0.1, 0.09, 0.07, 0.06, 0.04])
        day = dt.date(2016, 1, 1) + dt.timedelta(days=int(1096 * rng.random() ** 0.8))
        x, y = np.round(cities[d] + rng.normal(0, 0.09, 2), 1)
        sample.append(
            [
                day.isoformat(),
                str(d),
                str(rng.choice(cats, p=[0.36, 0.21, 0.17, 0.13, 0.08, 0.05])),
                x,
                y,
            ]
        )
    save(
        pd.DataFrame(sample, columns=["date", "district", "category", "lat", "lon"]),
        "Synthetic · Karnataka 2016–18",
        data_mode="synthetic",
        source_name="Synthetic Demo Generator (Khoj)",
        year_range="2016–2018",
        granularity="individual_synthetic",
        limitations="3,764 deterministic synthetic observations for demonstration only; not real police data.",
        attribution="Khoj Academic Prototype",
    )


def dataset_info(source_id: int) -> dict:
    r = rows(select(sources).where(sources.c.id == source_id))
    if not r:
        raise HTTPException(404, "Dataset not found")
    d = r[0]
    if not d.get("data_mode"):
        d["data_mode"] = "synthetic" if str(d.get("label", "")).startswith("Synthetic") else "individual"
    return d


def default_source_id() -> int:
    agg = rows(select(sources.c.id).where(sources.c.data_mode == "aggregate").order_by(sources.c.id).limit(1))
    if agg:
        return agg[0]["id"]
    first = rows(select(sources.c.id).order_by(sources.c.id).limit(1))
    return first[0]["id"] if first else 1


def available_districts(source_id: int) -> list[str]:
    info = dataset_info(source_id)
    if info["data_mode"] == "aggregate":
        res = rows(
            select(aggregate_crimes.c.district)
            .where(aggregate_crimes.c.dataset_id == source_id)
            .distinct()
            .order_by(aggregate_crimes.c.district)
        )
        return [r["district"] for r in res if r["district"]]
    return list(cities)


def available_categories(source_id: int) -> list[str]:
    info = dataset_info(source_id)
    if info["data_mode"] == "aggregate":
        res = rows(
            select(aggregate_crimes.c.crime_category)
            .where(aggregate_crimes.c.dataset_id == source_id)
            .distinct()
            .order_by(aggregate_crimes.c.crime_category)
        )
        return [r["crime_category"] for r in res if r["crime_category"]]
    return list(cats)


def vocab(source_id: int) -> dict:
    info = dataset_info(source_id)
    dists = available_districts(source_id)
    cat_list = available_categories(source_id)
    if info["data_mode"] == "aggregate":
        yrs = [
            int(r["year"])
            for r in rows(
                select(aggregate_crimes.c.year)
                .where(aggregate_crimes.c.dataset_id == source_id)
                .distinct()
                .order_by(aggregate_crimes.c.year)
            )
            if r["year"] is not None
        ]
        st_rows = rows(
            select(aggregate_crimes.c.reporting_unit)
            .where(aggregate_crimes.c.dataset_id == source_id, aggregate_crimes.c.reporting_unit != None)
            .distinct()
            .order_by(aggregate_crimes.c.reporting_unit)
        )
        stations = [r["reporting_unit"] for r in st_rows if r["reporting_unit"]]
        combos = rows(
            select(
                aggregate_crimes.c.district,
                aggregate_crimes.c.crime_category.label("category"),
                func.sum(aggregate_crimes.c.crime_count).label("count"),
            )
            .where(aggregate_crimes.c.dataset_id == source_id)
            .group_by(aggregate_crimes.c.district, aggregate_crimes.c.crime_category)
            .order_by(desc("count"))
            .limit(20)
        )
        date_range = {
            "min": f"{min(yrs)}-01-01" if yrs else None,
            "max": f"{max(yrs)}-12-31" if yrs else None,
        }
    else:
        dr = rows(
            select(func.min(cases.c.date).label("mn"), func.max(cases.c.date).label("mx"))
            .where(cases.c.source == source_id)
        )
        mn = dr[0]["mn"] if dr else None
        mx = dr[0]["mx"] if dr else None
        date_range = {"min": mn, "max": mx}
        yr_rows = rows(
            select(func.substr(cases.c.date, 1, 4).label("y"))
            .where(cases.c.source == source_id, cases.c.date != None)
            .distinct()
            .order_by("y")
        )
        yrs = [int(r["y"]) for r in yr_rows if r["y"] and str(r["y"]).isdigit()]
        st_rows = rows(
            select(cases.c.station)
            .where(cases.c.source == source_id, cases.c.station != None)
            .distinct()
            .order_by(cases.c.station)
        )
        stations = [r["station"] for r in st_rows if r["station"]]
        combos = rows(
            select(
                cases.c.district,
                cases.c.category,
                func.count().label("count"),
            )
            .where(cases.c.source == source_id)
            .group_by(cases.c.district, cases.c.category)
            .order_by(desc("count"))
            .limit(20)
        )
    return {
        "source": source_id,
        "source_label": info["label"],
        "data_mode": info["data_mode"],
        "districts": dists,
        "stations": stations,
        "categories": cat_list,
        "years": yrs,
        "date_range": date_range,
        "combinations": [dict(c) for c in combos],
    }


def ingest(raw, excel):
    if len(raw) > 4_000_000:
        raise ValueError()
    if (
        excel
        and sum(x.file_size for x in zipfile.ZipFile(io.BytesIO(raw)).infolist())
        > 16000000
    ):
        raise ValueError()
    f = (pd.read_excel if excel else pd.read_csv)(io.BytesIO(raw), dtype=str)
    f.columns = [s.strip().lower().replace(" ", "_") for s in f.columns]
    f = f.rename(
        columns={
            "latitude": "lat",
            "longitude": "lon",
            "crime_category": "category",
            "police_station": "station",
        }
    )
    if (
        not f.columns.is_unique
        or set(f) - set("date district category lat lon station".split())
        or not 0 < len(f) <= 20000
    ):
        raise ValueError()
    f = f.dropna(subset=["date", "category", "district"]).copy()
    if f.date.str.fullmatch(r"[0-9]{4}").any():
        raise ValueError()
    f["date"] = pd.to_datetime(f.date, format="mixed").dt.strftime("%Y-%m-%d")
    f["category"] = (
        f.category.str.strip()
        .str.title()
        .replace({"Stealing": "Theft", "Break In": "Burglary"})
    )
    f["district"] = (
        f.district.str.strip()
        .str.title()
        .replace({"Bangalore": "Bengaluru", "Mysore": "Mysuru"})
    )
    if (
        f.date.isna().any()
        or f.empty
        or not f.category.isin(cats).all()
        or not f.district.isin(cities).all()
    ):
        raise ValueError()
    if "station" in f and not f.station.dropna().str.fullmatch(r"PS-[0-9]{1,5}").all():
        raise ValueError()
    for col, b in [("lat", 90), ("lon", 180)]:
        if col not in f:
            f[col] = np.nan
        f[col] = pd.to_numeric(f[col])
        if (f[col].abs() > b).any():
            raise ValueError()
    if (f.lat.isna() != f.lon.isna()).any():
        raise ValueError()
    f = f.drop_duplicates().copy()
    f[["lat", "lon"]] = f[["lat", "lon"]].round(1)
    return f.astype(object).where(f.notna(), None)


class Filters(BaseModel, extra="forbid"):
    source: int = Field(1, gt=0)
    district: str = ""
    category: str = ""
    start: dt.date | None = None
    end: dt.date | None = None


def _validate_filters(f: Filters) -> dict:
    if f.start and f.end and f.start > f.end:
        raise HTTPException(422, "Invalid filters")
    info = dataset_info(f.source)
    valid_dists = available_districts(f.source)
    valid_cats = available_categories(f.source)
    if f.district and f.district not in valid_dists:
        raise HTTPException(422, "Invalid filters")
    if f.category and f.category not in valid_cats:
        raise HTTPException(422, "Invalid filters")
    return info


def query(f: Filters):
    info = _validate_filters(f)
    if info["data_mode"] == "aggregate":
        return agg_query(f)
    q = select(cases).where(cases.c.source == f.source)
    if f.district:
        q = q.where(cases.c.district == f.district)
    if f.category:
        q = q.where(cases.c.category == f.category)
    if f.start:
        q = q.where(cases.c.date >= str(f.start))
    if f.end:
        q = q.where(cases.c.date <= str(f.end))
    return q.order_by(cases.c.date.desc(), cases.c.id.desc())


def agg_query(f: Filters):
    q = select(aggregate_crimes).where(aggregate_crimes.c.dataset_id == f.source)
    if f.district:
        q = q.where(aggregate_crimes.c.district == f.district)
    if f.category:
        q = q.where(aggregate_crimes.c.crime_category == f.category)
    if f.start:
        s_ym = f.start.year * 100 + f.start.month
        q = q.where(
            or_(
                and_(aggregate_crimes.c.month == None, aggregate_crimes.c.year >= f.start.year),
                and_(
                    aggregate_crimes.c.month != None,
                    (aggregate_crimes.c.year * 100 + aggregate_crimes.c.month) >= s_ym,
                ),
            )
        )
    if f.end:
        e_ym = f.end.year * 100 + f.end.month
        q = q.where(
            or_(
                and_(aggregate_crimes.c.month == None, aggregate_crimes.c.year <= f.end.year),
                and_(
                    aggregate_crimes.c.month != None,
                    (aggregate_crimes.c.year * 100 + aggregate_crimes.c.month) <= e_ym,
                ),
            )
        )
    return q.order_by(
        aggregate_crimes.c.year.desc(),
        aggregate_crimes.c.month.desc(),
        aggregate_crimes.c.crime_count.desc(),
    )


def stats(f: Filters):
    info = _validate_filters(f)
    if info["data_mode"] == "aggregate":
        r = rows(agg_query(f))
        if not r:
            return dict(
                total=0,
                months=[],
                years=[],
                districts=[],
                categories=[],
                mapped=0,
                data_mode=info["data_mode"],
                granularity=info.get("granularity"),
                source_name=info.get("source_name"),
                year_range=info.get("year_range"),
                limitations=info.get("limitations"),
                attribution=info.get("attribution"),
                legal_codes=[],
            )
        df = pd.DataFrame(r)
        total = int(df["crime_count"].sum())

        # Monthly series
        m_df = df[df["month"].notna()].copy()
        months = []
        if not m_df.empty:
            m_df["ym"] = (
                m_df["year"].astype(int).astype(str)
                + "-"
                + m_df["month"].astype(int).astype(str).str.zfill(2)
            )
            ms = m_df.groupby("ym")["crime_count"].sum().sort_index()
            months = [dict(name=str(k), value=int(v)) for k, v in ms.items()]

        # Yearly series
        ys = df.groupby("year")["crime_count"].sum().sort_index()
        years = [dict(name=str(int(k)), value=int(v)) for k, v in ys.items()]
        for prev, cur in zip(years, years[1:]):
            if prev["value"] > 0:
                cur["change"] = round(100 * (cur["value"] / prev["value"] - 1), 1)

        # Districts & categories
        ds = df.groupby("district")["crime_count"].sum().sort_values(ascending=False)
        cs = df.groupby("crime_category")["crime_count"].sum().sort_values(ascending=False)
        lcs = sorted(str(x) for x in df["legal_code"].dropna().unique())

        return dict(
            total=total,
            months=months,
            years=years,
            districts=[dict(name=str(k), value=int(v)) for k, v in ds.items()],
            categories=[dict(name=str(k), value=int(v)) for k, v in cs.items()],
            mapped=0,
            data_mode=info["data_mode"],
            granularity=info.get("granularity"),
            source_name=info.get("source_name"),
            year_range=info.get("year_range"),
            limitations=info.get("limitations"),
            attribution=info.get("attribution"),
            legal_codes=lcs,
        )

    r = rows(query(f))
    df = pd.DataFrame(r, columns=cases.c.keys())

    def counts(seq, ordered=False):
        v = seq.value_counts()
        if ordered:
            v = v.sort_index()
        return [dict(name=k, value=int(n)) for k, n in v.items()]

    years = counts(df.date.astype(str).str[:4], True)
    for prev, cur in zip(years, years[1:]):
        cur["change"] = round(100 * (cur["value"] / prev["value"] - 1), 1)
    return dict(
        total=len(r),
        months=counts(df.date.astype(str).str[:7], True),
        years=years,
        districts=counts(df.district),
        categories=counts(df.category),
        mapped=int(df.lat.count()),
        data_mode=info["data_mode"],
        granularity=info.get("granularity"),
        source_name=info.get("source_name"),
        year_range=info.get("year_range"),
        limitations=info.get("limitations"),
        attribution=info.get("attribution"),
        legal_codes=["Synthetic"],
    )

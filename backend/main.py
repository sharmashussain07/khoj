from .db import *
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
import jwt, time
from collections import defaultdict, deque

app = FastAPI(title="Khoj", docs_url="/api/docs")
cors_origins = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:8000,http://localhost:8000,http://localhost:5173",
    ).split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
meta.create_all(engine)
ph = PasswordHasher()
buckets = defaultdict(deque)


@app.middleware("http")
async def limit(r: Request, next):
    if r.url.path.startswith("/api/"):
        auth = r.url.path.endswith(("/login", "/register"))
        b = buckets[r.client.host, auth]
        t = time.monotonic()
        while b and b[0] < t - 60:
            b.popleft()
        if len(b) >= (15 if auth else 180):
            return JSONResponse({"detail": "Retry in one minute"}, 429)
        b.append(t)
    return await next(r)


class Credentials(BaseModel):
    name: str = Field(pattern=r"^[a-zA-Z0-9_.-]{3,32}$")
    password: str = Field(min_length=10, max_length=128)


def token(data):
    return jwt.encode(
        dict(
            data,
            exp=int(time.time())
            + 60 * int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")),
        ),
        secret,
        algorithm="HS256",
    )


def current(h=Depends(HTTPBearer())):
    try:
        p = jwt.decode(h.credentials, secret, algorithms=["HS256"])
        return rows(
            select(users.c.id, users.c.name, users.c.role).where(
                users.c.session == p["sid"]
            )
        )[0]
    except (jwt.InvalidTokenError, KeyError, IndexError):
        raise HTTPException(401, "Session expired")


def admin(u=Depends(current)):
    if u["role"] != "Administrator":
        raise HTTPException(403)
    return u


def analyst(u=Depends(current)):
    if u["role"] == "Viewer":
        raise HTTPException(403)
    return u


@app.get("/api/health")
def health():
    return {
        "database": bool(rows(select(literal(1)))),
        "api": "online",
        "provider": "Groq enabled"
        if os.getenv("AI_PROVIDER") == "groq" and os.getenv("GROQ_API_KEY")
        else "Local NLP",
    }


@app.post("/api/auth/register")
def register(x: Credentials):
    role = (
        "Viewer"
        if rows(select(users.c.id).limit(1))
        or os.getenv("APP_ENV", "development") != "development"
        else "Administrator"
    )
    try:
        write(
            users.insert().values(name=x.name, password=ph.hash(x.password), role=role)
        )
    except exc.IntegrityError:
        raise HTTPException(409, "Name already used")
    audit(x.name, "Registered " + role)
    return login(x)


@app.post("/api/auth/login")
def login(x: Credentials):
    try:
        ph.verify(
            rows(select(users.c.password).where(users.c.name == x.name))[0]["password"],
            x.password,
        )
    except (IndexError, VerificationError):
        audit(x.name, "Failed login")
        raise HTTPException(401, "Invalid credentials")
    sid = secrets.token_hex(32)
    write(users.update().where(users.c.name == x.name).values(session=sid))
    audit(x.name, "Signed in")
    return {"token": token({"sid": sid})}


@app.post("/api/auth/auto")
def auto_login():
    if os.getenv("APP_ENV", "development") != "development":
        raise HTTPException(404)
    admins = rows(select(users).where(users.c.role == "Administrator").limit(1))
    if admins:
        u = admins[0]
        sid = u.get("session") or secrets.token_hex(32)
        if not u.get("session"):
            write(users.update().where(users.c.id == u["id"]).values(session=sid))
        return {"token": token({"sid": sid})}
    sid = secrets.token_hex(32)
    write(
        users.insert().values(
            name="local_admin",
            password=ph.hash(secrets.token_hex(16)),
            role="Administrator",
            session=sid,
        )
    )
    audit("local_admin", "Auto-provisioned local workspace session")
    return {"token": token({"sid": sid})}


@app.get("/api/auth/me")
def me(u=Depends(current)):
    return u


@app.post("/api/auth/logout")
def logout(u=Depends(current)):
    write(users.update().where(users.c.id == u["id"]).values(session=None))
    audit(u["name"], "Signed out")


@app.get("/api/audit/logs")
def audit_list(u=Depends(admin)):
    return rows(select(logs).order_by(logs.c.id.desc()).limit(200))


@app.get("/api/users")
def accounts(u=Depends(admin)):
    return rows(select(users.c.id, users.c.name, users.c.role))


from typing import Literal


@app.put("/api/users/{id}")
def grant(
    id: int, role: Literal["Administrator", "Analyst", "Viewer"], u=Depends(admin)
):
    if (
        id == u["id"]
        or not write(users.update().where(users.c.id == id).values(role=role)).rowcount
    ):
        raise HTTPException(400)
    audit(u["name"], f"Account {id} → {role}")


from .data import *
from fastapi import UploadFile, Query


@app.get("/api/vocab")
def get_vocab(source: int | None = None, u=Depends(current)):
    return vocab(source or default_source_id())


@app.get("/api/datasets")
def datasets(source: int | None = None, u=Depends(current)):
    items = rows(select(sources).order_by(sources.c.id.desc()))
    # Prefer official aggregate dataset as default when available
    default_id = default_source_id()
    target_id = source or default_id
    return dict(
        items=items,
        default_source=default_id,
        districts=available_districts(target_id),
        categories=available_categories(target_id),
    )


@app.post("/api/datasets/upload")
def upload(file: UploadFile, u=Depends(admin)):
    try:
        if not file.filename.lower().endswith((".xlsx", ".csv")):
            raise ValueError()
        frame = ingest(file.file.read(4000001), file.filename.lower().endswith(".xlsx"))
    except Exception:
        raise HTTPException(
            422, "Check columns, allowed values, dates, file size and coordinate pairs."
        )
    save(frame, "Admin import · " + secrets.token_hex(4))
    invalidate_geo_cache()
    audit(u["name"], f"Imported {len(frame)} rows")
    return len(frame)


class Page(Filters):
    search: str = Field("", max_length=50)
    page: int = Field(1, ge=1, le=1000000)


@app.get("/api/cases")
def explore(f: Page = Query(), u=Depends(analyst)):
    if dataset_info(f.source)["data_mode"] == "aggregate":
        return []
    q = query(f)
    if f.search:
        q = q.where(
            or_(
                cast(cases.c.id, String) == f.search,
                cases.c.category.icontains(f.search, autoescape=True),
                cases.c.district.icontains(f.search, autoescape=True),
                cases.c.station.icontains(f.search, autoescape=True),
            )
        )
    return rows(q.offset((f.page - 1) * 20).limit(21))


@app.get("/api/aggregate")
def explore_aggregate(f: Page = Query(), u=Depends(analyst)):
    if dataset_info(f.source)["data_mode"] != "aggregate":
        return []
    q = agg_query(f)
    if f.search:
        q = q.where(
            or_(
                aggregate_crimes.c.crime_category.icontains(f.search, autoescape=True),
                aggregate_crimes.c.original_category.icontains(f.search, autoescape=True),
                aggregate_crimes.c.district.icontains(f.search, autoescape=True),
                aggregate_crimes.c.reporting_unit.icontains(f.search, autoescape=True),
            )
        )
    return rows(q.offset((f.page - 1) * 20).limit(21))


@app.get("/api/cases/search")
def search_cases(
    source: int = Query(1, gt=0),
    q: str = Query("", max_length=64),
    district: str = Query("", max_length=64),
    category: str = Query("", max_length=64),
    station: str = Query("", max_length=64),
    year: str = Query("", max_length=4),
    page: int = Query(1, ge=1, le=100000),
    u=Depends(analyst),
):
    info = dataset_info(source)
    if info["data_mode"] == "aggregate":
        return {"items": [], "suggestions": [], "has_more": False, "data_mode": "aggregate"}
    stmt = select(cases).where(cases.c.source == source)
    if district:
        stmt = stmt.where(cases.c.district == district)
    if category:
        stmt = stmt.where(cases.c.category == category)
    if station:
        stmt = stmt.where(cases.c.station.icontains(station, autoescape=True))
    if year and re.fullmatch(r"\d{4}", year):
        stmt = stmt.where(cases.c.date.startswith(year))
    term = q.strip()
    if term:
        stmt = stmt.where(
            or_(
                cast(cases.c.id, String).icontains(term, autoescape=True),
                cases.c.category.icontains(term, autoescape=True),
                cases.c.district.icontains(term, autoescape=True),
                cases.c.station.icontains(term, autoescape=True),
                cases.c.date.icontains(term, autoescape=True),
            )
        )
    items = rows(
        stmt.order_by(cases.c.date.desc(), cases.c.id.desc())
        .offset((page - 1) * 20)
        .limit(21)
    )
    has_more = len(items) > 20
    items = items[:20]
    suggestions = []
    if term:
        tl = term.lower()
        for val in available_districts(source) + available_categories(source):
            if tl in val.lower() and val not in suggestions:
                suggestions.append(val)
        st_rows = rows(
            select(cases.c.station)
            .where(cases.c.source == source, cases.c.station != None, cases.c.station.icontains(term, autoescape=True))
            .distinct()
            .limit(5)
        )
        for sr in st_rows:
            if sr["station"] and sr["station"] not in suggestions:
                suggestions.append(sr["station"])
    return {"items": items, "suggestions": suggestions[:8], "has_more": has_more, "data_mode": info["data_mode"]}


@app.get("/api/cases/{id}")
def detail(id: int, u=Depends(analyst)):
    result = rows(select(cases).where(cases.c.id == id))
    if not result:
        raise HTTPException(404)
    audit(u["name"], f"Viewed record {id}")
    return result[0]


@app.get("/api/cases/{id}/timeline")
def case_timeline(id: int, u=Depends(analyst)):
    result = rows(select(cases).where(cases.c.id == id))
    if not result:
        raise HTTPException(404)
    row = result[0]
    info = dataset_info(row["source"])
    audit(u["name"], f"Viewed timeline {id}")
    return build_case_timeline(row, info)


@app.get("/api/cases/{id}/export/{fmt}")
def export_case(id: int, fmt: Literal["pdf", "excel", "xlsx"], u=Depends(analyst)):
    result = rows(select(cases).where(cases.c.id == id))
    if not result:
        raise HTTPException(404)
    row = result[0]
    info = dataset_info(row["source"])
    out_fmt = "xlsx" if fmt in ("excel", "xlsx") else "pdf"
    audit(u["name"], f"Exported case {id} ({out_fmt})")
    return Response(
        case_report(row, info, out_fmt),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename=Khoj_Case_{id}.{out_fmt}"},
    )


@app.get("/api/dashboard/stats")
@app.get("/api/analytics/trends")
@app.get("/api/analytics/categories")
@app.get("/api/analytics/compare")
def summary(f: Filters = Query(), u=Depends(current)):
    return stats(f)


from .nlp import Question, answer
from fastapi.responses import StreamingResponse


class SessionPayload(BaseModel):
    title: str = Field("New Investigation", min_length=1, max_length=120)


@app.get("/api/chat/sessions")
def list_sessions(q: str = Query("", max_length=100), u=Depends(analyst)):
    stmt = select(chat_sessions).where(chat_sessions.c.owner == u["id"])
    if q.strip():
        stmt = stmt.where(chat_sessions.c.title.icontains(q.strip(), autoescape=True))
    return rows(stmt.order_by(chat_sessions.c.updated_at.desc(), chat_sessions.c.id.desc()).limit(50))


@app.post("/api/chat/sessions")
def create_session(payload: SessionPayload, u=Depends(analyst)):
    ts = now()
    with engine.begin() as conn:
        sid = conn.execute(
            chat_sessions.insert().values(
                owner=u["id"], title=payload.title.strip(), created_at=ts, updated_at=ts
            )
        ).inserted_primary_key[0]
    return rows(select(chat_sessions).where(chat_sessions.c.id == sid))[0]


@app.put("/api/chat/sessions/{id}")
def rename_session(id: int, payload: SessionPayload, u=Depends(analyst)):
    res = write(
        chat_sessions.update()
        .where(chat_sessions.c.id == id, chat_sessions.c.owner == u["id"])
        .values(title=payload.title.strip(), updated_at=now())
    )
    if not res.rowcount:
        raise HTTPException(404)
    return rows(select(chat_sessions).where(chat_sessions.c.id == id))[0]


@app.delete("/api/chat/sessions/{id}")
def delete_session(id: int, u=Depends(analyst)):
    owned = rows(select(chat_sessions.c.id).where(chat_sessions.c.id == id, chat_sessions.c.owner == u["id"]))
    if not owned:
        raise HTTPException(404)
    write(delete(history).where(history.c.session_id == id, history.c.owner == u["id"]))
    write(delete(chat_sessions).where(chat_sessions.c.id == id, chat_sessions.c.owner == u["id"]))
    return {"deleted": id}


@app.post("/api/chat/sessions/{id}/reset")
def reset_session(id: int, u=Depends(analyst)):
    owned = rows(select(chat_sessions.c.id).where(chat_sessions.c.id == id, chat_sessions.c.owner == u["id"]))
    if not owned:
        raise HTTPException(404)
    write(delete(history).where(history.c.session_id == id, history.c.owner == u["id"]))
    write(chat_sessions.update().where(chat_sessions.c.id == id).values(updated_at=now()))
    return {"reset": id}


@app.get("/api/chat/history")
def chats(session_id: int | None = None, u=Depends(analyst)):
    stmt = select(history.c.data).where(history.c.owner == u["id"])
    if session_id is not None:
        stmt = stmt.where(history.c.session_id == session_id)
    return [
        x["data"]
        for x in rows(stmt.order_by(history.c.id.desc()).limit(30))
    ][::-1]


@app.post("/api/chat/query")
def ask(x: Question, u=Depends(analyst)):
    if x.session_id is not None:
        owned = rows(
            select(chat_sessions.c.id).where(
                chat_sessions.c.id == x.session_id, chat_sessions.c.owner == u["id"]
            )
        )
        if not owned:
            raise HTTPException(404, "Conversation session not found")
        sess_history = chats(session_id=x.session_id, u=u)
    else:
        sess_history = [
            r["data"]
            for r in rows(
                select(history.c.data)
                .where(history.c.owner == u["id"], history.c.session_id == None)
                .order_by(history.c.id.desc())
                .limit(30)
            )
        ][::-1]

    prev = next((r for r in reversed(sess_history) if "filters" in r), None)
    try:
        r = answer(x, None if x.fresh else prev)
    except (ValueError, HTTPException, IndexError):
        r = dict(
            text="Please specify a supported category or district and one year or an ordered range. For comparisons give two years. Only historical counts are available.",
            refs=[],
            actions=[],
            suggestions=[],
        )
    r.update(question=x.text, session_id=x.session_id)
    write(history.insert().values(owner=u["id"], session_id=x.session_id, data=r))
    if x.session_id is not None:
        write(chat_sessions.update().where(chat_sessions.c.id == x.session_id).values(updated_at=now()))
    audit(u["name"], "Assistant " + r.get("intent", "clarification"))
    return r


@app.post("/api/chat/stream")
def stream(x: Question, u=Depends(analyst)):
    msg = ask(x, u)["text"]

    def parts():
        for i in range(0, len(msg), 8):
            yield msg[i : i + 8]
            time.sleep(0.022)

    return StreamingResponse(parts(), media_type="text/plain")


from .geo import cluster, choropleth, radius_search, station_analysis, invalidate_geo_cache


class Geo(Filters):
    km: float = Field(16, ge=1, le=100)
    minimum: int = Field(12, ge=2, le=500)


class RadiusQuery(Filters):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    radius_km: float = Field(15, gt=0, le=200)
    year: str = Field("", max_length=4)


@app.get("/api/geo/markers")
@app.get("/api/geo/heatmap")
@app.get("/api/geo/hotspots")
def geo(f: Geo = Query(), u=Depends(analyst)):
    return cluster(f, f.km, f.minimum)


@app.get("/api/geo/choropleth")
def geo_choropleth(f: Filters = Query(), u=Depends(current)):
    return choropleth(f)


@app.get("/api/geo/radius")
def geo_radius(q: RadiusQuery = Query(), u=Depends(analyst)):
    f_dict = q.model_dump(include={"source", "district", "category", "start", "end"})
    if q.year and re.fullmatch(r"\d{4}", q.year) and not q.start and not q.end:
        f_dict["start"] = dt.date(int(q.year), 1, 1)
        f_dict["end"] = dt.date(int(q.year), 12, 31)
    return radius_search(q.lat, q.lon, q.radius_km, Filters(**f_dict))


@app.get("/api/geo/by-station/{station_name}")
def geo_by_station(station_name: str, f: Filters = Query(), u=Depends(analyst)):
    return station_analysis(station_name, f)


from .ml.anomaly import detect_anomalies
from .ml.clustering import compare_clustering
from .ml.temporal import temporal_analysis
from .ml.similarity import similar_cases
from starlette.concurrency import run_in_threadpool
import json


@app.get("/api/cases/{id}/similar")
async def case_similar(id: int, limit: int = Query(5, ge=1, le=20), u=Depends(analyst)):
    audit(u["name"], f"Viewed similar cases for {id}")
    return await run_in_threadpool(similar_cases, id, limit)


class AnomalyQuery(Filters):
    contamination: float = Field(0.08, ge=0.01, le=0.35)


class ClusterCompareQuery(Geo):
    k: int = Field(5, ge=2, le=20)
    algorithm: Literal["all", "dbscan", "hdbscan", "kmeans"] = "all"


@app.get("/api/ml/anomalies")
async def ml_anomalies(
    f: AnomalyQuery = Query(),
    u=Depends(current),
):
    base = Filters(**f.model_dump(include={"source", "district", "category", "start", "end"}))
    return await run_in_threadpool(detect_anomalies, base, f.contamination)


@app.get("/api/ml/clustering")
async def ml_clustering(
    f: ClusterCompareQuery = Query(),
    u=Depends(analyst),
):
    base = Filters(**f.model_dump(include={"source", "district", "category", "start", "end"}))
    return await run_in_threadpool(compare_clustering, base, f.km, f.minimum, f.k, f.algorithm)


@app.get("/api/ml/temporal")
async def ml_temporal(f: Filters = Query(), u=Depends(current)):
    return await run_in_threadpool(temporal_analysis, f)


@app.get("/api/ml/evaluation")
def ml_evaluation(u=Depends(current)):
    rep = Path(__file__).resolve().parent / "ml" / "reports" / "evaluation_report.json"
    if not rep.exists():
        return {"available": False, "message": "Run python -m backend.ml.evaluate to generate metrics."}
    return {"available": True, **json.loads(rep.read_text(encoding="utf-8"))}


@app.post("/api/geo/cache/refresh")
def geo_cache_refresh(u=Depends(admin)):
    ver = invalidate_geo_cache()
    audit(u["name"], f"Refreshed geo cache (v{ver})")
    return {"cache_version": ver}


@app.get("/api/concentration")
def concentration(f: Filters = Query(), u=Depends(current)):
    d = cluster(f)
    del d["points"]
    return d


from .reports import report, build_case_timeline, case_report
import re
from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path


class Export(BaseModel):
    filters: Filters
    format: Literal["csv", "xlsx", "pdf"]


@app.post("/api/reports/generate")
def generate(x: Export, u=Depends(analyst)):
    query(x.filters)
    return {"id": token({"owner": u["id"], "report": x.model_dump(mode="json")})}


@app.get("/api/reports/{id}/download")
def download(id: str, u=Depends(analyst)):
    try:
        p = jwt.decode(id, secret, algorithms=["HS256"])
        if p["owner"] != u["id"]:
            raise KeyError()
        x = Export(**p["report"])
    except (KeyError, jwt.InvalidTokenError):
        raise HTTPException(403)
    audit(u["name"], "Export " + x.format)
    return Response(
        report(x.filters, x.format),
        media_type="application/octet-stream",
        headers={"Content-Disposition": "attachment; filename=Khoj." + x.format},
    )


dist = Path(__file__).resolve().parents[1] / "frontend/dist"
if (dist / "assets").exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"))

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404)
        return FileResponse(dist / "index.html")

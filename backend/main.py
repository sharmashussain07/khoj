from .db import *
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
import jwt, time
from collections import defaultdict, deque

app = FastAPI(title="Khoj", docs_url="/api/docs")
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


@app.get("/api/cases/{id}")
def detail(id: int, u=Depends(analyst)):
    result = rows(select(cases).where(cases.c.id == id))
    if not result:
        raise HTTPException(404)
    audit(u["name"], f"Viewed record {id}")
    return result[0]


@app.get("/api/dashboard/stats")
@app.get("/api/analytics/trends")
@app.get("/api/analytics/categories")
@app.get("/api/analytics/compare")
def summary(f: Filters = Query(), u=Depends(current)):
    return stats(f)


from .nlp import Question, answer
from fastapi.responses import StreamingResponse


@app.get("/api/chat/history")
def chats(u=Depends(analyst)):
    return [
        x["data"]
        for x in rows(
            select(history.c.data)
            .where(history.c.owner == u["id"])
            .order_by(history.c.id.desc())
            .limit(30)
        )
    ][::-1]


@app.post("/api/chat/query")
def ask(x: Question, u=Depends(analyst)):
    prev = next((r for r in reversed(chats(u)) if "filters" in r), None)
    try:
        r = answer(x, None if x.fresh else prev)
    except (ValueError, HTTPException, IndexError):
        r = dict(
            text="Please specify a supported category or district and one year or an ordered range. For comparisons give two years. Only historical counts are available.",
            refs=[],
        )
    r.update(question=x.text)
    write(history.insert().values(owner=u["id"], data=r))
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


from .geo import cluster, choropleth


class Geo(Filters):
    km: float = Field(16, ge=1, le=100)
    minimum: int = Field(12, ge=2, le=500)


@app.get("/api/geo/markers")
@app.get("/api/geo/heatmap")
@app.get("/api/geo/hotspots")
def geo(f: Geo = Query(), u=Depends(analyst)):
    return cluster(f, f.km, f.minimum)


@app.get("/api/geo/choropleth")
def geo_choropleth(f: Filters = Query(), u=Depends(current)):
    return choropleth(f)


@app.get("/api/concentration")
def concentration(f: Filters = Query(), u=Depends(current)):
    d = cluster(f)
    del d["points"]
    return d


from .reports import report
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

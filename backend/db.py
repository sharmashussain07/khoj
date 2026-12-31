import os, secrets, datetime as dt
from dotenv import load_dotenv
from sqlalchemy import *

load_dotenv()
if (
    os.getenv("APP_ENV", "development") != "development"
    and len(os.getenv("JWT_SECRET_KEY", "")) < 32
):
    raise RuntimeError("Set a strong JWT_SECRET_KEY")
secret = os.getenv("JWT_SECRET_KEY") or secrets.token_hex(32)
engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///./app.db"))
meta = MetaData()


def table(name, *cols):
    return Table(name, meta, Column("id", Integer, primary_key=True), *cols)


def s(name, **kw):
    return Column(name, String, **kw)


users = table("users", s("name", unique=True), s("password"), s("role"), s("session"))
logs = table("audit", s("actor"), s("action"), s("time"))
sources = table(
    "datasets",
    s("label", unique=True),
    s("time"),
    Column("records", Integer),
    s("data_mode", default="synthetic"),
    s("source_name"),
    s("year_range"),
    s("granularity"),
    s("limitations"),
    s("attribution"),
)
cases = table(
    "cases",
    Column("source", ForeignKey("datasets.id"), index=True),
    s("date", index=True),
    s("district", index=True),
    s("category", index=True),
    s("station"),
    Column("lat", Float),
    Column("lon", Float),
)
aggregate_crimes = table(
    "aggregate_crimes",
    Column("dataset_id", ForeignKey("datasets.id"), index=True),
    s("source_id", index=True),
    Column("year", Integer, index=True),
    Column("month", Integer, nullable=True, index=True),
    s("state", index=True),
    s("district", index=True),
    s("reporting_unit"),
    s("unit_type"),
    s("crime_category", index=True),
    s("original_category"),
    s("legal_code"),
    Column("crime_count", Integer),
    s("data_granularity", index=True),
    s("source_url"),
)
chat_sessions = table(
    "chat_sessions",
    Column("owner", ForeignKey("users.id"), index=True),
    s("title"),
    s("created_at"),
    s("updated_at"),
)
history = table(
    "history",
    Column("owner", ForeignKey("users.id"), index=True),
    Column("session_id", ForeignKey("chat_sessions.id"), nullable=True, index=True),
    Column("data", JSON),
)


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def rows(q):
    with engine.connect() as c:
        return [dict(x) for x in c.execute(q).mappings()]


def write(q):
    with engine.begin() as c:
        return c.execute(q)


def audit(actor, action):
    write(logs.insert().values(actor=actor, action=action, time=now()))

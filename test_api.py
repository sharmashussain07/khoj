import os
import tempfile

os.environ.update(
    DATABASE_URL="sqlite:///" + tempfile.mktemp(),
    APP_ENV="development",
    AI_PROVIDER="local",
)
from backend.main import app
from fastapi.testclient import TestClient


def account(name):
    c = TestClient(app)
    r = c.post(
        "/api/auth/register", json=dict(name=name, password="temporary-test-only")
    )
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    return c


a = account("root")
v = account("viewer")


def test_auth():
    assert a.get("/api/users").status_code == 200
    assert v.get("/api/users").status_code == 403
    assert TestClient(app).get("/api/auth/me").status_code >= 400


def test_records():
    r = v.get("/api/dashboard/stats").json()
    assert r["total"] == 3764 == sum(i["value"] for i in r["months"])
    assert v.get("/api/cases").status_code == 403
    assert a.get("/api/cases?page=2").json()[0] != a.get("/api/cases").json()[0]
    assert a.get("/api/cases?district=Unknown").status_code == 422


def test_upload():
    def post(s):
        return a.post("/api/datasets/upload", files={"file": ("sample.csv", s)})

    assert post("name,date\nA,2017").status_code == 422
    assert (
        post(
            "district,date,category\nKolar,2017-04-10,theft\nKolar,2017-04-10,theft"
        ).json()
        == 1
    )
    assert a.get("/api/dashboard/stats?source=2").json()["total"] == 1


def test_chat():
    def ask(t):
        return a.post("/api/chat/query", json={"text": t}).json()

    assert ask("Show theft cases recorded in Bengalru during 2018")["refs"]
    assert ask("What about 2017?")["filters"]["district"] == "Bengaluru"
    assert not ask("Who committed theft?")["refs"]
    assert not ask("theft in Paris")["refs"]
    assert "0 matching" in ask("Show monthly burglary trends in 2000")["text"]
    assert (
        "years"
        == ask("Compare historical crime statistics for 2017 and 2018")["intent"]
    )


def test_geo():
    d = a.get("/api/geo/hotspots?district=Kolar").json()
    assert d["clusters"] > 0 and d["noise"] >= 0
    assert (
        sum(p["count"] for p in d["points"])
        == v.get("/api/dashboard/stats?district=Kolar").json()["mapped"]
    )
    assert v.get("/api/geo/markers").status_code == 403
    assert a.get("/api/geo/hotspots?km=0").status_code == 422


def test_exports():
    for fmt, prefix in [("pdf", b"%PDF"), ("xlsx", b"PK"), ("csv", b"\xef\xbb\xbf")]:
        key = a.post(
            "/api/reports/generate",
            json=dict(format=fmt, filters={"district": "Kolar"}),
        ).json()["id"]
        assert a.get("/api/reports/" + key + "/download").content.startswith(prefix)
        assert v.get("/api/reports/" + key + "/download").status_code == 403


def test_invalid():
    assert a.get("/api/cases/9999999").status_code == 404
    assert (
        a.get("/api/dashboard/stats?start=2018-01-01&end=2017-01-01").status_code == 422
    )
    assert (
        a.post(
            "/api/datasets/upload",
            files={
                "file": (
                    "x.csv",
                    "category,date,district,lat,lon\nTheft,2018-01-01,Mysuru,100,0",
                )
            },
        ).status_code
        == 422
    )
    assert v.post("/api/chat/query", json={"text": "theft"}).status_code == 403


def test_analyst():
    c = account("analyst")
    key = c.get("/api/auth/me").json()["id"]
    assert a.put("/api/users/" + str(key) + "?role=Analyst").status_code == 200
    assert c.get("/api/cases").status_code == 200
    assert c.get("/api/audit/logs").status_code == 403
    c.post("/api/auth/logout")
    assert c.get("/api/auth/me").status_code == 401


def test_workbook_roundtrip():
    from openpyxl import Workbook, load_workbook
    from io import BytesIO

    b = Workbook()
    b.active.append(
        [
            "date",
            "crime category",
            "district",
            "latitude",
            "longitude",
            "police station",
        ]
    )
    b.active.append(["2017-03-01", "Stealing", "Bangalore", 12.972, 77.592, "PS-18"])
    raw = BytesIO()
    b.save(raw)
    assert (
        a.post(
            "/api/datasets/upload", files={"file": ("test.xlsx", raw.getvalue())}
        ).json()
        == 1
    )
    source = a.get("/api/datasets").json()["items"][0]["id"]
    key = a.post(
        "/api/reports/generate", json={"format": "xlsx", "filters": {"source": source}}
    ).json()["id"]
    result = load_workbook(BytesIO(a.get("/api/reports/" + key + "/download").content))
    assert result["Summary"]._charts
    assert list(result["Records"].values)[1][2:] == (
        "2017-03-01",
        "Bengaluru",
        "Theft",
        "PS-18",
        13,
        77.6,
    )


def test_known_cluster():
    header = "date,category,district,lat,lon\n"
    records = "".join(f"2018-01-0{i},Theft,Bengaluru,13,77.6\n" for i in range(1, 5))
    raw = header + records + "2018-02-01,Theft,Hassan,13,76.1\n"
    assert a.post("/api/datasets/upload", files={"file": ("test.csv", raw)}).json() == 5
    source = a.get("/api/datasets").json()["items"][0]["id"]
    d = a.get(f"/api/geo/hotspots?source={source}&minimum=3").json()
    assert d["noise"] == 1 and d["clusters"] == 1


def test_new_investigation():
    a.post('/api/chat/query',json={'text':'Theft in Mysuru during 2017','fresh':True})
    result=a.post('/api/chat/query',json={'text':'Show monthly trends','fresh':True}).json()
    assert result['filters']['district']==''
    assert result['filters']['category']==''
    assert result['filters']['start'] is None
    assert '3764 matching records' in result['text']

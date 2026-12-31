"""Comprehensive tests for Phases 1–8 of KHOJ."""

import os
import tempfile
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "sqlite:///" + tempfile.mktemp())
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("AI_PROVIDER", "local")

from backend.main import app, buckets


_CLIENTS: dict[str, TestClient] = {}


def _auth(name: str, password: str = "temporary-test-only"):
    if name in _CLIENTS:
        return _CLIENTS[name]
    c = TestClient(app)
    r = c.post("/api/auth/register", json={"name": name, "password": password})
    if r.status_code == 409:
        r = c.post("/api/auth/login", json={"name": name, "password": password})
    c.headers["Authorization"] = "Bearer " + r.json()["token"]
    _CLIENTS[name] = c
    return c


def test_phase1_case_timeline_export_and_search():
    admin = _auth("root")
    viewer = _auth("viewer")

    # Timeline
    tl = admin.get("/api/cases/1/timeline")
    assert tl.status_code == 200
    body = tl.json()
    assert body["case_id"] == 1
    assert len(body["events"]) >= 1
    assert body["events"][0]["event"] == "Incident occurrence"
    assert "Information unavailable" in (body["unavailable_note"] or "")
    assert viewer.get("/api/cases/1/timeline").status_code == 403

    # Individual PDF & Excel exports
    pdf = admin.get("/api/cases/1/export/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    xlsx = admin.get("/api/cases/1/export/excel")
    assert xlsx.status_code == 200 and xlsx.content.startswith(b"PK")
    assert viewer.get("/api/cases/1/export/pdf").status_code == 403

    # Live search (must not collide with /api/cases/{id})
    sr = admin.get("/api/cases/search?source=1&q=Theft&year=2018").json()
    assert len(sr["items"]) > 0
    assert all(x["category"] == "Theft" and x["date"].startswith("2018") for x in sr["items"])
    assert "Theft" in sr["suggestions"]

    sr_id = admin.get("/api/cases/search?source=1&q=12").json()
    assert any("12" in str(x["id"]) for x in sr_id["items"])


def test_phase2_vocab_sessions_followup_and_multilingual():
    admin = _auth("root")
    other = _auth("analyst_p2")
    other_id = other.get("/api/auth/me").json()["id"]
    admin.put(f"/api/users/{other_id}?role=Analyst")

    # Controlled vocabulary
    v = admin.get("/api/vocab?source=1").json()
    assert "Bengaluru" in v["districts"]
    assert "Theft" in v["categories"]
    assert 2018 in v["years"]
    assert v["date_range"]["min"] <= "2016-01-01" or v["date_range"]["min"].startswith("2016")

    # Independent conversation sessions & cross-user isolation
    s1 = admin.post("/api/chat/sessions", json={"title": "Theft Investigation"}).json()
    s2 = admin.post("/api/chat/sessions", json={"title": "Separate Session"}).json()
    assert other.get(f"/api/chat/history?session_id={s1['id']}").json() == []
    assert other.delete(f"/api/chat/sessions/{s1['id']}").status_code == 404

    # Rename session
    renamed = admin.put(f"/api/chat/sessions/{s1['id']}", json={"title": "Bengaluru Theft 2017-18"}).json()
    assert renamed["title"] == "Bengaluru Theft 2017-18"

    # Context-aware follow-up within session s1
    r1 = admin.post(
        "/api/chat/query",
        json={"text": "Show theft cases in Bengaluru in 2017", "session_id": s1["id"], "filters": {"source": 1}},
    ).json()
    assert r1["filters"]["district"] == "Bengaluru"
    r2 = admin.post(
        "/api/chat/query",
        json={"text": "What about 2018?", "session_id": s1["id"], "filters": {"source": 1}},
    ).json()
    assert r2["filters"]["district"] == "Bengaluru" and r2["filters"]["start"].startswith("2018")
    r3 = admin.post(
        "/api/chat/query",
        json={"text": "Compare both years", "session_id": s1["id"], "filters": {"source": 1}},
    ).json()
    assert r3["intent"] == "years" and "2017" in r3["text"] and "2018" in r3["text"]
    r4 = admin.post(
        "/api/chat/query",
        json={"text": "Show these on the map", "session_id": s1["id"], "filters": {"source": 1}},
    ).json()
    assert r4["intent"] == "map" and any(a["type"] == "map" for a in r4["actions"])

    # Session s2 must remain completely isolated from s1's filters
    r_s2 = admin.post(
        "/api/chat/query",
        json={"text": "Show monthly trends", "session_id": s2["id"], "filters": {"source": 1}},
    ).json()
    assert r_s2["filters"]["district"] == ""

    # Multilingual Kannada & Hindi queries
    kn = admin.post(
        "/api/chat/query",
        json={"text": "ಬೆಂಗಳೂರು ಕಳ್ಳತನ 2018", "fresh": True, "filters": {"source": 1}},
    ).json()
    assert kn["filters"]["district"] == "Bengaluru" and kn["filters"]["category"] == "Theft"

    hi = admin.post(
        "/api/chat/query",
        json={"text": "बेंगलुरु चोरी 2018", "fresh": True, "filters": {"source": 1}},
    ).json()
    assert hi["filters"]["district"] == "Bengaluru" and hi["filters"]["category"] == "Theft"

    # Delete session
    assert admin.delete(f"/api/chat/sessions/{s2['id']}").status_code == 200


def test_phase3_radius_station_and_cache():
    admin = _auth("root")
    viewer = _auth("viewer")

    # Haversine radius search near Bengaluru (12.97, 77.59)
    rad = admin.get("/api/geo/radius?source=1&lat=12.97&lon=77.59&radius_km=25").json()
    assert rad["total"] > 0
    assert all(inc["distance_km"] <= 25.0 for inc in rad["incidents"])
    assert viewer.get("/api/geo/radius?source=1&lat=12.97&lon=77.59&radius_km=25").status_code == 403

    # Police station analysis (upload a small CSV with PS-101 & PS-102)
    csv_data = (
        "date,category,district,station,lat,lon\n"
        "2018-01-10,Theft,Bengaluru,PS-101,13.0,77.6\n"
        "2018-02-12,Burglary,Bengaluru,PS-101,13.0,77.6\n"
        "2018-03-15,Fraud,Mysuru,PS-102,12.3,76.6\n"
    )
    assert admin.post("/api/datasets/upload", files={"file": ("st.csv", csv_data)}).status_code == 200
    st_src = admin.get("/api/datasets").json()["items"][0]["id"]
    st = admin.get(f"/api/geo/by-station/PS-101?source={st_src}").json()
    assert st["total"] == 2
    assert len(st["comparison"]) == 2

    # Geo cache refresh (admin only)
    assert viewer.post("/api/geo/cache/refresh").status_code == 403
    ref = admin.post("/api/geo/cache/refresh").json()
    assert ref["cache_version"] >= 1


def test_phase4_and_5_ml_endpoints():
    buckets.clear()
    admin = _auth("root")

    # Isolation Forest anomaly detection
    anom = admin.get("/api/ml/anomalies?source=1&contamination=0.08").json()
    assert anom["total_periods"] > 10
    assert anom["flagged_count"] > 0
    assert "Statistical deviation only" in anom["anomalies"][0]["explanation"]

    # Clustering comparison (DBSCAN, HDBSCAN, K-Means)
    cl = admin.get("/api/ml/clustering?source=1&k=5").json()
    assert set(cl["algorithms"].keys()) == {"dbscan", "hdbscan", "kmeans"}
    assert cl["algorithms"]["kmeans"]["clusters"] == 5

    # Temporal analysis (moving averages, seasonality, calendar heatmap)
    tp = admin.get("/api/ml/temporal?source=1").json()
    assert len(tp["monthly"]) > 0
    assert "ma3" in tp["monthly"][0] and "ma6" in tp["monthly"][0]
    assert len(tp["calendar_heatmap"]) >= 12

    # Similar case discovery
    sim = admin.get("/api/cases/1/similar?limit=3").json()
    assert len(sim["similar"]) == 3
    assert all(0.0 <= s["similarity_score"] <= 1.0 for s in sim["similar"])

    # ML Evaluation report endpoint
    ev = admin.get("/api/ml/evaluation").json()
    assert ev["available"] is True
    assert "clustering" in ev and "semantic_nlp" in ev and "anomaly_detection" in ev


def test_phase7_security_formula_injection_and_fallback():
    from backend.reports import _safe_cell
    from backend.semantic import semantic_engine

    # Spreadsheet formula injection prevention
    assert _safe_cell("=CMD|'/C calc'!A0").startswith("'")
    assert _safe_cell("+1+1").startswith("'")
    assert _safe_cell("-1+1").startswith("'")
    assert _safe_cell("@SUM(A1)").startswith("'")
    assert _safe_cell("Theft") == "Theft"

    # Report ownership isolation
    admin = _auth("root")
    analyst = _auth("analyst_p2")
    key = admin.post("/api/reports/generate", json={"format": "csv", "filters": {"source": 1}}).json()["id"]
    assert analyst.get(f"/api/reports/{key}/download").status_code == 403

    # Optional model fallback works cleanly offline
    intent, score = semantic_engine.match_intent("Show monthly crime trends")
    assert intent == "months" and score > 0.2

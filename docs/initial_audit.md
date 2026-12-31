# KHOJ — Phase 0 Initial Project Audit

**Audit Date:** 2026-12-31  
**Baseline Backend Tests (`pytest -q`):** 16 passed, 1 warning (12.94s) — `test_api.py` (11 tests) + `test_pipeline_and_aggregate.py` (5 tests)  
**Baseline Frontend Build (`npm run build`):** `tsc && vite build` succeeds cleanly.

## 1. Existing Architecture & Stack Summary

- **Backend:** Python 3.12, FastAPI, SQLAlchemy Core, Alembic (`001` initial + `002` aggregate_crimes), Pandas, NumPy, Scikit-learn (`DBSCAN`), RapidFuzz, PyJWT, Argon2-cffi, OpenPyXL, ReportLab, HTTPX.
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Recharts, Framer Motion, Lucide Icons, Leaflet (`react-leaflet`, `leaflet.heat`, `leaflet.markercluster`).
- **Database:** SQLite (`app.db`, PostgreSQL-compatible via `DATABASE_URL`). Tables: `users`, `audit`, `datasets`, `cases`, `aggregate_crimes`, `history`.
- **Datasets Currently Loaded:**
  - `Synthetic · Karnataka 2016–18` (3,764 synthetic individual records)
  - `Official · Karnataka Crime Review 2021–2026 (State Monthly)` (29,317 aggregate rows)
  - `Official · NCRB Karnataka Districts 2022 (SLL / SC-ST / Juvenile)` (12,958 aggregate rows)
  - `Official · NCRB Karnataka Districts Historical IPC (2014)` (3,096 aggregate rows)

## 2. Feature Matrix

| Area | Feature | Status | Notes & Gaps |
| --- | --- | --- | --- |
| **Auth & RBAC** | JWT + Argon2 + Session + Roles (`Administrator`, `Analyst`, `Viewer`) | **Existing** | Working; rate-limiting in-memory; CORS not explicitly configured for dev/multi-origin. |
| **Datasets** | Upload CSV/XLSX (`ingest`), official aggregate import, 3 data modes | **Existing** | Formula injection sanitization on CSV/XLSX exports should be hardened. |
| **Case Management** | Paginated explorer (`/api/cases`, `/api/aggregate`), detail modal (`/api/cases/{id}`) | **Existing** | — |
| **Case Management** | Case Timeline (`GET /api/cases/{id}/timeline`) | **Missing** | Needs chronological event builder grounded strictly in actual fields. |
| **Case Management** | Individual Case Export (`GET /api/cases/{id}/export/pdf`, `.../excel`) | **Missing** | Needs single-record PDF/XLSX export with audit logging & disclaimer. |
| **Case Management** | Live Case Search (`GET /api/cases/search`) + debounced autocomplete | **Partially implemented** | Basic `search` query param on `/api/cases`; lacks dedicated `/api/cases/search` with partial ID, year, suggestions, highlighting, AbortController. |
| **Conversational AI** | Controlled Vocabulary (`GET /api/vocab`) | **Partially implemented** | `/api/datasets` returns districts & categories; lacks stations, years, date ranges, and combinations. |
| **Conversational AI** | Independent Conversation Sessions (create, rename, delete, search, isolated memory) | **Missing** | `history` table stores flat `(id, owner, data)` without `session_id` or `title`. |
| **Conversational AI** | Context-aware follow-ups & map/export actions | **Partially implemented** | Basic `previous` filter reuse exists; lacks multi-step session isolation, dynamic suggestions, and "Show on map"/"Export" action links. |
| **Conversational AI** | Semantic Query Understanding (`all-MiniLM-L6-v2`) | **Missing** | Rule-based + RapidFuzz + optional Groq only; no local embedding cosine-similarity fallback. |
| **Conversational AI** | Multilingual Support (EN, KN, HI) | **Partially implemented** | UI labels exist for EN/KN/HI/TE; NLP only has 6 static aliases; needs expanded EN/KN/HI intents & responses. |
| **Geospatial** | Choropleth, DBSCAN, Heatmap, MarkerCluster | **Existing** | Working with aggregate/synthetic separation. |
| **Geospatial** | Location Radius Search (`GET /api/geo/radius`) | **Missing** | Needs Haversine radius query, circle drawing/click-to-search, breakdown & export. |
| **Geospatial** | Police Station Analysis (`GET /api/geo/by-station/{station_name}`) | **Missing** | `station` field exists on `cases`; no dedicated station analytics endpoint or comparison. |
| **Geospatial** | Geo Cache Management & Admin Refresh | **Missing** | No scoped geo/ML cache with invalidation on upload/import. |
| **ML Intelligence** | Isolation Forest Anomaly Detection | **Missing** | Needs `sklearn.ensemble.IsolationForest` on aggregated historical series without future leakage. |
| **ML Intelligence** | Advanced Hotspot Clustering (DBSCAN + HDBSCAN + K-Means) | **Partially implemented** | DBSCAN exists; lacks HDBSCAN, K-Means comparison, and side-by-side metrics. |
| **ML Intelligence** | Temporal Pattern Analysis (moving avg, seasonality, calendar heatmap) | **Partially implemented** | Basic monthly/yearly counts exist; lacks moving averages, seasonal breakdown, and calendar heatmap. |
| **ML Intelligence** | Similar Case Discovery | **Missing** | Needs weighted attribute + haversine + cosine similarity without implying perpetrator links. |
| **ML Evaluation** | Dedicated Evaluation Module, Metrics, Dataset & Graphs | **Missing** | Needs `backend/ml/` evaluation suite (`Silhouette`, `DBI`, `CH`, `P@5`, `R@10`, `MRR`, `F1`, controlled anomaly injection) + reports/graphs. |
| **Security & Perf** | Lazy ML loading, non-blocking execution, formula-injection guard | **Requires improvement** | Needs explicit formula-injection escaping (`=`, `+`, `-`, `@`), lazy model singletons, and CORS config. |

## 3. Plan for Subsequent Phases

Proceeding sequentially through **Phase 1 → Phase 9**, running backend and frontend verification after each phase and updating `docs/implementation_report.md` continuously.

# Implementation log
1. Set up SQLAlchemy Core, FastAPI bearer sessions, roles and audit. Use a local first-user bootstrap.
2. Validate tabular imports against a controlled vocabulary. Isolate sources by ID. Build shared filters, aggregate queries and dashboard.
3. Constrain assistant to a typed query schema, persist successful context and return evidence.
4. Cluster generalized coordinates in radians and build an offline basemap.
5. Add analytical downloads and administrative controls, translations and preferences.
6. Exercise the integrated production bundle through Chromium, package and document it.

Reference review: KAVACH's README, file tree and server entry point show separate client, FastAPI, NLP and geo routing with duplicated deployment modules. Khoj serves a single bundle with one backend package. No reference code or data imported.

## Verification record

| Phase | Implementation and checks | Outcome and next step |
| --- | --- | --- |
| 1 | backend/db.py, main.py, migrations, frontend build configuration. Applied initial schema. Checked admin, viewer and guest access | 1 passed. Continue to imports |
| 2 | data.py, main.tsx. Compared totals, pages, missing coordinates and duplicate imports. Built UI | 3 passed. Continue to NLP |
| 3 | nlp.py, chat endpoints. Typo, history, unsupported city, personal question, comparison, absent year | 4 passed. Local mode only. Continue to spatial analysis |
| 4 | geo.py and Geo.tsx. Checked Kolar count, radius and role guard. TypeScript passed. Generated sensitivity.pdf | 5 passed. Browser verification deferred to integration |
| 5 | reports.py, Panels.tsx and style.css. Checked format headers, export permissions, navigation, language and preferences implementation | 6 backend tests passed. Continue to integrated browser run |
| 6 | test_api.py, app.spec.ts, Vite production build, service and docs | 10 pytest tests passed in 7.14 seconds. 1 Playwright workflow passed in 26.8 seconds including runner startup |

The final backend suite additionally exercises analyst permissions and logout, invalid uploads and filters, a known cluster with one noise point, and an Excel import and export round trip including chart presence and rounded coordinates. The FastAPI test client emitted one HTTPX deprecation warning. Vite emitted client directive and large chunk warnings. Earlier integration checks caught incompatible Leaflet plugin imports, missing map max zoom and a static directory race during rebuild. The verified sequence builds before server startup.

Chromium checked the production bundle served by FastAPI against a fresh separate SQLite database, including first registration, all sidebar pages, assistant citations, heat and marker switching, case detail, PDF download, dark mode, horizontal overflow, loading and an injected API error. No unexpected browser errors were recorded during the normal workflow. Desktop 1440 × 1000 and narrow 390 × 844 viewports, full-page captures. The demo service returned HTTP 200 for /Overview and reported database connectivity at /api/health.

Limitations include untested Windows, Docker, tablet-specific interactions, other browsers, live Groq and PostgreSQL deployment. Browser coverage is a smoke workflow, without exhaustive interactions or a security audit. See README for data and deployment constraints.

## Assistant redesign verification
The updated build passed 11 pytest tests and one Chromium workflow in 32.0 seconds using an existing test login. Added coverage includes clearing context, case ID lookup, quick actions, and opening a citation. The private analyst preview was checked at 1440×900 and 390×844. Browser speech recognition was not tested.

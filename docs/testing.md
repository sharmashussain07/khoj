# Testing & Verification

## Backend & ML Tests
Run from the project root:
```sh
python -m pytest -q
```
Covers:
- `test_api.py` (11 tests): Auth, RBAC, case explorer, CSV/XLSX upload roundtrip, NLP chat, DBSCAN clustering, PDF/XLSX/CSV reports, invalid inputs.
- `test_pipeline_and_aggregate.py` (5 tests): Download format/checksum validation, banner CSV parsing, district/category normalization, Alembic migration, aggregate mode stats/NLP/geo/reports.
- `test_phases_1_to_8.py` (5 tests): Case timeline, individual case PDF/Excel export, live case search, controlled vocabulary, independent chat sessions & cross-user isolation, multilingual KN/HI queries, Haversine radius search, police station analysis, geo cache refresh, Isolation Forest, clustering comparison, temporal analysis, similar cases, ML evaluation endpoint, formula injection & report ownership.

## Frontend Build & E2E
```sh
cd frontend
npm run build
```

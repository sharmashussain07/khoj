# Khoj

Single-origin academic workspace for exploring historical crime records. Supports **Official Aggregate Statistics** (Karnataka Police Computer Wing Crime Reviews 2021–2026 and NCRB district-level datasets 2014 & 2022), **Authorized Case-Level Uploads**, and the **3,764-record Synthetic Demonstration** dataset. No private police database, live feed, personal profiles or forecasts.

[Architecture and ML](docs/architecture.md) · [API guide](docs/api.md) · [Dataset Sources](docs/DATASET_SOURCES.md) · [Data Preprocessing](docs/DATA_PREPROCESSING.md) · [Data Quality Report](docs/DATA_QUALITY_REPORT.md) · [Database Migration](docs/DATABASE_MIGRATION.md) · [Validation Results](docs/VALIDATION_RESULTS.md) · [Test results](docs/plan.md) · [Screenshots](docs/screens)

## Official Data Pipeline

To reproduce the download, inspection, preprocessing, validation, and database import:

```sh
python scripts/download_datasets.py
python scripts/inspect_datasets.py
python scripts/preprocess_datasets.py
python scripts/validate_datasets.py
python scripts/import_datasets.py
```

## Start locally

The archive includes the production UI. Use Python 3.12 with an isolated environment. Run from the extracted Khoj directory.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
alembic upgrade head
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** and choose **Create local account**. Use a unique username and at least ten password characters. In development the first registrant gets Administrator access. Keep this process private and provision that user before allowing any other connections. Later accounts are viewers. Change roles under Datasets using a different administrator. Analysts have map, case, assistant, analytics and download access. Viewers can read aggregates and change display preferences. The admin can inspect audit events and import sources.

### Windows

Install Python 3.12 with the py launcher and Node.js 24 with npm. Extract the archive to a writable folder. Run start.bat from Command Prompt. It installs dependencies, rebuilds the client, runs the migration and starts the service. Keep the window running and use the same address. For the included prebuilt UI, use the commands above with `py -3.12` instead of python3.12 and `.venv\Scripts\activate.bat` in place of source. Stop with Ctrl+C.

### Development and deployment

Use Node 24. Run `npm ci` followed by `npm run build` from frontend before restarting the backend. For hot reload use `npm run dev` in frontend with FastAPI running on port 8000. Vite forwards API requests. Port 5173 is only for development. The included requirements-lock.txt records the Linux Python environment.

Alternatively use `docker compose up --build` for an isolated local demo with a persistent SQLite volume. The Compose setup binds to loopback. Before using any server deployment, configure environment variables directly or copy .env.example to .env for native startup. APP_ENV=production disables automatic admin grants. Set JWT_SECRET_KEY to a randomly generated secret with at least 32 bytes. Register an account privately then run `python -m backend.promote USERNAME` from the same environment to grant administrator access. Log in again. Development uses an ephemeral key when unset, invalidating sessions on restart. Default token lifetime is 60 minutes. Keep secrets outside source control.

For PostgreSQL specify DATABASE_URL using the postgresql+psycopg:// scheme, use a dedicated least-privilege account and migrate before startup. Use one worker for the prototype. Migrations, seeding and local rate limits are designed for single process use. Protect any deployment with TLS, private access, request-size limits, backups and externally managed rate limits. Review registration, role provisioning, server logs, chat retention, and small-cell suppression before any use with sensitive records. The demo has open viewer registration, no row-level source isolation by user, no MFA and no production privacy certification. Only use authorized de-identified academic data. System settings are server environment variables.

Set AI_PROVIDER=groq plus GROQ_API_KEY and optionally GROQ_MODEL for external classification. No key is needed locally. Gemini and Anthropic variables are reserved and unused. A failed classifier falls back to clarification. Provider status indicates configuration only.

## Data contract

An administrator can import one UTF-8 CSV or first-sheet XLSX per source. Example synthetic input follows.

```csv
date,category,district,station,lat,lon
2018-06-14,Theft,Bengaluru,PS-101,12.97,77.59
2017-03-01,Fraud,Mysuru,,,
```

Required columns are date, category and district. Use ISO dates. Ambiguous dates may be parsed month first. Empty required fields drop rows. Malformed dates reject the batch. Optional station accepts PS- followed by 1–5 digits only. Coordinates must be paired and within geographic bounds. Both can be blank. Generalization rounds to one decimal before storage. No district boundary validation. Case IDs are assigned locally. Identical rows are removed within an upload before rounding, which can merge genuinely distinct events with identical fields. Repeated uploads create separate sources. The upload limit is 4 MB and 20,000 rows with a 16 MB uncompressed workbook limit. Extra columns are rejected. The allowlist cannot guarantee de-identification.

- Districts include Bengaluru, Mysuru, Hassan, Mandya, Tumakuru, Kolar, Chikkaballapur and Ramanagara.
- Categories include Theft, Burglary, Fraud, Assault, Robbery and Vandalism.
- Aliases include Bangalore, Mysore, stealing and break in. Headers accept latitude, longitude, police station and crime category.
- The latest upload appears in the Source selector. Reports export the toolbar selection. Case search narrows the list only. Annual change compares available calendar-year buckets within the selection. Missing periods are omitted. Partial years and unequal source coverage can mislead.

## Verification

Run `python -m pytest -q` from the root. For the browser suite use a separate disposable database and the production bundle. On Linux run `DATABASE_URL=sqlite:////tmp/khoj-test.db python -m uvicorn backend.main:app --port 8012` with a fresh database. In another terminal run `npm ci && npm test` from frontend. Set CHROMIUM to your Chromium executable if it differs from /usr/bin/chromium. Set REUSE=1 only when rerunning against an existing test account. Never use those fixture credentials for the demo. The test writes screenshots to docs/screens.

## Attribution

The [KAVACH repository](https://github.com/zynssam/KAVACH) informed feature research. Khoj is independently implemented. The bundled India state outlines are a subset of [Natural Earth 1:10m Admin 1](https://www.naturalearthdata.com/), public domain. They are for orientation only. The login illustration is original SVG artwork.

## Assistant workspace update

Analysts and administrators now start in the assistant. Use New Investigation to clear the current question history and contextual filters while retaining the dataset. Recent inquiries reopen the selected question and its filters. Search by numeric case ID from the composer or choose Find Case by ID. Click a cited record to open the case panel. Use the sliders to edit filters. On small screens the top bar opens history and case details. Voice input depends on browser speech recognition and microphone permission. It can send audio to the browser provider. Avoid sensitive information. Overview is the starting page for viewers. The private preview uses an isolated demo login which is excluded from the installation archive.

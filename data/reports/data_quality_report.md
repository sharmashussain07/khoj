# Khoj Data Quality & Validation Report

- **Datasets Downloaded**: 84 (Failed: 0)
- **Total Raw Size**: 5,943,545 bytes
- **Raw Rows**: 49,697
- **Processed Rows**: 45,371
- **Districts Covered**: 32 canonical Karnataka districts/units
- **Crime Categories**: 17 normalized categories
- **Years Covered**: 2014, 2021, 2022, 2023, 2024, 2025, 2026

## Reconciliation
- Summary/Total rows excluded to prevent double counting: 41
- Duplicate files skipped: 1
- Duplicate rows removed: 1269
- Invalid/non-numeric rows skipped: 13253

## Missing Values by Column
- `source_id`: 0
- `year`: 0
- `month`: 16054
- `state`: 0
- `district`: 0
- `reporting_unit`: 0
- `unit_type`: 0
- `crime_category`: 0
- `original_category`: 0
- `legal_code`: 0
- `crime_count`: 0
- `data_granularity`: 0
- `source_url`: 0

## Known Limitations
- Karnataka Police monthly Crime Review CSVs (2021-2026) on karnataka.data.gov.in are state-level monthly aggregates (Statewide), not district-level.
- District-level official open data in this pipeline comes from NCRB Crime in India 2022 (SLL, SC/ST, Juvenile tables) and historical NCRB IPC district records (2014).
- data.opencity.in is protected by Cloudflare anti-bot challenge and was not scraped; equivalent Karnataka Police CSVs were retrieved from karnataka.data.gov.in.
- India transitioned from IPC to Bharatiya Nyaya Sanhita (BNS) in July 2024; year-over-year comparisons across 2024 reflect legal classification changes as well as reported counts.
- 2026 Karnataka Crime Review covers January through October 2026 (partial year).
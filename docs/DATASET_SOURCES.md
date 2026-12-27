# Dataset Sources & Provenance

All official datasets integrated into Khoj are publicly available government open data. No private police records, PII, or unauthorized FIR data are used.

## Primary Sources

1. **Karnataka State Police (Police Computer Wing) — Crime Review Monthly Reports (2021–2026)**
   - **Portal**: `https://karnataka.data.gov.in/` (catalogs including `https://karnataka.data.gov.in/catalog/crime-review-year-2026`, `2025`, `2024`, `2023`, `2022`, `2021`)
   - **Download Method**: Automated discovery via OGD Public API (`https://karnataka.data.gov.in/backend/dmspublic/v1/resources`) and verified CSV download from `https://www.data.gov.in/sites/default/files/...`
   - **Files Downloaded**: 68 monthly CSVs
   - **Granularity**: `state_monthly` (Karnataka statewide monthly counts by Major/Minor crime heads)
   - **License**: Government Open Data License - India (GODL) / National Data Sharing and Accessibility Policy (NDSAP)

2. **National Crime Records Bureau (NCRB) — Crime in India 2022 & 2023**
   - **Portal**: `https://data.gov.in/catalog/crime-india-2022`, `https://data.gov.in/catalog/crime-india-2023`
   - **Files Downloaded**: 15 official CSV tables (including District-wise SLL `NCRB_District_Table_1.2.csv`, SC/ST `1.5`/`1.6`, Juvenile `1.7`/`1.8`, and State/UT tables)
   - **Granularity**: `district_annual` (Karnataka's 30+ districts, commissionerates, and railway units)
   - **License**: Government Open Data License - India (GODL) / NDSAP

3. **Historical District-wise NCRB IPC Crimes (2014)**
   - **Source**: `https://raw.githubusercontent.com/navneet-nmk/Indian-Crime-Data/master/crime_data.csv`
   - **Granularity**: `district_annual`
   - **License**: Public NCRB Open Government Data compilation

4. **Karnataka District Boundaries GeoJSON**
   - **Source**: `https://raw.githubusercontent.com/udit-001/india-maps-data/main/geojson/states/karnataka.geojson`
   - **Coverage**: 30 Karnataka districts (2011 Census boundaries; pre-Vijayanagara)

## Portal Access Notes

- `data.opencity.in` (`karnataka-crime-data-2024`, `karnataka-crime-data-2025`) is protected by Cloudflare anti-bot challenge and was not scraped or bypassed. Equivalent official Karnataka State Police monthly CSVs were downloaded directly from `karnataka.data.gov.in`.
- `distcrimes.dataful.in/datasets/14/` provides JSON-LD metadata publicly while bulk file export requires an interactive portal session; equivalent official NCRB district tables were downloaded from `data.gov.in`.

Full SHA-256 checksums, file sizes, timestamps, and exact URLs are recorded in `data/metadata/download_manifest.json`.

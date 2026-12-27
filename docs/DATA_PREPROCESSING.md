# Data Preprocessing Decisions

Implemented in `scripts/preprocess_datasets.py`.

## Key Transformations

1. **Flexible CSV & Banner Header Parsing**: Several Karnataka Crime Review CSVs (e.g., October 2024) place a title banner on row 0 and column headers on row 1. `read_csv_flexible()` detects `Unnamed:` headers and promotes the real header row automatically, while deduplicating duplicate column names.
2. **District Name Normalization**: Maps historical and unit-level variants (e.g., `Bangalore City` -> `Bengaluru Urban`, `Bengaluru District` -> `Bengaluru Rural`, `Mysore` -> `Mysuru`, `Gulbarga` / `Kalaburgi` -> `Kalaburagi`, `Chamarajnagar` -> `Chamarajanagara`, `K.Railways` -> `Karnataka Railways`, `KGF` -> `Kolar`) to canonical names matching `frontend/karnataka_districts.json`.
3. **Reporting-Unit Classification (`unit_type`)**: Classifies `reporting_unit` into `Commissionerates`, `District Police`, `Railway Police`, `Specialized Police Units`, and `State Total`.
4. **Crime Category Normalization & Original Preservation**: Maps raw IPC/BNS/SLL descriptions to 17 normalized `crime_category` values while preserving `original_category` verbatim.
5. **IPC / BNS Transition Handling**: Tracks `legal_code` (`IPC`, `BNS`, `IPC/BNS`, `SLL`) explicitly. India transitioned from IPC to Bharatiya Nyaya Sanhita (BNS) in July 2024; classification changes are flagged in analytics and chatbot responses so they are not misinterpreted as sudden crime-frequency shifts.
6. **Double-Counting Prevention**:
   - Extracts only `During the current month` from Karnataka monthly reviews (ignoring cumulative YTD `During the current year upto the end of month under review` and `During the previous month`).
   - Excludes summary/total rows (`SUMMARY_ROW_RE`) and total/rate columns (`TOTAL_COL_RE`) in wide-to-long NCRB transformations.
   - Deduplicates overlapping catalog entries (e.g., July 2025 appearing in two OGD catalogs).
   - Stores `state_monthly` and `district_annual` datasets as separate selectable sources so state totals and district totals are never summed together.

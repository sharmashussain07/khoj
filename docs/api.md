# REST guide

Open [Swagger](http://127.0.0.1:8000/api/docs) for parameter types and interactive requests. Register or login and paste the returned token into Authorize. Use Authorization header with Bearer followed by the token. Paths below follow /api.

| Access | Method and route | Purpose |
| --- | --- | --- |
| Public | GET health | Database connectivity and provider mode |
| Public | POST auth/register, auth/login | JSON name and password. Returns token |
| Signed in | GET auth/me, POST auth/logout | Current account and session invalidation |
| Viewer or higher | GET datasets, dashboard/stats, concentration | Source catalog, summary, historical group and outlier counts |
| Viewer or higher | GET analytics/trends, analytics/categories, analytics/compare | Shared aggregate response including year changes |
| Analyst or higher | GET cases, cases/{id} | Page starts at 1. Returns 20 rows plus one lookahead. Optional search by ID, district, category or station |
| Analyst or higher | GET geo/markers, geo/heatmap, geo/hotspots | Common grid response with count and label. km 1–100, minimum 2–500 |
| Analyst or higher | POST chat/query, chat/stream | JSON text and optional filters. Returns JSON or streamed plain text |
| Analyst or higher | GET chat/history | Latest 30 question and answer pairs |
| Analyst or higher | POST reports/generate | JSON filters and format (pdf, csv or xlsx). Returns a signed ID |
| Analyst or higher | GET reports/{id}/download | Render snapshot on demand from immutable dataset with signed filters |
| Administrator | POST datasets/upload | Multipart file field, returns row count |
| Administrator | GET users, PUT users/{id}?role=Analyst | List accounts and change another role |
| Administrator | GET audit/logs | Latest 200 events |

Use source (integer, default 1), district, category, start and end (YYYY-MM-DD) for data endpoints. Omit empty dates. For example, GET /api/dashboard/stats?source=1&district=Mysuru&start=2017-01-01. Responses use JSON unless streaming or downloading. Failures include detail with HTTP 401/403 for denied access, 404 for missing cases, 409 for duplicate names, 422 for invalid filters or input and 429 for throttling. One source ID selects one dataset. Unknown positive IDs give empty results on data listings.

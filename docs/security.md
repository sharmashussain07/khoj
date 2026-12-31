# Security & Performance

- **Authentication**: Argon2id password hashing, HS256 JWT with session ID (`sid`) invalidation on logout/re-login, role re-checked per request.
- **Authorization & Isolation**: `Administrator`, `Analyst`, and `Viewer` RBAC; conversation sessions (`chat_sessions`) and signed report downloads (`reports/{id}/download`) enforce strict `owner == u["id"]` isolation.
- **Injection Prevention**: All DB queries use SQLAlchemy Core parameterized expressions (no LLM-generated SQL). CSV and XLSX exports sanitize leading `=`, `+`, `-`, `@`, `\t`, `\r` via `_safe_cell()` to prevent spreadsheet formula injection.
- **Rate Limiting & Upload Bounds**: 15 req/min on auth endpoints, 180 req/min on API endpoints; 4 MB upload limit, 20,000 row limit, 16 MB uncompressed XLSX zip-bomb guard.
- **CORS**: Configured via `CORS_ORIGINS` env var (`CORSMiddleware`).
- **Performance**: Non-blocking ML endpoints via `run_in_threadpool`, lazy semantic model singleton, and versioned geo cache invalidated on dataset import (`POST /api/geo/cache/refresh`).

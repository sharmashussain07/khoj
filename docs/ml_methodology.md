# ML Methodology

## 1. NLP & Semantic Query Pipeline

```mermaid
flowchart LR
  Q[User Query EN/KN/HI] --> N[Input Normalization & Multilingual Aliases]
  N --> R[Rule-Based Parser + RapidFuzz >= 80]
  R -->|Matched| P[Validated Filter Plan]
  R -->|Missing Intent Cue| S[Semantic Engine: all-MiniLM-L6-v2 / TF-IDF Cosine]
  S -->|Matched| P
  S -->|Uncertain| G[Optional Groq JSON Classifier]
  G --> P
  P --> SQL[Parameterized SQLAlchemy Core Query]
  SQL --> E[Grounded Response + Actions + Suggestions]
```

- **No LLM SQL Execution**: All queries compile to `Filters` Pydantic models and parameterized SQLAlchemy Core statements.
- **Lazy Singleton Loading**: `backend/semantic.py` loads `sentence-transformers/all-MiniLM-L6-v2` lazily on first uncertain query and degrades gracefully to `TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))` when offline or omitted.

## 2. ML Workflows

```mermaid
flowchart TD
  DB[(SQLite / PostgreSQL)] --> AGG[Aggregate & Case-Level Queries]
  AGG --> ISO[Isolation Forest: Causal Shift-1 Rolling Baseline]
  AGG --> TMP[Temporal: 3M/6M MA, Seasonality, Calendar Heatmap]
  AGG -->|Case-Level Coords Only| CLU[DBSCAN vs HDBSCAN vs K-Means]
  AGG -->|Case-Level| SIM[Weighted Attribute + Haversine Similarity]
```

- **Isolation Forest (`backend/ml/anomaly.py`)**: Uses strictly causal `shift(1).rolling(3)` mean & std per `(district, category)` so future periods never leak into historical baselines.
- **Spatial Clustering (`backend/ml/clustering.py`)**: Compares `DBSCAN` (Haversine ball-tree), `HDBSCAN`, and `KMeans` (projected km coordinates). Disabled on aggregate-only datasets.
- **Record Similarity (`backend/ml/similarity.py`)**: Weighted score across category (`0.35`), district (`0.25`), station (`0.10`), date proximity (`0.15`), and haversine distance (`0.15`).

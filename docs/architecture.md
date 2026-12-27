# Components and workflow

```mermaid
flowchart TD
  Browser[React and Leaflet] -->|single origin| API[FastAPI]
  API --> Auth[JWT and session lookup]
  Auth -->|Administrator| Import[Validate and generalize rows]
  Auth -->|Viewer and higher| Aggregate[Aggregate service]
  Auth -->|Analyst and higher| NLP[Rules and conversation memory]
  NLP -->|uncertain, opt in| Groq[JSON classification]
  Groq --> Plan[Validated filter plan]
  NLP --> Plan
  Plan --> Query[SQLAlchemy Core]
  Aggregate --> Query
  Import --> DB[(SQLite or PostgreSQL)]
  Query --> DB
  Query --> Analysis[Pandas counts and DBSCAN]
  Analysis --> Output[Reports, maps and grounded text]
  Output --> Browser
```

```mermaid
erDiagram
  USERS ||--o{ HISTORY : owns
  DATASETS ||--o{ CASES : contains
  USERS {
    int id PK
    string name UK
    string password
    string session
    string role
  }
  HISTORY {
    int id PK
    int owner FK
    json data
  }
  DATASETS {
    int id PK
    string label UK
    string time
    int records
  }
  CASES {
    int id PK
    int source FK
    string date
    string category
    string district
    string station
    float lat
    float lon
  }
  AUDIT {
    int id PK
    string actor
    string action
    string time
  }
```

Audit retains actor text independently for unsuccessful logins and console actions. Case IDs are generated locally. Source, date, category and district are indexed. A database transaction inserts each source and its rows. Each subsequent login replaces the previous session. Requests re-read the role.

## Assistant

Use English for the documented grammar. Try “Show theft cases recorded in Bengaluru during 2018”, “What about 2017?”, “Which crime categories occur most frequently in the dataset?” or “Show monthly burglary trends”. Normalization handles case, common synonyms and city aliases. RapidFuzz accepts a token match at 80 or higher. Unrecognized tokens or missing intent cues trigger clarification or an optional Groq JSON classifier. No SQL or answer text comes from the provider. Only use that option with permission to send the question externally. Validate the displayed scope, since fuzzy matching and model classifications can be wrong. The app retains questions and results in history and returns the latest 30 per account. Contextual phrases reuse the last successful filters if the selection has not changed. Explicit terms override the selection. “Summarize selected records” returns to the toolbar filters. Years and ISO date intervals are inclusive. Two years define a continuous range. Answers stream after aggregation and cite up to five records as examples.

Navigation, page titles, sign-out and toolbar labels support English, Kannada, Hindi and Telugu. The local parser recognizes translated keywords for theft and Bengaluru. Other multilingual phrasing needs the optional provider and may still require clarification. Answers, detailed controls and reports remain in English.

## Spatial method

Run `python -m backend.geo` from the project root on a demo database to regenerate [radius sensitivity](sensitivity.pdf). Missing coordinate pairs are excluded. Group points rounded to 0.1 degrees and weight each by record count. DBSCAN uses radians, haversine distance and a ball tree. Divide radius in km by 6371.0088 to get angular epsilon. Minimum neighborhood weight defaults to 12, including the point itself. The default 16 km radius links adjacent grid cells. Chaining can merge distinct towns. Label -1 means noise. Map colors distinguish groups within a run and have no ordinal meaning. Marker clustering groups symbols at display scale independently of DBSCAN. Heat is relative to the selection. The offline Natural Earth layer shows state boundaries only. The sensitivity panels plot longitude against latitude with grey noise and colored clusters. Compare group count and noise as radius varies. Synthetic samples and coordinate rounding dominate these results. There is no ground truth or predictive accuracy claim.

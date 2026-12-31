# Database Schema

```mermaid
erDiagram
  USERS ||--o{ CHAT_SESSIONS : owns
  USERS ||--o{ HISTORY : owns
  CHAT_SESSIONS ||--o{ HISTORY : contains
  DATASETS ||--o{ CASES : contains
  DATASETS ||--o{ AGGREGATE_CRIMES : contains
  USERS {
    int id PK
    string name UK
    string password
    string session
    string role
  }
  CHAT_SESSIONS {
    int id PK
    int owner FK
    string title
    string created_at
    string updated_at
  }
  HISTORY {
    int id PK
    int owner FK
    int session_id FK
    json data
  }
  DATASETS {
    int id PK
    string label UK
    string time
    int records
    string data_mode
    string source_name
    string year_range
    string granularity
    string limitations
    string attribution
  }
  CASES {
    int id PK
    int source FK
    string date
    string district
    string category
    string station
    float lat
    float lon
  }
  AGGREGATE_CRIMES {
    int id PK
    int dataset_id FK
    string source_id
    int year
    int month
    string state
    string district
    string reporting_unit
    string unit_type
    string crime_category
    string original_category
    string legal_code
    int crime_count
    string data_granularity
    string source_url
  }
```

Migrations: `001` (`initial.py`) -> `002` (`002_aggregate_crimes.py`) -> `003` (`003_chat_sessions.py`).

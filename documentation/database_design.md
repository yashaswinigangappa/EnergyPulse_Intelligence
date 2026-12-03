# EnergyPulse Intelligence — Database Design (`energypulse_db`)

## 1. Core Relational Schema (`database/schema.sql`)

Raw feedback is strictly decoupled from ML predictions (`sentiment_results`) so models can be retrained and evaluated across multiple `model_version` releases without mutating source records.

```mermaid
erDiagram
  data_sources ||--o{ feedback : "source -> source_name"
  issue_categories ||--o{ feedback : "issue_category -> category_name"
  feedback ||--o{ sentiment_results : "feedback_id"

  data_sources {
    INT source_id PK
    VARCHAR source_name UK
    ENUM source_type
    TEXT description
    DATETIME created_at
  }
  issue_categories {
    INT category_id PK
    VARCHAR category_name UK
    VARCHAR description
  }
  users {
    BIGINT user_id PK
    VARCHAR name
    VARCHAR email UK
    VARCHAR password_hash
    ENUM role
    DATETIME created_at
  }
  feedback {
    BIGINT feedback_id PK
    TEXT feedback_text
    VARCHAR source FK
    VARCHAR state
    VARCHAR district
    VARCHAR issue_category FK
    DATETIME submitted_at
  }
  sentiment_results {
    BIGINT result_id PK
    BIGINT feedback_id FK
    ENUM sentiment
    DECIMAL confidence
    VARCHAR model_version
    DATETIME analyzed_at
  }
  processing_jobs {
    BIGINT job_id PK
    VARCHAR job_type
    ENUM job_status
    DATETIME started_at
    DATETIME completed_at
    INT records_processed
    TEXT error_message
  }
```

## 2. Constraints & Indexes

- **`users`**: `UNIQUE (email)`, `role ENUM('admin', 'analyst', 'customer')`, index `idx_users_role`.
- **`data_sources`**: `UNIQUE (source_name)`, `source_type ENUM('synthetic', 'public_dataset', 'web_portal', 'csv_upload', 'survey', 'other')`.
- **`issue_categories`**: `UNIQUE (category_name)` seeded with the 8 standardized categories.
- **`feedback`**:
  - `fk_feedback_source`: `ON UPDATE CASCADE ON DELETE RESTRICT` enforcing valid provenance (`synthetic`, `web_portal`, `csv_upload`, `public_dataset`).
  - `fk_feedback_issue_category`: nullable FK (`ON UPDATE CASCADE ON DELETE SET NULL`) so customer submissions may omit `issue_category` while preventing invalid non-null categories.
  - Indexes on `submitted_at`, `source`, `(state, district)`, and `issue_category`.
- **`sentiment_results`**:
  - `fk_sentiment_feedback`: `ON DELETE CASCADE ON UPDATE CASCADE`.
  - `chk_sentiment_confidence`: `CHECK (confidence >= 0.0000 AND confidence <= 1.0000)`.
  - Indexes on `feedback_id`, `sentiment`, `model_version`, and `analyzed_at`.
- **`processing_jobs`**: Tracks `sqoop_import`, `csv_upload`, `ml_batch_inference`, and `spark_hive_batch_aggregation` with `job_status ENUM('pending', 'running', 'completed', 'failed')`.

## 3. Auxiliary Batch & Verification Tables

- **`bigdata/hive/summary_tables.sql`**: Controlled summary tables (`batch_overall_summary`, `batch_issue_summary`, `batch_location_summary`, `batch_daily_summary`) refreshed by `load_summaries_to_mysql.py`.
- **`bigdata/sqoop/export_staging.sql`**: Standalone `feedback_export_staging` table used strictly for Phase 1 Sqoop export demonstration (`HDFS -> MySQL`).
- **Hive Warehouse (`energypulse_analytics`)**: `EXTERNAL TABLE feedback_cleaned` over HDFS Parquet (`/energy_pulse/cleaned/feedback`) + views `v_feedback_by_issue`, `v_feedback_by_location`, `v_feedback_daily`.

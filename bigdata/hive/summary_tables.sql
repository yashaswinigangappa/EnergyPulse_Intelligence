-- Controlled MySQL summary tables populated by Phase 2 Spark/Hive batch aggregation.
-- Kept separate from raw feedback and sentiment_results tables in schema.sql.

USE energypulse_db;

CREATE TABLE IF NOT EXISTS batch_overall_summary (
  summary_id TINYINT UNSIGNED NOT NULL,
  total_feedback INT UNSIGNED NOT NULL,
  distinct_states INT UNSIGNED NOT NULL,
  distinct_districts INT UNSIGNED NOT NULL,
  earliest_date DATE NULL,
  latest_date DATE NULL,
  synthetic_count INT UNSIGNED NOT NULL,
  non_synthetic_count INT UNSIGNED NOT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (summary_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS batch_issue_summary (
  issue_category VARCHAR(64) NOT NULL,
  feedback_count INT UNSIGNED NOT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (issue_category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS batch_location_summary (
  state VARCHAR(100) NOT NULL,
  district VARCHAR(100) NOT NULL,
  feedback_count INT UNSIGNED NOT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (state, district)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS batch_daily_summary (
  submitted_date DATE NOT NULL,
  feedback_count INT UNSIGNED NOT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (submitted_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

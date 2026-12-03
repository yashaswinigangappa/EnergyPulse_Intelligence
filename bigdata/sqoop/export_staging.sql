-- Compatible staging table used strictly to verify Phase 1 Sqoop export (HDFS -> MySQL).
USE energypulse_db;

CREATE TABLE IF NOT EXISTS feedback_export_staging (
  feedback_id BIGINT UNSIGNED NOT NULL,
  feedback_text TEXT NOT NULL,
  source VARCHAR(64) NOT NULL,
  state VARCHAR(100) NOT NULL,
  district VARCHAR(100) NOT NULL,
  issue_category VARCHAR(64) NULL,
  submitted_at DATETIME NOT NULL,
  PRIMARY KEY (feedback_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

TRUNCATE TABLE feedback_export_staging;

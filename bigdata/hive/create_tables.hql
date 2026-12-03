-- Phase 2 Hive DDL: External table and analytical views over Spark-cleaned HDFS Parquet
CREATE DATABASE IF NOT EXISTS energypulse_analytics;
USE energypulse_analytics;

DROP VIEW IF EXISTS v_feedback_by_issue;
DROP VIEW IF EXISTS v_feedback_by_location;
DROP VIEW IF EXISTS v_feedback_daily;
DROP TABLE IF EXISTS feedback_cleaned;

CREATE EXTERNAL TABLE feedback_cleaned (
  feedback_id BIGINT,
  feedback_text STRING,
  source STRING,
  state STRING,
  district STRING,
  issue_category STRING,
  submitted_at STRING,
  submitted_date STRING
)
STORED AS PARQUET
LOCATION 'hdfs://hadoop-sqoop:9000/energy_pulse/cleaned/feedback';

CREATE VIEW v_feedback_by_issue AS
SELECT
  COALESCE(issue_category, 'unspecified') AS issue_category,
  COUNT(*) AS feedback_count
FROM feedback_cleaned
GROUP BY COALESCE(issue_category, 'unspecified');

CREATE VIEW v_feedback_by_location AS
SELECT
  state,
  district,
  COUNT(*) AS feedback_count
FROM feedback_cleaned
GROUP BY state, district;

CREATE VIEW v_feedback_daily AS
SELECT
  submitted_date,
  COUNT(*) AS feedback_count
FROM feedback_cleaned
GROUP BY submitted_date;

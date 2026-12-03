-- Phase 2 Hive Analytical Queries
USE energypulse_analytics;

-- 1. Total feedback count
SELECT COUNT(*) AS total_feedback
FROM feedback_cleaned;

-- 2. Count by issue_category
SELECT
  issue_category,
  feedback_count
FROM v_feedback_by_issue
ORDER BY feedback_count DESC, issue_category ASC;

-- 3. Count by state and district
SELECT
  state,
  district,
  feedback_count
FROM v_feedback_by_location
ORDER BY feedback_count DESC, state ASC, district ASC;

-- 4. Feedback per day
SELECT
  submitted_date,
  feedback_count
FROM v_feedback_daily
ORDER BY submitted_date ASC;

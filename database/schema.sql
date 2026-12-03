-- EnergyPulse Intelligence Database Schema
-- Database: energypulse_db (MySQL 8.0)
-- Raw feedback is kept separate from sentiment predictions so ML models can be retrained and compared across versions.

CREATE DATABASE IF NOT EXISTS energypulse_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE energypulse_db;

-- 1. Issue Categories lookup table (8 standardized domain categories)
CREATE TABLE IF NOT EXISTS issue_categories (
  category_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  category_name VARCHAR(64) NOT NULL,
  description VARCHAR(255) NOT NULL,
  PRIMARY KEY (category_id),
  UNIQUE KEY uq_issue_categories_name (category_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Data Sources registry (distinguishes synthetic vs. real-world/portal/CSV inputs)
CREATE TABLE IF NOT EXISTS data_sources (
  source_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  source_name VARCHAR(64) NOT NULL,
  source_type ENUM('synthetic', 'public_dataset', 'web_portal', 'csv_upload', 'survey', 'other') NOT NULL,
  description TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (source_id),
  UNIQUE KEY uq_data_sources_name (source_name),
  KEY idx_data_sources_type (source_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Application Users (RBAC: admin, analyst, customer)
CREATE TABLE IF NOT EXISTS users (
  user_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(120) NOT NULL,
  email VARCHAR(190) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('admin', 'analyst', 'customer') NOT NULL DEFAULT 'customer',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_users_email (email),
  KEY idx_users_role (role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Raw Customer Feedback
CREATE TABLE IF NOT EXISTS feedback (
  feedback_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  feedback_text TEXT NOT NULL,
  source VARCHAR(64) NOT NULL,
  state VARCHAR(100) NOT NULL,
  district VARCHAR(100) NOT NULL,
  issue_category VARCHAR(64) NULL,
  submitted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (feedback_id),
  KEY idx_feedback_submitted_at (submitted_at),
  KEY idx_feedback_source (source),
  KEY idx_feedback_location (state, district),
  KEY idx_feedback_issue_category (issue_category),
  CONSTRAINT fk_feedback_source
    FOREIGN KEY (source) REFERENCES data_sources (source_name)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_feedback_issue_category
    FOREIGN KEY (issue_category) REFERENCES issue_categories (category_name)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Sentiment Prediction Results (decoupled from raw feedback for multi-version model evaluation)
CREATE TABLE IF NOT EXISTS sentiment_results (
  result_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  feedback_id BIGINT UNSIGNED NOT NULL,
  sentiment ENUM('positive', 'negative', 'neutral') NOT NULL,
  confidence DECIMAL(5,4) NOT NULL,
  model_version VARCHAR(64) NOT NULL,
  analyzed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (result_id),
  KEY idx_sentiment_feedback_id (feedback_id),
  KEY idx_sentiment_label (sentiment),
  KEY idx_sentiment_model_version (model_version),
  KEY idx_sentiment_analyzed_at (analyzed_at),
  CONSTRAINT chk_sentiment_confidence
    CHECK (confidence >= 0.0000 AND confidence <= 1.0000),
  CONSTRAINT fk_sentiment_feedback
    FOREIGN KEY (feedback_id) REFERENCES feedback (feedback_id)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Batch Processing & Ingestion Jobs (Sqoop, Spark, Hive, CSV import tracking)
CREATE TABLE IF NOT EXISTS processing_jobs (
  job_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  job_type VARCHAR(64) NOT NULL,
  job_status ENUM('pending', 'running', 'completed', 'failed') NOT NULL DEFAULT 'pending',
  started_at DATETIME NULL,
  completed_at DATETIME NULL,
  records_processed INT UNSIGNED NOT NULL DEFAULT 0,
  error_message TEXT NULL,
  PRIMARY KEY (job_id),
  KEY idx_processing_jobs_type_status (job_type, job_status),
  KEY idx_processing_jobs_started_at (started_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

# EnergyPulse Intelligence — REST API Documentation

Base URL (local development): `http://127.0.0.1:5000`

## Conventions
- **Authentication**: Bearer JWT (`Authorization: Bearer <token>`) signed with `HS256`.
- **Password Hashing**: `scrypt` via `werkzeug.security.generate_password_hash`.
- **Roles**: `customer`, `analyst`, `admin`.
- **Standard Error Format**:
  ```json
  {
    "error": {
      "code": "VALIDATION_ERROR",
      "message": "Human-readable error summary",
      "details": ["Optional field-level details"]
    }
  }
  ```

---

## 1. Health & Authentication

### `GET /api/health`
- **Auth**: Public
- **Response (`200`)**: `{"status": "ok", "service": "energypulse-backend"}`

### `POST /api/auth/register`
- **Auth**: Public (always assigns `role: "customer"` to prevent self-escalation)
- **Body**: `{"name": "Asha Nair", "email": "asha@example.com", "password": "StrongPassword123"}`
- **Responses**: `201 Created` (`{"user": {...}, "token": "..."}`), `409 EMAIL_EXISTS`, `422 VALIDATION_ERROR`

### `POST /api/auth/login`
- **Auth**: Public
- **Body**: `{"email": "asha@example.com", "password": "StrongPassword123"}`
- **Responses**: `200 OK` (`{"user": {...}, "token": "..."}`), `401 INVALID_CREDENTIALS`

### `POST /api/auth/logout`
- **Auth**: Bearer token required
- **Behavior**: Revokes the current token's `jti` immediately on the server.
- **Response (`200`)**: `{"message": "Logged out successfully."}`

### `GET /api/auth/me`
- **Auth**: Bearer token required
- **Response (`200`)**: `{"user": {"user_id": 1, "name": "...", "email": "...", "role": "..."}}`

---

## 2. Feedback & Live ML Inference

### `POST /api/feedback`
- **Auth**: Any authenticated user (`customer`, `analyst`, `admin`)
- **Body**:
  ```json
  {
    "feedback_text": "Frequent power cuts in Pune since yesterday evening.",
    "state": "Maharashtra",
    "district": "Pune",
    "issue_category": "power interruption",
    "source": "web_portal"
  }
  ```
  - `issue_category` is optional; valid values: `power interruption`, `billing`, `voltage fluctuation`, `supply quality`, `customer service`, `renewable energy`, `electricity pricing`, `other`.
  - Runs Phase 3 ML models (`sentiment-v1.0.0+issue-v1.0.0`), stores raw feedback in `feedback` and sentiment prediction in `sentiment_results`.
- **Response (`201`)**: `{"feedback": {...}, "prediction": {...}, "disclaimer": "..."}`

### `GET /api/feedback`
- **Auth**: `admin`, `analyst`
- **Query params**: `page`, `per_page`, `sentiment`, `issue_category`, `state`, `district`, `source`, `date_from` (`YYYY-MM-DD`), `date_to` (`YYYY-MM-DD`), `search`.
- **Response (`200`)**: `{"items": [...], "pagination": {"page": 1, "per_page": 20, "total": ..., "total_pages": ...}}`

### `GET /api/feedback/{id}`
- **Auth**: `admin`, `analyst`
- **Response (`200`)**: `{"feedback": {...}, "predictions": [...]}` (or `404 NOT_FOUND`)

### `POST /api/analyze`
- **Auth**: Any authenticated user
- **Body**: `{"feedback_text": "The scheduled maintenance is tomorrow."}`
- **Response (`200`)**: Live Phase 3 sentiment & issue probabilities without database write.

---

## 3. Analytics

### `GET /api/dashboard`
- **Auth**: `admin`, `analyst`
- **Response (`200`)**: Real database KPIs (`total_feedback`, `synthetic_count`, `real_count`, `positive_count`, `negative_count`, `neutral_count`, `avg_confidence`), `sentiment_distribution`, `issue_distribution`, `trends`, `location_summary`, `recent_feedback`, and `disclaimer`.

### `GET /api/sentiment-trends`
- **Auth**: `admin`, `analyst`
- **Query params**: Optional filters (`date_from`, `date_to`, `state`, `district`, `issue_category`, `source`).
- **Response (`200`)**: Daily positive/negative/neutral counts + `disclaimer`.

### `GET /api/issues`
- **Auth**: `admin`, `analyst`
- **Query params**: Optional filters (`date_from`, `date_to`, `state`, `district`, `sentiment`, `source`).
- **Response (`200`)**: Per-issue totals, sentiment breakdown, average confidence, and `disclaimer`.

---

## 4. CSV Data Upload

### `POST /api/upload`
- **Auth**: `admin`, `analyst`
- **Content-Type**: `multipart/form-data` with field `file` (`.csv`, UTF-8, max 5 MB, max 5,000 rows) and optional `mode` (`preview` default, or `commit`).
- **Required CSV columns**: `feedback_text`, `state`, `district` (optional: `issue_category`, `source`, `submitted_at`).
- **Behavior**: Validates headers and rows, detects duplicates against both the CSV itself and MySQL, returns first 10 preview rows; in `commit` mode inserts valid unique rows, runs Phase 3 ML predictions into `sentiment_results`, and logs a `csv_upload` entry in `processing_jobs`.
- **Responses**: `200` (`preview`), `201` (`commit`), `413 FILE_TOO_LARGE`, `415 INVALID_FILE_TYPE`, `422 MISSING_COLUMNS`

### `GET /api/upload/history`
- **Auth**: `admin`, `analyst`
- **Response (`200`)**: `{"history": [...]}` from `processing_jobs` where `job_type = 'csv_upload'`.

---

## 5. Controlled Batch Jobs (Sqoop & ML Scoring)

### `POST /api/sqoop/import`
- **Auth**: **`admin` only** (`403 FORBIDDEN` for `analyst` or `customer`)
- **Behavior**: Triggers a fixed server-defined `docker exec energypulse-hadoop-sqoop /opt/scripts/import_feedback.sh` job in the background. Never accepts user-supplied shell parameters.
- **Response (`202 Accepted`)**: `{"job": {"job_id": ..., "job_type": "sqoop_import", "job_status": "pending", ...}}`

### `POST /api/jobs/analyze-pending`
- **Auth**: **`admin` only**
- **Behavior**: Runs Phase 3 ML models on any `feedback` rows lacking `sentiment_results`.

### `GET /api/jobs/{id}` & `GET /api/jobs`
- **Auth**: `admin`, `analyst`
- **Response (`200`)**: Job status (`pending`, `running`, `completed`, `failed`), timestamps, `records_processed`, `error_message`.

---

## 6. Reports & Export

### `GET /api/reports`
- **Auth**: `admin`, `analyst`
- **Query params**: `date_from`, `date_to`, `state`, `district`, `sentiment`, `issue_category`, `source`, `search`, `page`, `per_page`.
- **Response (`200`)**: `{"summary": {...}, "items": [...], "pagination": {...}, "filters": {...}}`

### `POST /api/reports/export`
- **Auth**: `admin`, `analyst`
- **Body**: `{"format": "csv" | "pdf", ...filters}`
- **Response (`200`)**: Downloadable `text/csv` (formula-injection sanitized) or `application/pdf` attachment (`ReportLab`).

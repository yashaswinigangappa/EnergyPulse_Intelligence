# EnergyPulse Intelligence — System Architecture

## 1. End-to-End Data & Control Flow

```mermaid
flowchart LR
  UI["React + TypeScript + Chart.js UI"] -->|HTTPS / REST + JWT| API["Flask REST API"]
  API -->|Parameterized SQL| MySQL["MySQL 8.0 (energypulse_db)"]
  API -->|Live Inference| ML["Phase 3 ML Models (sentiment-v1.0.0 + issue-v1.0.0)"]
  API -->|Admin-Only Fixed Runner| Sqoop["Apache Sqoop 1.4.7 (--password-file)"]
  MySQL -->|JDBC| Sqoop
  Sqoop -->|TSV to /energy_pulse/raw/feedback| HDFS["Hadoop HDFS 3.2.4"]
  HDFS -->|Spark 3.3.4 Clean| Cleaned["HDFS Parquet (/energy_pulse/cleaned/feedback)"]
  Cleaned -->|External Table| Hive["Apache Hive 3.1.3 (energypulse_analytics)"]
  Cleaned -->|Spark Aggregation| Agg["Summary CSVs + Controlled MySQL Summary Load"]
```

## 2. Layered Component Responsibilities

1. **Frontend (`frontend/`)**:
   - Role-protected routing (`customer`, `analyst`, `admin`), JWT bearer storage, client-side form validation, loading/empty/error states, and Chart.js visualizations.
   - Displays explicit analytical scope banners confirming that customer sentiment does not confirm physical grid outages.
2. **Backend (`backend/`)**:
   - Modular Blueprints (`auth`, `feedback`, `analytics`, `upload`, `jobs`, `reports`), environment-driven `Settings`, `scrypt` password hashing, pure-stdlib `HS256` JWT with `jti` logout revocation, and RBAC middleware.
   - Replaceable ingestion abstraction (`BaseIngestionRunner` implemented by `DockerSqoopIngestionRunner`) so Apache Sqoop 1.4.7 can later be swapped for **Spark JDBC** or **Apache NiFi** without changing API contracts or job tracking (`processing_jobs`).
3. **Big Data Layer (`bigdata/`)**:
   - Isolated OpenJDK 8 container (`energypulse-hadoop-sqoop`) pinning Hadoop `3.2.4`, Sqoop `1.4.7` (+ `commons-lang-2.6.jar`), `mysql-connector-java-8.0.30.jar`, Spark `3.3.4`, and Hive `3.1.3` (+ `guava-27.0-jre.jar`).
   - Protected `--password-file` (`chmod 400`) materialized from container runtime environment; never committed to git.
4. **NLP / ML Layer (`machine_learning/`)**:
   - Independent Sentiment (`logistic_regression`, `sentiment-v1.0.0`) and 8-Class Issue (`linear_svm`, `issue-v1.0.0`) TF-IDF pipelines with negation-preserving tokenization and real probability-based confidence (`predict_proba`).

## 3. Security & Reliability Controls

- **Zero shell injection**: `POST /api/sqoop/import` accepts zero shell parameters, requires `admin` role, checks for active concurrent jobs (`409 Conflict`), and invokes `subprocess.run(["docker", "exec", ...], shell=False)`.
- **SQL injection protection**: Every MySQL query uses `%s` parameterized bindings; `LIKE` search inputs escape `%`, `_`, and `\`.
- **Upload & export safety**: CSV uploads enforce `.csv` extension, UTF-8 encoding, 5 MB / 5,000-row limits, required headers, and duplicate detection. CSV exports neutralize spreadsheet formula prefixes (`=`, `+`, `-`, `@`).
- **Role escalation defense**: Self-registration via `/api/auth/register` hard-assigns `customer` role; `customer` submissions cannot spoof `source = 'synthetic'`.

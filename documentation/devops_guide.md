# EnergyPulse Intelligence — DevOps, Containerization & CI/CD Guide

## 1. DevOps Project Introduction

**EnergyPulse Intelligence** combines a completed Big Data & Machine Learning pipeline (MySQL 8.0, Apache Hadoop 3.2.4, Apache Sqoop 1.4.7, Apache Spark 3.3.4, Apache Hive 3.1.3, and scikit-learn NLP models) with a full-stack React + Flask web application.

This DevOps layer containerizes the web application (`backend` and `frontend`), integrates it over Docker networking with the existing Big Data stack (`bigdata/docker-compose.yml`), automates testing and image validation via GitHub Actions (`.github/workflows/ci-cd.yml`), and publishes versioned container images to Docker Hub.

> [!NOTE]
> Local Docker Compose deployment runs all services on a local Docker host (`http://localhost:8080`). It is configured as a local containerized deployment, not a cloud-hosted production cluster.

---

## 2. DevOps Objectives

1. **Preserve the Completed Big Data Stack**: Keep the MySQL 8.0 schema, Apache Sqoop 1.4.7 import/export scripts, Hadoop/HDFS configuration, Spark cleaning/aggregation jobs, Hive tables/queries, ML artifacts, and dashboard logic intact.
2. **Reproducible Containerization**: Package the Flask API + scikit-learn inference service and the React + Nginx frontend in lightweight, deterministic Docker images.
3. **Network & Data Integration**: Connect the application containers to the existing `bigdata_energypulse_net` bridge network and `energypulse-mysql` database without duplicating or overwriting persistent MySQL volumes (`mysql_data`).
4. **Automated Quality Gates**: Run backend Pytest, frontend Vitest, TypeScript/Vite build checks, Docker Compose config checks, and container smoke tests on every push and pull request to `main`.
5. **Artifact Versioning on Docker Hub**: Publish `energypulse-backend` and `energypulse-frontend` images tagged with both `:latest` and the exact Git commit SHA (`:<github.sha>`) exclusively on `main` pushes or manual `workflow_dispatch`.
6. **Secret & Container Hardening**: Prevent `.env` and password leaks, enforce non-root execution in the backend container, and keep internal ports (`5000`, `3306`) off the public host interface where possible.

---

## 3. Technology Stack

| Layer | Technologies & Versions | Purpose |
|---|---|---|
| **Frontend Container** | `node:24-alpine` (builder), `nginx:1.27-alpine` (runtime), React `18.3.1`, TypeScript `5.6.3`, Vite, Tailwind CSS `4.0.0`, Chart.js `4.4.7` | Multi-stage static SPA build served on port `80` (mapped to host `8080`) with `/api/` reverse proxy |
| **Backend Container** | `python:3.12-slim`, Flask `>=3.1.0`, PyMySQL, scikit-learn `>=1.5.0`, joblib, ReportLab | REST API, JWT auth, RBAC, CSV/PDF exports, and ML inference (`sentiment-v1.0.0+issue-v1.0.0`) |
| **Database & Big Data** | `mysql:8.0.36`, OpenJDK `8`, Apache Hadoop `3.2.4`, Apache Sqoop `1.4.7`, Apache Spark `3.3.4`, Apache Hive `3.1.3` | Preserved persistent `energypulse_db`, HDFS storage, batch cleaning, and analytics |
| **CI/CD & Registry** | GitHub Actions, `actions/checkout@v4`, `actions/setup-python@v5`, `actions/setup-node@v4`, Docker Buildx, `docker/login-action@v3`, `docker/build-push-action@v6`, Docker Hub | Automated 5-stage test, build, validation, and registry publishing |
| **Testing** | `pytest >=8.0.0`, `vitest ^2.1.8`, `tsc -b` | Backend API + ML pipeline tests, frontend API client tests, TypeScript check |

---

## 4. DevOps Architecture Diagram

```mermaid
flowchart TB
  subgraph CI["GitHub Actions CI/CD (.github/workflows/ci-cd.yml)"]
    S1["Stage 1: Checkout (actions/checkout@v4)"]
    S2["Stage 2: Backend Tests (Pytest + API/ML Smoke Check)"]
    S3["Stage 3: Frontend Tests (Vitest + tsc/Vite Build)"]
    S4["Stage 4: Docker Build & Smoke Validation (Compose + Nginx Proxy)"]
    S5["Stage 5: Docker Hub Publish (main / workflow_dispatch only)"]
    S1 --> S2
    S1 --> S3
    S2 --> S4
    S3 --> S4
    S4 --> S5
  end

  subgraph Hub["Docker Hub"]
    HB["<username>/energypulse-backend (:latest, :<sha>)"]
    HF["<username>/energypulse-frontend (:latest, :<sha>)"]
  end

  S5 -->|docker push| HB
  S5 -->|docker push| HF

  subgraph Host["Local Docker Host (bigdata_energypulse_net)"]
    Browser["User Browser (http://localhost:8080)"]
    FE["energypulse-frontend (nginx:1.27-alpine, 8080:80)"]
    BE["energypulse-backend (python:3.12-slim, non-root, :5000)"]
    MySQL["energypulse-mysql (mysql:8.0.36, volume: mysql_data)"]
    Hadoop["energypulse-hadoop-sqoop (HDFS / Sqoop / Spark / Hive)"]

    Browser -->|HTTP :8080| FE
    FE -->|"proxy_pass /api/ -> http://backend:5000"| BE
    BE -->|PyMySQL :3306| MySQL
    Hadoop -->|Sqoop JDBC :3306| MySQL
  end
```

---

## 5. Docker Containerization

### 5.1 Backend (`backend/Dockerfile`)
- **Base image**: `python:3.12-slim`
- **Build optimization**: Copies `backend/requirements.txt` and installs Python dependencies before copying `backend/` and `machine_learning/` so Docker layer caching avoids reinstalling `scikit-learn` on source edits.
- **Root `.dockerignore`**: Excludes `.git`, `.github`, `venv`, `node_modules`, `frontend/dist`, `bigdata`, `database`, `documentation`, `tests`, `machine_learning/datasets`, `machine_learning/evaluation`, and `.env*` files so the backend build context remains minimal and secret-free.
- **Non-root execution**: Creates system group/user `appgroup` / `appuser`, sets `--chown=appuser:appgroup`, and switches to `USER appuser`.
- **Health check**: Built-in `HEALTHCHECK` probing `http://127.0.0.1:5000/api/health`.

### 5.2 Frontend (`frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/nginx.conf`)
- **Multi-stage build**:
  - **Stage 1 (`builder`)**: `node:24-alpine`, copies `package*.json`, runs `npm ci`, copies frontend source (with `frontend/.dockerignore` excluding `node_modules`, `dist`, `.vite`, `.env*`), and builds the static bundle via `npm run build` (`tsc -b && vite build`).
  - **Stage 2 (runtime)**: `nginx:1.27-alpine`, copies `nginx.conf` and `/app/dist` into `/usr/share/nginx/html`. Only static assets and Nginx ship in the final image (no Node.js runtime or source files).
- **Nginx Reverse Proxy & Headers (`frontend/nginx.conf`)**:
  - Serves the React SPA with `try_files $uri $uri/ /index.html` fallback for client-side routes (`/dashboard`, `/analysis`, `/issues`, `/data`, `/reports`, `/feedback/submit`).
  - Proxies `/api/*` to `http://backend:5000` with `client_max_body_size 6m` (matching the 5 MB CSV upload limit plus multipart overhead) and standard `X-Real-IP` / `X-Forwarded-*` headers.
  - Enables `gzip` compression, 1-year immutable caching for `/assets/`, and security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).

---

## 6. Docker Compose Implementation

Two Compose files collaborate cleanly without modifying Big Data behavior:

1. **`bigdata/docker-compose.yml`** *(Preserved)*:
   - Runs `energypulse-mysql` (`mysql:8.0.36`, persistent `mysql_data` volume, `schema.sql` + `seed_data.sql` initialization) and `energypulse-hadoop-sqoop` (Hadoop 3.2.4, Sqoop 1.4.7, Spark 3.3.4, Hive 3.1.3).
   - Defines bridge network `energypulse_net` (created by Compose under project `bigdata` as `bigdata_energypulse_net`).
2. **`docker-compose.yml`** *(Root Application Stack)*:
   - Connects `backend` (`energypulse-backend`) and `frontend` (`energypulse-frontend`) to the external network `bigdata_energypulse_net`.
   - Sets `MYSQL_HOST=energypulse-mysql` so the Flask backend connects directly to the preserved Big Data MySQL container over Docker DNS.
   - Publishes only `8080:80` on `frontend` while keeping `backend` port `5000` internal (`expose: ["5000"]`).
   - Enforces `restart: unless-stopped`, `security_opt: ["no-new-privileges:true"]`, `backend` healthcheck, `frontend` healthcheck, and `depends_on: backend: condition: service_healthy`.

> [!IMPORTANT]
> Because `docker-compose.yml` attaches to the external network `bigdata_energypulse_net` and connects to `energypulse-mysql`, you **must** start `bigdata/docker-compose.yml` before `docker compose up` at the repository root.
>
> Note also on the Admin UI **"Run Real Sqoop Import"** button (`POST /api/sqoop/import`): `backend/services/ingestion_service.py` invokes `docker exec energypulse-hadoop-sqoop /opt/scripts/import_feedback.sh`. For security, the containerized `energypulse-backend` does not mount the host Docker socket (`/var/run/docker.sock`); run Sqoop jobs either via `docker exec energypulse-hadoop-sqoop /opt/scripts/import_feedback.sh` directly or via a host-launched Flask backend when demonstrating the UI button.

---

## 7. GitHub Actions CI/CD Pipeline

Defined in [`.github/workflows/ci-cd.yml`](../.github/workflows/ci-cd.yml):

```mermaid
flowchart LR
  BT["backend-test (Pytest + API/ML Check)"] --> DB["docker-build (Compose Config + Image Build + Proxy Smoke Test)"]
  FT["frontend-test (Vitest + Vite Build)"] --> DB
  DB -->|"push to main or workflow_dispatch only"| DP["docker-publish (Docker Hub :latest & :sha)"]
```

| Stage | Job Name | Triggers | Actions Performed |
|---|---|---|---|
| **Stage 1** | *(All jobs)* | `push` (`main`), `pull_request` (`main`), `workflow_dispatch` | Checks out latest repository code via `actions/checkout@v4`. |
| **Stage 2** | `backend-test` | All | Sets up Python 3.12 with pip cache, installs `backend/requirements.txt`, runs `python -m pytest -q tests/test_backend_api.py tests/test_ml_pipeline.py`, and executes a Python Flask test-client validation of `/api/health` and ML model inference. |
| **Stage 3** | `frontend-test` | All | Sets up Node.js 24 with npm cache, runs `npm ci`, executes `npm test` (Vitest), and runs `npm run build` (`tsc -b && vite build`). |
| **Stage 4** | `docker-build` | All (`needs: [backend-test, frontend-test]`) | Validates both `docker-compose.yml` and `bigdata/docker-compose.yml` via `docker compose config -q`, builds both Docker images, starts temporary `ci-backend` and `ci-frontend` containers on an isolated bridge network, verifies `http://127.0.0.1:18080/api/health` through the Nginx proxy and HTML rendering on `/`, runs `nginx -t`, and cleans up. |
| **Stage 5** | `docker-publish` | `push` to `main` or `workflow_dispatch` (`needs: [backend-test, frontend-test, docker-build]`) | Pull requests are **excluded**. Verifies `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` secrets, authenticates via `docker/login-action@v3`, builds & pushes both images tagged `:latest` and `:${{ github.sha }}`, and verifies remote manifests with `docker buildx imagetools inspect`. |

### Required GitHub Repository Secrets
Configure these under **GitHub Repository → Settings → Secrets and variables → Actions**:
- `DOCKERHUB_USERNAME`: Your Docker Hub username (namespace for the two repositories).
- `DOCKERHUB_TOKEN`: A Docker Hub Personal Access Token (Read & Write scope).

---

## 8. Docker Hub Integration

Two Docker Hub repositories are targeted by Stage 5:
- `<DOCKERHUB_USERNAME>/energypulse-backend`
- `<DOCKERHUB_USERNAME>/energypulse-frontend`

Each successful `main` push (or manual `workflow_dispatch`) publishes two tags per repository:
- `:latest` — latest verified build from `main`
- `:<git-commit-sha>` — immutable commit-pinned release

### Pull & Inspect Commands
Replace `<dockerhub_username>` and `<commit_sha>` with your Docker Hub username and target Git commit SHA:

```powershell
# Pull latest images
docker pull <dockerhub_username>/energypulse-backend:latest
docker pull <dockerhub_username>/energypulse-frontend:latest

# Pull commit-pinned images
docker pull <dockerhub_username>/energypulse-backend:<commit_sha>
docker pull <dockerhub_username>/energypulse-frontend:<commit_sha>

# Verify pulled images locally
docker images | Select-String "energypulse"
```

To deploy using pre-built Docker Hub images instead of building locally:
```powershell
$env:DOCKERHUB_USERNAME="<dockerhub_username>"
$env:IMAGE_TAG="latest"
docker compose pull
docker compose up -d
```

---

## 9. Automated Testing Commands

Run these commands from the repository root (`EnergyPulse_Intelligence/`) to execute all automated checks locally:

```powershell
# 1. Backend API & ML unit/integration tests
python -m pytest -q tests/test_backend_api.py tests/test_ml_pipeline.py

# 2. Frontend unit tests (Vitest)
cd frontend
npm ci
npm test

# 3. Frontend TypeScript check & production Vite build
npm run build
cd ..

# 4. Docker Compose schema validation (requires .env)
docker compose -f bigdata/docker-compose.yml config -q
docker compose config -q

# 5. Docker image build validation
docker compose build
```

---

## 10. Local Deployment Instructions

### Step 1: Prepare Environment File
```powershell
Copy-Item .env.example .env
# Edit .env with strong local values for MYSQL_ROOT_PASSWORD, MYSQL_PASSWORD, and JWT_SECRET_KEY.
```

### Step 2: Start Preserved Big Data & MySQL Stack
```powershell
docker compose --env-file .env -f bigdata/docker-compose.yml up -d
docker ps --filter "name=energypulse"
```
Wait until `energypulse-mysql` reports `(healthy)`.

### Step 3: Provision an Admin/Analyst Account (if not already created)
```powershell
python backend/create_admin.py
```

### Step 4: Start the Containerized Web Application
```powershell
docker compose up -d --build
```

### Step 5: Verify Running Services & Connectivity
```powershell
# Check container statuses and health
docker compose ps
docker ps --filter "name=energypulse"

# Verify frontend HTML via Nginx (port 8080)
Invoke-WebRequest -Uri http://localhost:8080 -UseBasicParsing | Select-Object StatusCode

# Verify backend health proxied through Nginx
Invoke-RestMethod -Uri http://localhost:8080/api/health

# Inspect container logs
docker compose logs --tail=50 backend frontend
```

Expected access URLs:
- **Frontend Web UI**: `http://localhost:8080`
- **Backend Health (via Nginx `/api/` proxy)**: `http://localhost:8080/api/health`

---

## 11. Health Checks

| Service | Probe Mechanism | Interval / Timeout | Expected Healthy Output |
|---|---|---|---|
| `energypulse-mysql` | `mysqladmin ping -h 127.0.0.1 -u$MYSQL_USER -p$MYSQL_PASSWORD --silent` | 10s / 5s | `healthy` |
| `energypulse-backend` | Python `urllib.request.urlopen('http://127.0.0.1:5000/api/health', timeout=5)` | 15s / 5s (30s start period) | `{"status": "ok", "service": "energypulse-backend"}` |
| `energypulse-frontend` | `wget -q -O /dev/null http://127.0.0.1:80/ \|\| exit 1` | 15s / 5s (15s start period) | HTTP `200` serving `index.html` |

---

## 12. Security Implementation & Credential Rotation

### Implemented Controls
- **`.gitignore`**: Excludes `.env`, `.env.*` (except `.env.example`), `*.pwd`, `*.password`, `bigdata/sqoop/secrets/`, `bigdata/data/`, `bigdata/logs/`, and runtime outputs.
- **`.dockerignore` & `frontend/.dockerignore`**: Exclude `.env*`, `.git`, `.github`, `node_modules`, and local artifacts so secrets never enter Docker image layers.
- **JWT & Production Enforcement**: `backend/config/settings.py` raises `RuntimeError` if `JWT_SECRET_KEY` is missing when `FLASK_ENV=production`.
- **Database Credentials**: Loaded from `.env` via environment variables; parameterized `%s` queries used throughout `backend/` and `bigdata/spark/load_summaries_to_mysql.py`.
- **Sqoop Password Protection**: `bigdata/hadoop/entrypoint.sh` materializes `/opt/sqoop-secrets/mysql.password` with `umask 077` and `chmod 400`.
- **Container Least Privilege**: `backend/Dockerfile` runs as non-root `appuser`, and `docker-compose.yml` sets `no-new-privileges:true` while exposing only host port `8080`.
- **CI/CD Secret Safety**: Docker Hub credentials use `${{ secrets.DOCKERHUB_USERNAME }}` and `${{ secrets.DOCKERHUB_TOKEN }}` and are never printed in workflow logs.

### Required Rotation Steps If Any Credential Is Exposed
If `.env`, a `.password` file, or a Docker Hub token is ever accidentally committed or exposed:
1. **Docker Hub**: Revoke the exposed Personal Access Token in Docker Hub Account Settings → Security, generate a new token, and update `DOCKERHUB_TOKEN` in GitHub Repository Secrets.
2. **MySQL**: Update `MYSQL_ROOT_PASSWORD` and `MYSQL_PASSWORD` in `.env`, alter user passwords in `energypulse-mysql` (`ALTER USER ... IDENTIFIED BY ...`), and restart `bigdata/docker-compose.yml` + `docker-compose.yml` so `/opt/sqoop-secrets/mysql.password` is regenerated.
3. **JWT Secret**: Replace `JWT_SECRET_KEY` in `.env` with a newly generated 32+ byte random string and restart `energypulse-backend` (immediately invalidating all previously signed tokens).
4. **Git History**: If committed to Git, purge the file from history with `git filter-repo` (or BFG Repo-Cleaner) and force-push before re-enabling CI/CD.

---

## 13. Troubleshooting

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `network bigdata_energypulse_net declared as external, but could not be found` | `bigdata/docker-compose.yml` has not been started yet | Run `docker compose --env-file .env -f bigdata/docker-compose.yml up -d` first. |
| `502 Bad Gateway` on `http://localhost:8080/api/health` | `energypulse-backend` is still starting or failed `JWT_SECRET_KEY` / MySQL check | Inspect `docker compose logs backend` and verify `.env` has a strong `JWT_SECRET_KEY` and `energypulse-mysql` is healthy. |
| `Database credentials are not configured` or MySQL `Access denied` | `.env` missing or MySQL volume initialized with older credentials | Verify `.env` exists at repo root; if `mysql_data` was initialized with old credentials, align `.env` or re-initialize only in non-production dev. |
| GitHub Actions Stage 5 fails at Docker Hub login | `DOCKERHUB_USERNAME` or `DOCKERHUB_TOKEN` secret missing/expired | Verify both secrets under GitHub Repo Settings → Secrets and variables → Actions. |
| Sqoop import button from containerized backend fails (`docker: not found`) | `energypulse-backend` intentionally omits Docker socket access | Run `docker exec energypulse-hadoop-sqoop /opt/scripts/import_feedback.sh` directly or run backend on host for live UI trigger demo. |

---

## 14. Results & Academic Demonstration Screenshots Checklist

> [!NOTE]
> Capture real screenshots during your live test and deployment run. Do not fabricate or reuse placeholder outputs.

1. **GitHub Repository Overview** showing `.github/workflows/ci-cd.yml`, `docker-compose.yml`, `backend/Dockerfile`, and `frontend/Dockerfile`.
2. **GitHub Actions Pipeline Graph** showing all stages green (`Stage 2 - Backend & ML Tests`, `Stage 3 - Frontend Tests & Build`, `Stage 4 - Docker Build & Validation`, `Stage 5 - Publish to Docker Hub`).
3. **Pull Request CI Run** demonstrating Stages 1–4 passing while Stage 5 (`Publish to Docker Hub`) is skipped.
4. **Pytest & Vitest Terminal Output** (`python -m pytest -q tests/test_backend_api.py tests/test_ml_pipeline.py`, `npm test`, `npm run build`).
5. **Docker Hub Repositories** (`energypulse-backend` and `energypulse-frontend`) showing both `:latest` and `:<commit-sha>` tags.
6. **Docker Compose Running Containers** (`docker ps --filter "name=energypulse"` showing `mysql`, `hadoop-sqoop`, `backend`, `frontend` healthy).
7. **Health Check Verification** (`http://localhost:8080/api/health` returning `{"status": "ok", "service": "energypulse-backend"}`).
8. **Live Frontend Dashboard** at `http://localhost:8080` showing KPI cards, Chart.js visualizations, and `SYNTHETIC` / real feedback provenance badges.
9. **Preserved Big Data Pipeline Verification** (`docker exec energypulse-hadoop-sqoop python3 /opt/spark-jobs/verify_pipeline.py` showing `MySQL == Spark == Hive` parity).

---

## 15. Conclusion

The DevOps implementation wraps EnergyPulse Intelligence in a reproducible Docker and GitHub Actions workflow while preserving every Big Data, MySQL, and ML component. Automated tests, multi-stage builds, Nginx API proxying, container health checks, and commit-tagged Docker Hub publishing provide an end-to-end, auditable delivery pipeline suitable for academic demonstration and controlled local deployment.

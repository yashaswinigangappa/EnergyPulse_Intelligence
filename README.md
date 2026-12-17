# EnergyPulse Intelligence

**Project:** An Apache Sqoop-Based Sentiment Analysis System for Energy and Power Grid  
**Tagline:** *Turning Public Sentiment into Energy Intelligence*

EnergyPulse Intelligence collects electricity-related customer feedback in MySQL (`energypulse_db`), transfers batch records to Hadoop HDFS using **Apache Sqoop 1.4.7**, cleans and aggregates data with **Apache Spark 3.3.4** and **Apache Hive 3.1.3**, classifies sentiment (`positive`, `negative`, `neutral`) and 8 utility issue categories with negation-preserving **scikit-learn** NLP models, and presents analytics in a role-protected **React + TypeScript + Tailwind CSS + Chart.js** dashboard.

---

## Repository Structure

```text
EnergyPulse_Intelligence/
├── frontend/                  # React + TypeScript + Tailwind CSS + Chart.js UI
│   └── src/{components, pages, services, dashboard, hooks, layouts, types}
├── backend/                   # Python Flask REST API (JWT, RBAC, ML inference, CSV/PDF export, Sqoop runner)
│   └── {app.py, create_admin.py, requirements.txt, config/, models/, routes/, services/, middleware/}
├── bigdata/                   # Isolated Docker Big Data stack (OpenJDK 8, Hadoop 3.2.4, Sqoop 1.4.7, Spark 3.3.4, Hive 3.1.3)
│   ├── docker-compose.yml
│   ├── hadoop/                # Dockerfile, XML configs, entrypoint
│   ├── sqoop/                 # Protected --password-file import/export scripts
│   ├── spark/                 # Cleaning, aggregation, MySQL summary loader, parity verifier
│   └── hive/                  # External Parquet tables, analytical views, HQL queries
├── machine_learning/          # Dataset preparation, negation-preserving preprocessing, training & evaluation
│   ├── datasets/              # CC BY 4.0 real-world OSF reviews + clearly labeled synthetic grid data
│   ├── preprocessing/         # Negation-aware tokenizer & group-disjoint leakage checks
│   ├── training/              # NB, Logistic Regression, Linear SVM training scripts
│   ├── models/                # Versioned .joblib artifacts & predictor.py
│   └── evaluation/            # Metrics JSON + honest evaluation_report.md
├── database/                  # schema.sql & seed_data.sql (240 clearly labeled SYNTHETIC rows)
├── documentation/             # architecture.md, database_design.md, api_documentation.md, setup_guide.md, demo_script.md
├── tests/                     # ML, backend API, and live end-to-end integration tests
├── .github/workflows/ci-cd.yml# 5-stage GitHub Actions CI/CD pipeline (Pytest, Vitest, Docker, Docker Hub)
├── docker-compose.yml         # Containerized Flask backend + React/Nginx frontend integrated with bigdata_energypulse_net
├── .env.example               # Environment variable template (never commit .env)
├── .dockerignore              # Root Docker build context exclusions
└── .gitignore
```

---

## Quickstart

### Option A: Containerized Web Stack + Big Data Stack (Docker Compose)

1. **Configure Environment**:
   ```powershell
   Copy-Item .env.example .env
   # Edit .env with strong local passwords and JWT_SECRET_KEY (never commit .env)
   ```
2. **Start Big Data & MySQL Stack** (Docker Desktop running):
   ```powershell
   docker compose --env-file .env -f bigdata/docker-compose.yml up -d --build
   ```
3. **Provision Admin Account** (optional for dashboard/Sqoop UI access):
   ```powershell
   python backend/create_admin.py
   ```
4. **Start Containerized Backend & Frontend (Nginx on `:8080`)**:
   ```powershell
   docker compose up -d --build
   ```
   - Frontend: `http://localhost:8080`
   - Backend Health (proxied via Nginx): `http://localhost:8080/api/health`

### Option B: Local Dev Servers (Backend + Vite)

1. Follow Steps 1–3 above (`bigdata/docker-compose.yml` + `backend/create_admin.py`).
2. **Run Flask Backend**:
   ```powershell
   python backend/app.py
   ```
3. **Run React Frontend**:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173`.

See [documentation/setup_guide.md](documentation/setup_guide.md) for full Big Data setup and verified Phase 1 & Phase 2 outputs, and [documentation/devops_guide.md](documentation/devops_guide.md) for Docker, CI/CD, Docker Hub, and security details.

---

## Analytical Disclaimers & Model Limitations

- **Feedback ≠ Confirmed Outage**: Sentiment and issue predictions reflect what customers state in submitted text. They **do not** confirm physical power outages, transformer faults, or grid telemetry events.
- **Synthetic vs. Real-World Data**:
  - Development seed rows (`database/seed_data.sql`) are strictly marked `source = 'synthetic'` and `SYNTHETIC` in the UI.
  - Sentiment training (`sentiment-v1.0.0`) pairs cleaned **CC BY 4.0** real-world household energy app reviews (OSF DOI `10.17605/OSF.IO/36YFP`, weak star-rating proxy) with clearly labeled synthetic grid feedback.
  - Issue classification (`issue-v1.0.0`) is trained exclusively on synthetic group-disjoint data (`synthetic_energy_feedback.csv`) because no public 8-class power-grid issue ground-truth dataset was available; its metrics do not represent real-world production accuracy.

---

## Data Governance (Consent, Retention & Licensing)

1. **Consent & PII Minimization**: The `feedback` schema intentionally avoids storing customer phone numbers, meter numbers, or street addresses—only `feedback_text`, `state`, `district`, `source`, optional `issue_category`, and `submitted_at`. Web submissions require authenticated consent (`web_portal`), and CSV uploads must omit personal identifiers.
2. **Retention**: Raw feedback is separated from `sentiment_results` so older predictions (`model_version`) can be retained for auditability or purged independently under utility retention schedules. Temporary Sqoop/Spark staging directories in HDFS (`/energy_pulse/raw`, `/energy_pulse/cleaned`) can be pruned or re-generated deterministically from MySQL.
3. **License Compliance**:
   - Real-world reviews used in Phase 3 ML development originate from *Household Energy App Reviews* (Paneru, Toșa & Tarigan, *Data in Brief*, OSF DOI `10.17605/OSF.IO/36YFP`), licensed under **CC BY 4.0** with full attribution in [machine_learning/datasets/DATASET_STRATEGY.md](machine_learning/datasets/DATASET_STRATEGY.md).
   - Apache Hadoop 3.2.4, Apache Sqoop 1.4.7, Apache Spark 3.3.4, and Apache Hive 3.1.3 are used under the Apache License 2.0.

---

## Documentation Index
- [Architecture Overview](documentation/architecture.md)
- [DevOps, Docker & CI/CD Guide](documentation/devops_guide.md)
- [Database Design](documentation/database_design.md)
- [REST API Reference](documentation/api_documentation.md)
- [Big Data Setup & Phase 1/2 Evidence](documentation/setup_guide.md)
- [Academic Presentation Demo Script](documentation/demo_script.md)
- [ML Dataset Strategy](machine_learning/datasets/DATASET_STRATEGY.md) & [ML Evaluation Report](machine_learning/evaluation/evaluation_report.md)

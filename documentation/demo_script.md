# EnergyPulse Intelligence — Academic Presentation Demo Script

Estimated duration: **8–10 minutes**

## Pre-Demo Checklist
1. Ensure Docker Desktop is running and containers are up:
   ```powershell
   docker compose --env-file .env -f bigdata/docker-compose.yml up -d
   docker ps --filter "name=energypulse"
   ```
2. Ensure an admin account is provisioned (`python backend/create_admin.py`).
3. Start Flask backend (`python backend/app.py`) and React frontend (`cd frontend; npm run dev`).

---

## Step 1: Show MySQL Source Data & Provenance (1 min)
Show that `energypulse_db.feedback` stores clearly labeled `synthetic` seed data separately from `sentiment_results`:
```powershell
"SELECT source, COUNT(*) AS cnt FROM feedback GROUP BY source; SELECT COUNT(*) AS predictions FROM sentiment_results;" | docker exec -i energypulse-mysql bash -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u"$MYSQL_USER" "$MYSQL_DATABASE" -t'
```
- **Talking point**: Explain how `feedback` stays decoupled from `sentiment_results` for multi-version model evaluation, and why synthetic rows are labeled `source='synthetic'`.

## Step 2: Run Real Apache Sqoop 1.4.7 Transfer & Verify HDFS (2 min)
Run the real Sqoop import using the `chmod 400` protected password file:
```powershell
docker exec energypulse-hadoop-sqoop /opt/scripts/import_feedback.sh
docker exec energypulse-hadoop-sqoop hdfs dfs -ls /energy_pulse/raw/feedback
docker exec energypulse-hadoop-sqoop hdfs dfs -cat /energy_pulse/raw/feedback/part-m-00000 | head -n 5
```
- **Talking point**: Point out YARN MapReduce splits (`2` mappers on `feedback_id`), real `Retrieved 240 records.` output, and note the replaceable `BaseIngestionRunner` architecture.

## Step 3: Run Spark Cleaning & Hive Analytical Queries (2 min)
Execute Spark cleaning + Hive analytics + count parity check:
```powershell
docker exec energypulse-hadoop-sqoop spark-submit --master "local[2]" /opt/spark-jobs/clean_feedback.py
docker exec energypulse-hadoop-sqoop hive -f /opt/hive-scripts/analytics_queries.hql
docker exec energypulse-hadoop-sqoop python3 /opt/spark-jobs/verify_pipeline.py
```
- **Talking point**: Highlight `MySQL == Spark == Hive` parity (`240` total, `8` categories, `16` locations, `51` days).

## Step 4: Live ML Prediction & Negation Demo (1.5 min)
Run the Phase 3 unseen-sentence & negation test:
```powershell
python machine_learning/models/predictor.py
```
- **Talking point**: Show `"The electricity service has been reliable this month."` (`positive`) vs `"The electricity service has NOT been reliable this month."` (`negative`) and `"The scheduled maintenance is tomorrow."` (`neutral`), emphasizing real `predict_proba` confidence and honest synthetic limitations.

## Step 5: Live React + Chart.js Dashboard Walkthrough (2.5 min)
Open `http://localhost:5173`:
1. **Landing Page** → show architecture overview & outage disclaimer.
2. **Customer Feedback Page** → submit `"There have been frequent power cuts in our area for three days."` (`Maharashtra`, `Pune`) and show real-time ML prediction card (`negative`, `power interruption`, probability confidence).
3. **Admin Dashboard** → show updated KPI counts, Chart.js Doughnut / Bar / Trend charts, `SYNTHETIC` source badges, and the visible outage-scope disclaimer.
4. **Feedback Analysis & Reports** → filter by sentiment/location and click **Export CSV** / **Export PDF**.
5. **Data & Batch Jobs** → show CSV validation/preview and trigger **Run Real Sqoop Import** to watch `processing_jobs` transition to `completed`.

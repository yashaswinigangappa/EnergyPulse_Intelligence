# EnergyPulse Intelligence — Setup & Operations Guide

## 1. Phase 1 Architecture & Pinned Component Versions

Phase 1 implements the ingestion foundation:

`MySQL 8.0 (energypulse_db)` → `Apache Sqoop 1.4.7` → `Hadoop HDFS (/energy_pulse/raw/feedback)`

Because Apache Sqoop 1.4.7 is retired and sensitive to Java and driver versions, all Big Data components are pinned inside an isolated Docker Compose stack (`bigdata/docker-compose.yml`):

| Component | Pinned Version | Notes / Compatibility Rationale |
|---|---|---|
| Base Container OS | `ubuntu:22.04` | Stable Linux environment for JDK 8 and Hadoop/Sqoop scripts |
| Java JDK | OpenJDK `8` (`openjdk-8-jdk`) | Mandatory for Sqoop 1.4.7 (Java 11+ breaks Sqoop/Hadoop tooling) |
| Apache Hadoop | `3.2.4` | Single-node HDFS (NameNode + DataNode) + YARN (ResourceManager + NodeManager) |
| Apache Sqoop | `1.4.7` (`bin__hadoop-2.6.0`) | Mandatory ingestion tool; paired with `commons-lang-2.6.jar` for Hadoop 3 compatibility |
| Commons Lang Shim | `commons-lang-2.6.jar` | Required in `$SQOOP_HOME/lib/` because Hadoop 3.2.4 ships `commons-lang3` only |
| MySQL Server | `mysql:8.0.36` | Relational store for `energypulse_db` |
| MySQL JDBC Driver | `mysql-connector-java-8.0.30.jar` | Pinned 8.0.x connector retaining `com.mysql.jdbc.Driver` alias used by Sqoop 1.4.7 |

## 2. Environment Configuration (Secrets Handling)

1. Copy `.env.example` to `.env` in the repository root and set strong passwords:
   - Windows PowerShell: `Copy-Item .env.example .env`
2. `.env` and `*.password` files are excluded via `.gitignore` and must never be committed.
3. On container startup, `bigdata/hadoop/entrypoint.sh` writes `MYSQL_PASSWORD` to `/opt/sqoop-secrets/mysql.password` inside the container with `chmod 400` and no trailing newline. Sqoop reads it via `--password-file file:///opt/sqoop-secrets/mysql.password`.

## 3. Running Phase 1

1. Ensure **Docker Desktop** is running (Linux containers / WSL 2 backend).
2. Start the Phase 1 containers from the repository root:
   ```powershell
   docker compose --env-file .env -f bigdata/docker-compose.yml up -d --build
   ```
3. Verify MySQL is healthy and seeded (`240` clearly labeled `synthetic` rows):
   ```powershell
   docker exec energypulse-mysql mysql -u energypulse_app -p"<MYSQL_PASSWORD>" -e "USE energypulse_db; SELECT source, COUNT(*) FROM feedback GROUP BY source;"
   ```
4. Verify HDFS services and directories:
   ```powershell
   docker exec energypulse-hadoop-sqoop hdfs dfsadmin -report
   docker exec energypulse-hadoop-sqoop hdfs dfs -ls /energy_pulse/raw
   ```
5. Run the **real** Sqoop import (`MySQL -> HDFS`):
   ```powershell
   docker exec energypulse-hadoop-sqoop /opt/scripts/import_feedback.sh
   ```
6. Inspect imported HDFS files:
   ```powershell
   docker exec energypulse-hadoop-sqoop hdfs dfs -ls /energy_pulse/raw/feedback
   docker exec energypulse-hadoop-sqoop hdfs dfs -cat /energy_pulse/raw/feedback/part-m-00000 | head -n 10
   ```
7. Run the **real** Sqoop export demonstration (`HDFS -> feedback_export_staging`):
   ```powershell
   docker exec energypulse-hadoop-sqoop /opt/scripts/export_feedback_demo.sh
   ```

## 4. Phase 1 Evidence (Verified Execution)

### 4.1 Verified Tool Versions
- **Java**: `openjdk version "1.8.0_514"` (OpenJDK 64-Bit Server VM `25.514-b01`)
- **Apache Hadoop**: `Hadoop 3.2.4`
- **Apache Sqoop**: `Sqoop 1.4.7` (`git commit id 2328971411f57f0cb683dfb79d19d4d19d185dd8`)
- **MySQL Server**: `mysql Ver 8.0.36 for Linux on x86_64 (MySQL Community Server - GPL)`
- **JDBC / Compatibility JARs**: `mysql-connector-java-8.0.30.jar`, `commons-lang-2.6.jar`

### 4.2 Protected Password File & HDFS Daemons
```text
$ ls -l /opt/sqoop-secrets/mysql.password
-r-------- 1 root root 18 Dec  3 04:57 /opt/sqoop-secrets/mysql.password

$ jps
89 NameNode
158 DataNode
250 ResourceManager
347 NodeManager
```

### 4.3 MySQL Seed Verification (`energypulse_db`)
All 6 tables (`data_sources`, `feedback`, `issue_categories`, `processing_jobs`, `sentiment_results`, `users`) were created by `database/schema.sql`, and `database/seed_data.sql` seeded `240` clearly labeled `synthetic` rows (30 rows per category across all 8 issue categories).

### 4.4 Actual Sqoop Import Command & Output (`MySQL -> HDFS`)
Executed via `docker exec energypulse-hadoop-sqoop /opt/scripts/import_feedback.sh`:

```bash
sqoop import \
  --connect "jdbc:mysql://${MYSQL_HOST}:${MYSQL_PORT}/${MYSQL_DATABASE}?useSSL=false&allowPublicKeyRetrieval=true" \
  --username "${MYSQL_USER}" \
  --password-file "file://${SQOOP_PASSWORD_FILE}" \
  --table feedback \
  --columns "feedback_id,feedback_text,source,state,district,issue_category,submitted_at" \
  --target-dir "/energy_pulse/raw/feedback" \
  --delete-target-dir \
  --fields-terminated-by '\t' \
  --hive-drop-import-delims \
  --null-string '\\N' \
  --null-non-string '\\N' \
  --num-mappers 2 \
  --split-by feedback_id
```

Real Sqoop import output (key lines):
```text
2026-12-03 05:12:12,229 INFO sqoop.Sqoop: Running Sqoop version: 1.4.7
2026-12-03 05:12:22,776 INFO db.IntegerSplitter: Split size: 119; Num splits: 2 from: 1 to: 240
2026-12-03 05:12:23,781 INFO impl.YarnClientImpl: Submitted application application_1796273845040_0001
2026-12-03 05:12:37,118 INFO mapreduce.Job: Job job_1796273845040_0001 completed successfully
	Map input records=240
	Map output records=240
2026-12-03 05:12:37,209 INFO mapreduce.ImportJobBase: Transferred 36.6191 KB in 21.7484 seconds (1.6838 KB/sec)
2026-12-03 05:12:37,212 INFO mapreduce.ImportJobBase: Retrieved 240 records.
```

### 4.5 HDFS Listing & Sample Imported Records
```text
$ hdfs dfs -ls /energy_pulse/raw/feedback
Found 3 items
-rw-r--r--   1 root supergroup          0 2026-12-03 05:12 /energy_pulse/raw/feedback/_SUCCESS
-rw-r--r--   1 root supergroup      18811 2026-12-03 05:12 /energy_pulse/raw/feedback/part-m-00000
-rw-r--r--   1 root supergroup      18687 2026-12-03 05:12 /energy_pulse/raw/feedback/part-m-00001

$ hdfs dfs -cat /energy_pulse/raw/feedback/part-m-00000 | head -n 5
1	We have experienced unscheduled power cuts lasting over 2 hours in Pune since Tuesday.	synthetic	Maharashtra	Pune	power interruption	2026-10-01 08:14:00.0
2	Frequent tripping and sudden blackouts are disrupting work from home in Mumbai Suburban, Maharashtra.	synthetic	Maharashtra	Mumbai Suburban	power interruption	2026-10-01 13:37:00.0
3	Electricity went out again at 7:00 PM without any prior SMS alert from the feeder office.	synthetic	Maharashtra	Nagpur	power interruption	2026-10-01 18:13:00.0
4	Three power outages in a single day in our Bengaluru Urban sector, and restoration took far too long.	synthetic	Karnataka	Bengaluru Urban	power interruption	2026-10-01 23:35:00.0
5	Line fault in Mysuru left our street without electricity for 3 hours overnight.	synthetic	Karnataka	Mysuru	power interruption	2026-10-02 04:28:00.0

$ hdfs dfs -cat '/energy_pulse/raw/feedback/part-m-*' | wc -l
240
```

### 4.6 Actual Sqoop Export Demonstration (`HDFS -> feedback_export_staging`)
Executed via `docker exec energypulse-hadoop-sqoop /opt/scripts/export_feedback_demo.sh`:
```text
2026-12-03 05:13:09,734 INFO sqoop.Sqoop: Running Sqoop version: 1.4.7
2026-12-03 05:13:17,747 INFO impl.YarnClientImpl: Submitted application application_1796273845040_0002
2026-12-03 05:13:27,913 INFO mapreduce.Job: Job job_1796273845040_0002 completed successfully
	Map input records=240
	Map output records=240
2026-12-03 05:13:28,017 INFO mapreduce.ExportJobBase: Transferred 36.8438 KB in 15.9991 seconds (2.3029 KB/sec)
2026-12-03 05:13:28,021 INFO mapreduce.ExportJobBase: Exported 240 records.
[sqoop-export] Verifying exported row count in MySQL:
exported_rows
240
```


---

## 5. Phase 2 Architecture & Run Instructions (`Spark + Hive`)

Phase 2 processes the Sqoop-imported HDFS raw TSV files using Apache Spark and Apache Hive:

`/energy_pulse/raw/feedback` → `Spark (clean_feedback.py)` → `/energy_pulse/cleaned/feedback (Parquet)` → `Hive (energypulse_analytics)` + `Spark (aggregate_feedback.py)` → `/energy_pulse/aggregated/*.csv` + `MySQL batch_*_summary`

### 5.1 Pinned Phase 2 Component Versions & Compatibility Decisions
| Component | Pinned Version | Notes / Compatibility Decisions |
|---|---|---|
| Apache Spark | `3.3.4` (`bin-hadoop3`) | Compatible with OpenJDK 8, Python 3.10, and Hadoop 3.2.4 HDFS |
| Apache Hive | `3.1.3` | Configured with embedded Derby metastore (`/var/lib/hive/metastore`) and YARN MapReduce execution (`hive.execution.engine=mr`) |
| Guava Alignment | `guava-27.0-jre.jar` | Replaces Hive 3.1.3's bundled `guava-19.0.jar` with Hadoop 3.2.4's `guava-27.0-jre.jar` to prevent `NoSuchMethodError` |
| Parquet Format | `spark.sql.parquet.writeLegacyFormat=true` + string timestamps | `submitted_at` and `submitted_date` stored as `STRING` so Spark 3.3.4 and Hive 3.1.3 read identical values without INT96/microsecond mismatches |

### 5.2 Running Phase 2
1. Run Spark unit tests for cleaning/deduplication/null handling:
   ```powershell
   docker exec energypulse-hadoop-sqoop spark-submit --master "local[1]" /opt/spark-jobs/test_clean_feedback.py
   ```
2. Run Spark cleaning job (`HDFS raw TSV -> HDFS cleaned Parquet`):
   ```powershell
   docker exec energypulse-hadoop-sqoop spark-submit --master "local[2]" /opt/spark-jobs/clean_feedback.py
   ```
3. Run Spark aggregation & controlled MySQL summary loader:
   ```powershell
   docker exec energypulse-hadoop-sqoop spark-submit --master "local[2]" /opt/spark-jobs/aggregate_feedback.py
   docker exec energypulse-hadoop-sqoop python3 /opt/spark-jobs/load_summaries_to_mysql.py
   ```
4. Create Hive external table & views and run analytical queries:
   ```powershell
   docker exec energypulse-hadoop-sqoop hive -f /opt/hive-scripts/create_tables.hql
   docker exec energypulse-hadoop-sqoop hive -f /opt/hive-scripts/analytics_queries.hql
   ```
5. Verify exact count parity across MySQL, Spark, and Hive:
   ```powershell
   docker exec energypulse-hadoop-sqoop python3 /opt/spark-jobs/verify_pipeline.py
   ```

## 6. Phase 2 Evidence (Verified Execution)

### 6.1 Spark Unit Test & Cleaning Output
```text
test_handles_nulls_malformed_duplicates_and_normalization (__main__.CleanFeedbackTests) ... ok
Ran 1 test in 14.325s
OK

[spark-clean] Completed cleaning: {"raw_count": 240, "valid_count": 240, "malformed_dropped": 0, "duplicates_dropped": 0, "cleaned_count": 240, "cleaned_hdfs_path": "hdfs://hadoop-sqoop:9000/energy_pulse/cleaned/feedback"}

$ hdfs dfs -ls /energy_pulse/cleaned/feedback
Found 2 items
-rw-r--r--   1 root supergroup          0 2026-12-03 05:20 /energy_pulse/cleaned/feedback/_SUCCESS
-rw-r--r--   1 root supergroup      20186 2026-12-03 05:20 /energy_pulse/cleaned/feedback/part-00000-524e519f-28a8-4f31-897f-7e330cad9d70-c000.snappy.parquet
```

### 6.2 Spark Aggregation & Controlled MySQL Summary Load
```text
[spark-aggregate] Exported aggregated CSVs to hdfs://hadoop-sqoop:9000/energy_pulse/aggregated and /opt/outputs
[summary-loader] Loaded 240 processed records into MySQL summary tables.

+------------+----------------+-----------------+--------------------+---------------+-------------+-----------------+---------------------+---------------------+
| summary_id | total_feedback | distinct_states | distinct_districts | earliest_date | latest_date | synthetic_count | non_synthetic_count | updated_at          |
+------------+----------------+-----------------+--------------------+---------------+-------------+-----------------+---------------------+---------------------+
|          1 |            240 |              11 |                 16 | 2026-10-01    | 2026-11-20  |             240 |                   0 | 2026-12-03 05:20:40 |
+------------+----------------+-----------------+--------------------+---------------+-------------+-----------------+---------------------+---------------------+
+--------+------------------------------+------------+-------------------+
| job_id | job_type                     | job_status | records_processed |
+--------+------------------------------+------------+-------------------+
|      1 | spark_hive_batch_aggregation | completed  |               240 |
+--------+------------------------------+------------+-------------------+
```

### 6.3 Actual Hive Analytical Query Outputs (`analytics_queries.hql`)
```text
OK
total_feedback
240
Time taken: 25.68 seconds, Fetched: 1 row(s)

OK
issue_category	feedback_count
billing	30
customer service	30
electricity pricing	30
other	30
power interruption	30
renewable energy	30
supply quality	30
voltage fluctuation	30
Time taken: 44.019 seconds, Fetched: 8 row(s)

OK
state	district	feedback_count
Delhi	South Delhi	15
Gujarat	Ahmedabad	15
Gujarat	Surat	15
Karnataka	Bengaluru Urban	15
Karnataka	Mysuru	15
Kerala	Ernakulam	15
Maharashtra	Mumbai Suburban	15
Maharashtra	Nagpur	15
Maharashtra	Pune	15
Punjab	Ludhiana	15
Rajasthan	Jaipur	15
Tamil Nadu	Chennai	15
Tamil Nadu	Coimbatore	15
Telangana	Hyderabad	15
Uttar Pradesh	Lucknow	15
West Bengal	Kolkata	15
Time taken: 43.846 seconds, Fetched: 16 row(s)

OK
submitted_date	feedback_count
2026-10-01	4
2026-10-02	4
2026-10-03	5
...
2026-11-19	5
2026-11-20	1
Time taken: 45.25 seconds, Fetched: 51 row(s)
```

### 6.4 MySQL vs. Spark vs. Hive Count Verification (`verify_pipeline.py`)
```text
[PASS] total_feedback: MySQL=240, Spark=240, Hive=240
[PASS] by_issue_category: MySQL=8, Spark=8, Hive=8
[PASS] by_state_district: MySQL=16, Spark=16, Hive=16
[PASS] by_day: MySQL=51, Spark=51, Hive=51
[PASS] All MySQL, Spark, and Hive counts match identically.
```

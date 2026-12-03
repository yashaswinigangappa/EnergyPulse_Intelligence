#!/usr/bin/env bash
set -euo pipefail

: "${MYSQL_HOST:?MYSQL_HOST must be set}"
: "${MYSQL_PORT:=3306}"
: "${MYSQL_DATABASE:=energypulse_db}"
: "${MYSQL_USER:?MYSQL_USER must be set}"
: "${SQOOP_PASSWORD_FILE:=/opt/sqoop-secrets/mysql.password}"
: "${SQOOP_IMPORT_TARGET_DIR:=/energy_pulse/raw/feedback}"

if [[ ! -f "${SQOOP_PASSWORD_FILE}" ]]; then
  echo "ERROR: Sqoop password file not found at ${SQOOP_PASSWORD_FILE}" >&2
  exit 1
fi

chmod 400 "${SQOOP_PASSWORD_FILE}"

echo "[sqoop-import] Running real Sqoop import from ${MYSQL_HOST}:${MYSQL_PORT}/${MYSQL_DATABASE}.feedback -> HDFS ${SQOOP_IMPORT_TARGET_DIR}"

sqoop import \
  --connect "jdbc:mysql://${MYSQL_HOST}:${MYSQL_PORT}/${MYSQL_DATABASE}?useSSL=false&allowPublicKeyRetrieval=true" \
  --username "${MYSQL_USER}" \
  --password-file "file://${SQOOP_PASSWORD_FILE}" \
  --table feedback \
  --columns "feedback_id,feedback_text,source,state,district,issue_category,submitted_at" \
  --target-dir "${SQOOP_IMPORT_TARGET_DIR}" \
  --delete-target-dir \
  --fields-terminated-by '\t' \
  --hive-drop-import-delims \
  --null-string '\\N' \
  --null-non-string '\\N' \
  --num-mappers 2 \
  --split-by feedback_id

echo "[sqoop-import] Import complete. HDFS directory contents:"
hdfs dfs -ls "${SQOOP_IMPORT_TARGET_DIR}"

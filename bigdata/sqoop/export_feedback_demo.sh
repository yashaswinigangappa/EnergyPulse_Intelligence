#!/usr/bin/env bash
set -euo pipefail

: "${MYSQL_HOST:?MYSQL_HOST must be set}"
: "${MYSQL_PORT:=3306}"
: "${MYSQL_DATABASE:=energypulse_db}"
: "${MYSQL_USER:?MYSQL_USER must be set}"
: "${MYSQL_PASSWORD:?MYSQL_PASSWORD must be set}"
: "${SQOOP_PASSWORD_FILE:=/opt/sqoop-secrets/mysql.password}"
: "${SQOOP_IMPORT_TARGET_DIR:=/energy_pulse/raw/feedback}"
: "${SQOOP_EXPORT_TABLE:=feedback_export_staging}"

if [[ ! -f "${SQOOP_PASSWORD_FILE}" ]]; then
  echo "ERROR: Sqoop password file not found at ${SQOOP_PASSWORD_FILE}" >&2
  exit 1
fi

echo "[sqoop-export] Ensuring compatible staging table ${SQOOP_EXPORT_TABLE} exists and is empty..."
MYSQL_PWD="${MYSQL_PASSWORD}" mysql \
  -h "${MYSQL_HOST}" \
  -P "${MYSQL_PORT}" \
  -u "${MYSQL_USER}" \
  "${MYSQL_DATABASE}" < /opt/scripts/export_staging.sql

echo "[sqoop-export] Running real Sqoop export from HDFS ${SQOOP_IMPORT_TARGET_DIR} -> ${MYSQL_DATABASE}.${SQOOP_EXPORT_TABLE}"

sqoop export \
  --connect "jdbc:mysql://${MYSQL_HOST}:${MYSQL_PORT}/${MYSQL_DATABASE}?useSSL=false&allowPublicKeyRetrieval=true" \
  --username "${MYSQL_USER}" \
  --password-file "file://${SQOOP_PASSWORD_FILE}" \
  --table "${SQOOP_EXPORT_TABLE}" \
  --columns "feedback_id,feedback_text,source,state,district,issue_category,submitted_at" \
  --export-dir "${SQOOP_IMPORT_TARGET_DIR}" \
  --input-fields-terminated-by '\t' \
  --input-null-string '\\N' \
  --input-null-non-string '\\N' \
  --num-mappers 1

echo "[sqoop-export] Verifying exported row count in MySQL:"
MYSQL_PWD="${MYSQL_PASSWORD}" mysql \
  -h "${MYSQL_HOST}" \
  -P "${MYSQL_PORT}" \
  -u "${MYSQL_USER}" \
  -e "SELECT COUNT(*) AS exported_rows FROM ${MYSQL_DATABASE}.${SQOOP_EXPORT_TABLE};"

#!/usr/bin/env bash
set -euo pipefail

export JAVA_HOME=/usr/lib/jvm/java-8-openjdk
export HADOOP_HOME=/opt/hadoop
export HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop
export SQOOP_HOME=/opt/sqoop

# Materialize protected Sqoop password file from environment variable (never committed)
mkdir -p /opt/sqoop-secrets
chmod 700 /opt/sqoop-secrets
if [[ -n "${MYSQL_PASSWORD:-}" ]]; then
  PASSWORD_PATH="${SQOOP_PASSWORD_FILE:-/opt/sqoop-secrets/mysql.password}"
  umask 077
  printf '%s' "${MYSQL_PASSWORD}" > "${PASSWORD_PATH}"
  chmod 400 "${PASSWORD_PATH}"
fi

# Format NameNode only on first boot
if [[ ! -d /var/lib/hadoop/dfs/name/current ]]; then
  echo "[entrypoint] Formatting HDFS NameNode..."
  hdfs namenode -format -force -nonInteractive
fi

echo "[entrypoint] Starting HDFS NameNode and DataNode..."
hdfs --daemon start namenode
hdfs --daemon start datanode

echo "[entrypoint] Starting YARN ResourceManager and NodeManager..."
yarn --daemon start resourcemanager
yarn --daemon start nodemanager

# Wait for HDFS to leave safe mode and be writable
echo "[entrypoint] Waiting for HDFS safe mode to clear..."
hdfs dfsadmin -safemode wait

# Ensure base EnergyPulse and Hive directories exist in HDFS
hdfs dfs -mkdir -p /energy_pulse/raw /energy_pulse/cleaned /energy_pulse/aggregated
hdfs dfs -mkdir -p /tmp /user/root /user/hive/warehouse
hdfs dfs -chmod 1777 /tmp /user/hive/warehouse

# Initialize embedded Hive Derby metastore schema once
mkdir -p /var/lib/hive/metastore
if [[ ! -d /var/lib/hive/metastore/metastore_db ]]; then
  echo "[entrypoint] Initializing Hive 3.1.3 Derby metastore schema..."
  (cd /var/lib/hive/metastore && /opt/hive/bin/schematool -dbType derby -initSchema)
fi

echo "[entrypoint] Hadoop HDFS, YARN, Spark, and Hive environment is ready."
exec tail -f /opt/hadoop/logs/*.log

FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive

# Pinned Big Data component versions (all verified compatible on OpenJDK 8)
ENV JAVA_VERSION=8 \
    HADOOP_VERSION=3.2.4 \
    SQOOP_VERSION=1.4.7 \
    COMMONS_LANG_VERSION=2.6 \
    MYSQL_CONNECTOR_VERSION=8.0.30

ENV JAVA_HOME=/usr/lib/jvm/java-8-openjdk \
    HADOOP_HOME=/opt/hadoop \
    HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop \
    HADOOP_COMMON_HOME=/opt/hadoop \
    HADOOP_HDFS_HOME=/opt/hadoop \
    HADOOP_YARN_HOME=/opt/hadoop \
    HADOOP_MAPRED_HOME=/opt/hadoop \
    SQOOP_HOME=/opt/sqoop \
    PATH="/opt/hadoop/bin:/opt/hadoop/sbin:/opt/sqoop/bin:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
    openjdk-8-jdk \
    curl \
    wget \
    netcat-openbsd \
    procps \
    mysql-client \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s /usr/lib/jvm/java-8-openjdk-* /usr/lib/jvm/java-8-openjdk

# Install Apache Hadoop 3.2.4
RUN curl -fsSL "https://archive.apache.org/dist/hadoop/common/hadoop-${HADOOP_VERSION}/hadoop-${HADOOP_VERSION}.tar.gz" -o /tmp/hadoop.tar.gz \
    && tar -xzf /tmp/hadoop.tar.gz -C /opt \
    && mv "/opt/hadoop-${HADOOP_VERSION}" "${HADOOP_HOME}" \
    && rm -f /tmp/hadoop.tar.gz \
    && mkdir -p /var/lib/hadoop/dfs/name /var/lib/hadoop/dfs/data /var/lib/hadoop/tmp /opt/hadoop/logs

# Install Apache Sqoop 1.4.7 (retired archive) + Hadoop 3 compatibility shim (commons-lang 2.6) + MySQL Connector/J 8.0.30
RUN curl -fsSL "https://archive.apache.org/dist/sqoop/${SQOOP_VERSION}/sqoop-${SQOOP_VERSION}.bin__hadoop-2.6.0.tar.gz" -o /tmp/sqoop.tar.gz \
    && tar -xzf /tmp/sqoop.tar.gz -C /opt \
    && mv "/opt/sqoop-${SQOOP_VERSION}.bin__hadoop-2.6.0" "${SQOOP_HOME}" \
    && rm -f /tmp/sqoop.tar.gz \
    && curl -fsSL "https://repo1.maven.org/maven2/commons-lang/commons-lang/${COMMONS_LANG_VERSION}/commons-lang-${COMMONS_LANG_VERSION}.jar" -o "${SQOOP_HOME}/lib/commons-lang-${COMMONS_LANG_VERSION}.jar" \
    && curl -fsSL "https://repo1.maven.org/maven2/mysql/mysql-connector-java/${MYSQL_CONNECTOR_VERSION}/mysql-connector-java-${MYSQL_CONNECTOR_VERSION}.jar" -o "${SQOOP_HOME}/lib/mysql-connector-java-${MYSQL_CONNECTOR_VERSION}.jar"

# Phase 2 additions (appended after cached Hadoop/Sqoop layers)
ENV SPARK_VERSION=3.3.4 \
    HIVE_VERSION=3.1.3 \
    SPARK_HOME=/opt/spark \
    HIVE_HOME=/opt/hive \
    PYSPARK_PYTHON=python3 \
    PATH="/opt/spark/bin:/opt/hive/bin:/opt/hadoop/bin:/opt/hadoop/sbin:/opt/sqoop/bin:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pymysql \
    && rm -rf /var/lib/apt/lists/*

# Install Apache Spark 3.3.4 (Hadoop 3)
RUN curl -fsSL "https://archive.apache.org/dist/spark/spark-${SPARK_VERSION}/spark-${SPARK_VERSION}-bin-hadoop3.tgz" -o /tmp/spark.tar.gz \
    && tar -xzf /tmp/spark.tar.gz -C /opt \
    && mv "/opt/spark-${SPARK_VERSION}-bin-hadoop3" "${SPARK_HOME}" \
    && rm -f /tmp/spark.tar.gz \
    && cp "${SQOOP_HOME}/lib/mysql-connector-java-${MYSQL_CONNECTOR_VERSION}.jar" "${SPARK_HOME}/jars/"

# Install Apache Hive 3.1.3 and align Guava with Hadoop 3.2.4 (27.0-jre replaces 19.0)
RUN curl -fsSL "https://archive.apache.org/dist/hive/hive-${HIVE_VERSION}/apache-hive-${HIVE_VERSION}-bin.tar.gz" -o /tmp/hive.tar.gz \
    && tar -xzf /tmp/hive.tar.gz -C /opt \
    && mv "/opt/apache-hive-${HIVE_VERSION}-bin" "${HIVE_HOME}" \
    && rm -f /tmp/hive.tar.gz \
    && rm -f "${HIVE_HOME}/lib/guava-19.0.jar" \
    && cp "${HADOOP_HOME}/share/hadoop/common/lib/guava-27.0-jre.jar" "${HIVE_HOME}/lib/" \
    && mkdir -p /var/lib/hive/metastore /opt/spark-jobs /opt/hive-scripts /opt/outputs

COPY hive/hive-site.xml "${HIVE_HOME}/conf/hive-site.xml"

# Configure Hadoop 3 runtime environment & daemon user bindings
RUN { \
      echo "export JAVA_HOME=${JAVA_HOME}"; \
      echo "export HDFS_NAMENODE_USER=root"; \
      echo "export HDFS_DATANODE_USER=root"; \
      echo "export HDFS_SECONDARYNAMENODE_USER=root"; \
      echo "export YARN_RESOURCEMANAGER_USER=root"; \
      echo "export YARN_NODEMANAGER_USER=root"; \
    } >> "${HADOOP_CONF_DIR}/hadoop-env.sh"

COPY hadoop/config/*.xml "${HADOOP_CONF_DIR}/"
COPY sqoop/sqoop-env.sh "${SQOOP_HOME}/conf/sqoop-env.sh"
COPY hadoop/entrypoint.sh /opt/scripts/entrypoint.sh
COPY sqoop/import_feedback.sh /opt/scripts/import_feedback.sh
COPY sqoop/export_feedback_demo.sh /opt/scripts/export_feedback_demo.sh
COPY sqoop/export_staging.sql /opt/scripts/export_staging.sql

RUN sed -i 's/\r$//' /opt/scripts/*.sh "${SQOOP_HOME}/conf/sqoop-env.sh" \
    && chmod +x /opt/scripts/*.sh "${SQOOP_HOME}/conf/sqoop-env.sh" \
    && mkdir -p /opt/sqoop-secrets \
    && chmod 700 /opt/sqoop-secrets

EXPOSE 9000 9870 8088

ENTRYPOINT ["/opt/scripts/entrypoint.sh"]

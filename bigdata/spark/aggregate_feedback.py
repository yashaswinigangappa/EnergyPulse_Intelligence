"""Phase 2 Spark Aggregation Job: Generate backend-consumable summaries.

Reads cleaned Parquet data from HDFS /energy_pulse/cleaned/feedback, writes
aggregated summary CSVs back to HDFS (/energy_pulse/aggregated/*) and
writes clean single-file CSVs to /opt/outputs/ for controlled MySQL loading
and backend consumption.
"""
import csv
import os
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F


def write_single_csv(rows: list, headers: list[str], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for row in rows:
            writer.writerow([row[h] for h in headers])


def main() -> None:
    hdfs_uri = os.environ.get("HDFS_NAMENODE_URI", "hdfs://hadoop-sqoop:9000")
    cleaned_dir = f"{hdfs_uri}/energy_pulse/cleaned/feedback"
    agg_base = f"{hdfs_uri}/energy_pulse/aggregated"
    outputs_dir = Path(os.environ.get("OUTPUTS_DIR", "/opt/outputs"))

    spark = SparkSession.builder.appName("EnergyPulse-AggregateFeedback").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")

    df = spark.read.parquet(cleaned_dir).cache()

    overall_df = df.agg(
        F.count("*").alias("total_feedback"),
        F.countDistinct("state").alias("distinct_states"),
        F.countDistinct("state", "district").alias("distinct_districts"),
        F.min("submitted_date").alias("earliest_date"),
        F.max("submitted_date").alias("latest_date"),
        F.sum(F.when(F.col("source") == "synthetic", 1).otherwise(0)).alias("synthetic_count"),
        F.sum(F.when(F.col("source") != "synthetic", 1).otherwise(0)).alias("non_synthetic_count"),
    )

    by_issue_df = (
        df.withColumn("issue_category", F.coalesce(F.col("issue_category"), F.lit("unspecified")))
        .groupBy("issue_category")
        .agg(F.count("*").alias("feedback_count"))
        .orderBy(F.col("feedback_count").desc(), F.col("issue_category").asc())
    )

    by_location_df = (
        df.groupBy("state", "district")
        .agg(F.count("*").alias("feedback_count"))
        .orderBy(F.col("feedback_count").desc(), F.col("state").asc(), F.col("district").asc())
    )

    by_day_df = (
        df.groupBy("submitted_date")
        .agg(F.count("*").alias("feedback_count"))
        .orderBy(F.col("submitted_date").asc())
    )

    # Persist partitioned/single CSV outputs to HDFS
    overall_df.coalesce(1).write.mode("overwrite").option("header", "true").csv(f"{agg_base}/overall_summary")
    by_issue_df.coalesce(1).write.mode("overwrite").option("header", "true").csv(f"{agg_base}/issue_summary")
    by_location_df.coalesce(1).write.mode("overwrite").option("header", "true").csv(f"{agg_base}/location_summary")
    by_day_df.coalesce(1).write.mode("overwrite").option("header", "true").csv(f"{agg_base}/daily_summary")

    # Export clean single CSVs locally for controlled MySQL loading / backend use
    write_single_csv(
        overall_df.collect(),
        ["total_feedback", "distinct_states", "distinct_districts", "earliest_date", "latest_date", "synthetic_count", "non_synthetic_count"],
        outputs_dir / "overall_summary.csv",
    )
    write_single_csv(
        by_issue_df.collect(),
        ["issue_category", "feedback_count"],
        outputs_dir / "issue_summary.csv",
    )
    write_single_csv(
        by_location_df.collect(),
        ["state", "district", "feedback_count"],
        outputs_dir / "location_summary.csv",
    )
    write_single_csv(
        by_day_df.collect(),
        ["submitted_date", "feedback_count"],
        outputs_dir / "daily_summary.csv",
    )

    print(f"[spark-aggregate] Exported aggregated CSVs to {agg_base} and {outputs_dir}")
    spark.stop()


if __name__ == "__main__":
    main()

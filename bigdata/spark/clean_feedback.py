"""Phase 2 Spark Job: Clean and normalize Sqoop-imported feedback from HDFS.

Reads tab-delimited Sqoop output from /energy_pulse/raw/feedback,
drops malformed/null records, removes exact duplicates, normalizes text
and location fields, and writes cleaned Parquet data to /energy_pulse/cleaned/feedback.
"""
import json
import os
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import LongType, StringType, StructField, StructType


RAW_SCHEMA = StructType(
    [
        StructField("feedback_id", LongType(), True),
        StructField("feedback_text", StringType(), True),
        StructField("source", StringType(), True),
        StructField("state", StringType(), True),
        StructField("district", StringType(), True),
        StructField("issue_category", StringType(), True),
        StructField("submitted_at_raw", StringType(), True),
    ]
)


def clean_dataframe(raw_df: DataFrame) -> tuple[DataFrame, dict[str, int]]:
    """Clean, validate, normalize, and deduplicate a raw feedback DataFrame."""
    raw_count = raw_df.count()

    # Parse submitted_at supporting both 'yyyy-MM-dd HH:mm:ss' and '.0' Sqoop millisecond suffix
    parsed_df = raw_df.withColumn(
        "submitted_ts",
        F.coalesce(
            F.to_timestamp(F.trim(F.col("submitted_at_raw")), "yyyy-MM-dd HH:mm:ss.S"),
            F.to_timestamp(F.trim(F.col("submitted_at_raw")), "yyyy-MM-dd HH:mm:ss"),
        ),
    )

    valid_df = parsed_df.filter(
        F.col("feedback_id").isNotNull()
        & F.col("feedback_text").isNotNull()
        & (F.length(F.trim(F.col("feedback_text"))) > 0)
        & F.col("source").isNotNull()
        & (F.length(F.trim(F.col("source"))) > 0)
        & F.col("state").isNotNull()
        & (F.length(F.trim(F.col("state"))) > 0)
        & F.col("district").isNotNull()
        & (F.length(F.trim(F.col("district"))) > 0)
        & F.col("submitted_ts").isNotNull()
    )

    valid_count = valid_df.count()
    malformed_dropped = raw_count - valid_count

    normalized_df = valid_df.select(
        F.col("feedback_id"),
        F.regexp_replace(F.trim(F.col("feedback_text")), r"\s+", " ").alias("feedback_text"),
        F.lower(F.trim(F.col("source"))).alias("source"),
        F.initcap(F.regexp_replace(F.trim(F.col("state")), r"\s+", " ")).alias("state"),
        F.initcap(F.regexp_replace(F.trim(F.col("district")), r"\s+", " ")).alias("district"),
        F.when(
            F.col("issue_category").isNull() | (F.length(F.trim(F.col("issue_category"))) == 0),
            F.lit(None).cast(StringType()),
        )
        .otherwise(F.lower(F.regexp_replace(F.trim(F.col("issue_category")), r"\s+", " ")))
        .alias("issue_category"),
        F.date_format(F.col("submitted_ts"), "yyyy-MM-dd HH:mm:ss").alias("submitted_at"),
        F.date_format(F.col("submitted_ts"), "yyyy-MM-dd").alias("submitted_date"),
    )

    # Remove exact duplicate feedback records deterministically (keep lowest feedback_id)
    content_window = Window.partitionBy(
        "feedback_text", "source", "state", "district", "issue_category", "submitted_at"
    ).orderBy(F.col("feedback_id").asc())

    dedup_df = (
        normalized_df.withColumn("_rn", F.row_number().over(content_window))
        .filter(F.col("_rn") == 1)
        .drop("_rn")
        .dropDuplicates(["feedback_id"])
    )

    cleaned_count = dedup_df.count()
    duplicates_dropped = valid_count - cleaned_count

    stats = {
        "raw_count": raw_count,
        "valid_count": valid_count,
        "malformed_dropped": malformed_dropped,
        "duplicates_dropped": duplicates_dropped,
        "cleaned_count": cleaned_count,
    }
    return dedup_df, stats


def main() -> None:
    hdfs_uri = os.environ.get("HDFS_NAMENODE_URI", "hdfs://hadoop-sqoop:9000")
    raw_dir = f"{hdfs_uri}/energy_pulse/raw/feedback"
    cleaned_dir = f"{hdfs_uri}/energy_pulse/cleaned/feedback"
    metrics_path = Path(os.environ.get("OUTPUTS_DIR", "/opt/outputs")) / "cleaning_metrics.json"

    spark = (
        SparkSession.builder.appName("EnergyPulse-CleanFeedback")
        .config("spark.sql.parquet.writeLegacyFormat", "true")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    raw_df = (
        spark.read.option("sep", "\t")
        .option("nullValue", "\\N")
        .option("mode", "PERMISSIVE")
        .schema(RAW_SCHEMA)
        .csv(f"{raw_dir}/part-m-*")
    )

    cleaned_df, stats = clean_dataframe(raw_df)
    cleaned_df.write.mode("overwrite").parquet(cleaned_dir)

    stats["cleaned_hdfs_path"] = cleaned_dir
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print("[spark-clean] Completed cleaning:", json.dumps(stats))

    spark.stop()


if __name__ == "__main__":
    main()

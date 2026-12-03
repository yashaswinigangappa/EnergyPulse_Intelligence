"""Unit tests for Phase 2 Spark cleaning logic (nulls, malformed rows, duplicates, normalization)."""
import unittest

from pyspark.sql import SparkSession

from clean_feedback import RAW_SCHEMA, clean_dataframe


class CleanFeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.spark = (
            SparkSession.builder.master("local[1]")
            .appName("EnergyPulse-CleanFeedbackTests")
            .getOrCreate()
        )
        cls.spark.sparkContext.setLogLevel("ERROR")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.spark.stop()

    def test_handles_nulls_malformed_duplicates_and_normalization(self) -> None:
        rows = [
            # Valid row with extra spaces and mixed casing
            (1, "  Power   cut in Pune  ", " SYNTHETIC ", " maharashtra ", " pune ", " Power Interruption ", "2026-10-01 08:14:00.0"),
            # Exact duplicate content with different feedback_id (should be dropped)
            (2, "Power cut in Pune", "synthetic", "Maharashtra", "Pune", "power interruption", "2026-10-01 08:14:00"),
            # Valid row with NULL optional issue_category
            (3, "Good voltage stability today.", "synthetic", "karnataka", "mysuru", None, "2026-10-02 09:00:00"),
            # Malformed: blank feedback_text
            (4, "   ", "synthetic", "Delhi", "South Delhi", "other", "2026-10-02 10:00:00"),
            # Malformed: unparseable timestamp
            (5, "Voltage fluctuated.", "synthetic", "Gujarat", "Surat", "voltage fluctuation", "not-a-timestamp"),
            # Malformed: null feedback_id
            (None, "Missing id row", "synthetic", "Gujarat", "Surat", "other", "2026-10-02 11:00:00"),
        ]
        raw_df = self.spark.createDataFrame(rows, schema=RAW_SCHEMA)
        cleaned_df, stats = clean_dataframe(raw_df)
        result = {r["feedback_id"]: r.asDict() for r in cleaned_df.collect()}

        self.assertEqual(stats["raw_count"], 6)
        self.assertEqual(stats["malformed_dropped"], 3)
        self.assertEqual(stats["duplicates_dropped"], 1)
        self.assertEqual(stats["cleaned_count"], 2)

        self.assertEqual(result[1]["feedback_text"], "Power cut in Pune")
        self.assertEqual(result[1]["source"], "synthetic")
        self.assertEqual(result[1]["state"], "Maharashtra")
        self.assertEqual(result[1]["district"], "Pune")
        self.assertEqual(result[1]["issue_category"], "power interruption")
        self.assertEqual(result[1]["submitted_date"], "2026-10-01")

        self.assertIsNone(result[3]["issue_category"])
        self.assertEqual(result[3]["state"], "Karnataka")


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Offline tests for the fixed CSV schema and Excel-safe output."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.exporter import CSV_COLUMNS, MANUAL_COLUMNS, write_csv, write_run_summary


class CsvExporterTests(unittest.TestCase):
    def test_export_uses_schema_and_preserves_caption_text(self) -> None:
        record = {
            "post_id": "AbC123",
            "username": "example_company",
            "caption": 'A comma, a quote: "hello"\nand an emoji: 🏃',
            "gender_representation": "must not be exported",
        }
        with TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory) / "posts.csv"
            row_count = write_csv([record], output_path)
            with output_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
                rows = list(csv.DictReader(csv_file))

        self.assertEqual(row_count, 1)
        self.assertEqual(tuple(rows[0]), CSV_COLUMNS)
        self.assertEqual(rows[0]["caption"], record["caption"])
        for column in MANUAL_COLUMNS:
            self.assertEqual(rows[0][column], "")

    def test_export_writes_header_for_no_records(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory) / "posts.csv"
            row_count = write_csv([], output_path)
            with output_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
                header = next(csv.reader(csv_file))

        self.assertEqual(row_count, 0)
        self.assertEqual(tuple(header), CSV_COLUMNS)

    def test_run_summary_is_utf8_json(self) -> None:
        summary = {"status": "partial", "errors": ["rate limited ⚠️"]}
        with TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory) / "posts.summary.json"
            write_run_summary(summary, output_path)
            with output_path.open("r", encoding="utf-8") as summary_file:
                written_summary = json.load(summary_file)

        self.assertEqual(written_summary, summary)

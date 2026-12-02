"""Offline tests for the command-line contract and export orchestration."""

from datetime import date
from pathlib import Path
import unittest
from unittest.mock import patch

from src.cli import main, parse_options
from src.collector import CollectionAccessError, CollectionResult, CollectionSummary


class CliOptionTests(unittest.TestCase):
    def test_valid_options_are_normalized(self) -> None:
        options = parse_options(
            [
                "--username",
                "@Example.Company",
                "--start",
                "2026-08-11",
                "--end",
                "2026-11-11",
                "--output",
                "output/posts.csv",
                "--max-posts",
                "10",
            ]
        )

        self.assertEqual(options.username, "Example.Company")
        self.assertEqual(options.start, date(2026, 8, 11))
        self.assertEqual(options.end, date(2026, 11, 11))
        self.assertEqual(options.output, Path("output/posts.csv"))
        self.assertEqual(options.max_posts, 10)

    def test_rejects_inverted_date_range(self) -> None:
        with self.assertRaises(SystemExit):
            parse_options(
                [
                    "--username",
                    "example_company",
                    "--start",
                    "2026-11-12",
                    "--end",
                    "2026-11-11",
                    "--output",
                    "output/posts.csv",
                ]
            )

    def test_rejects_non_csv_output(self) -> None:
        with self.assertRaises(SystemExit):
            parse_options(
                [
                    "--username",
                    "example_company",
                    "--start",
                    "2026-08-11",
                    "--end",
                    "2026-11-11",
                    "--output",
                    "output/posts.txt",
                ]
            )

    def test_main_collects_and_exports_without_live_instagram_access(self) -> None:
        result = CollectionResult(
            records=[{"post_id": "AbC123", "post_url": "https://www.instagram.com/p/AbC123/"}],
            summary=CollectionSummary(
                posts_inspected=1,
                rows_collected=1,
                skipped_out_of_range=0,
                duplicates=0,
                errors=(),
                complete=True,
                stopped_at_date_boundary=False,
            ),
        )
        arguments = [
            "--username",
            "example_company",
            "--start",
            "2026-08-11",
            "--end",
            "2026-11-11",
            "--output",
            "output/posts.csv",
        ]

        with (
            patch("src.cli.collect_posts", return_value=result) as collect_posts,
            patch("src.cli.write_csv", return_value=1) as write_csv,
            patch("src.cli.write_run_summary") as write_run_summary,
        ):
            exit_code = main(arguments)

        self.assertEqual(exit_code, 0)
        collect_posts.assert_called_once_with(
            "example_company", date(2026, 8, 11), date(2026, 11, 11), max_posts=None
        )
        write_csv.assert_called_once_with(result.records, Path("output/posts.csv"))
        self.assertEqual(write_run_summary.call_args.args[1], Path("output/posts.summary.json"))
        self.assertEqual(write_run_summary.call_args.args[0]["authentication"], "anonymous")

    def test_main_stops_without_writing_csv_when_access_is_restricted(self) -> None:
        arguments = [
            "--username",
            "example_company",
            "--start",
            "2026-08-11",
            "--end",
            "2026-11-11",
            "--output",
            "output/posts.csv",
        ]

        with (
            patch(
                "src.cli.collect_posts",
                side_effect=CollectionAccessError("login-restricted"),
            ),
            patch("src.cli.write_csv") as write_csv,
            patch("src.cli.write_run_summary") as write_run_summary,
        ):
            exit_code = main(arguments)

        self.assertEqual(exit_code, 1)
        write_csv.assert_not_called()
        self.assertEqual(write_run_summary.call_args.args[0]["status"], "failed")

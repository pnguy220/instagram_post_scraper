"""Command-line parsing and input validation for the research exporter."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timezone
import logging
from pathlib import Path
import re
import sys
from typing import Sequence

from .collector import CollectionAccessError, CollectionResult, collect_posts
from .exporter import write_csv, write_run_summary


USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9._]{1,30}$")


@dataclass(frozen=True)
class CliOptions:
    """Validated command-line inputs for a collection run."""

    username: str
    start: date
    end: date
    output: Path
    max_posts: int | None


def parse_utc_date(value: str) -> date:
    """Parse an ISO 8601 UTC calendar date supplied on the command line."""
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "must be an ISO date in YYYY-MM-DD format"
        ) from error


def parse_username(value: str) -> str:
    """Validate an Instagram handle without its leading @ sign."""
    username = value.strip()
    if username.startswith("@"):
        username = username[1:]
    if not USERNAME_PATTERN.fullmatch(username):
        raise argparse.ArgumentTypeError(
            "must be a 1-30 character Instagram username containing only "
            "letters, numbers, periods, or underscores"
        )
    return username


def build_parser() -> argparse.ArgumentParser:
    """Build the public command-line parser."""
    parser = argparse.ArgumentParser(
        description=(
            "Export metadata for accessible Instagram posts to a CSV "
            "for manual research coding. Dates are inclusive UTC calendar dates."
        )
    )
    parser.add_argument("--username", required=True, type=parse_username)
    parser.add_argument("--start", required=True, type=parse_utc_date)
    parser.add_argument("--end", required=True, type=parse_utc_date)
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="CSV file to generate (for example: output/posts.csv)",
    )
    parser.add_argument(
        "--max-posts",
        type=positive_integer,
        help="Testing only: limit inspected posts and create an incomplete sample.",
    )
    return parser


def positive_integer(value: str) -> int:
    """Accept only positive integer values."""
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive integer") from error
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def parse_options(arguments: Sequence[str] | None = None) -> CliOptions:
    """Parse and cross-validate command-line arguments."""
    args = build_parser().parse_args(arguments)
    if args.start > args.end:
        build_parser().error("--start must be on or before --end")
    if args.output.suffix.lower() != ".csv":
        build_parser().error("--output must name a .csv file")
    return CliOptions(
        username=args.username,
        start=args.start,
        end=args.end,
        output=args.output,
        max_posts=args.max_posts,
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Collect anonymous metadata, export CSV, and record the run summary."""
    options = parse_options(arguments)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    print(
        f"Collecting public metadata anonymously for @{options.username}: "
        f"{options.start.isoformat()} through {options.end.isoformat()} "
        "(UTC, inclusive)."
    )
    if options.max_posts is not None:
        print("Warning: --max-posts produces a potentially incomplete sample.")

    try:
        result = collect_posts(
            options.username,
            options.start,
            options.end,
            max_posts=options.max_posts,
        )
    except CollectionAccessError as error:
        summary_path = _write_summary(
            options,
            result=None,
            status="failed",
            access_error=str(error),
        )
        print(f"Collection stopped: {error}", file=sys.stderr)
        print("No CSV was written. No authentication or bypass was attempted.", file=sys.stderr)
        if summary_path is not None:
            print(f"Run summary saved to {summary_path}.", file=sys.stderr)
        return 1
    except Exception as error:
        summary_path = _write_summary(
            options,
            result=None,
            status="failed",
            access_error=f"Unexpected collection error: {error}",
        )
        print(f"Collection stopped due to an unexpected error: {error}", file=sys.stderr)
        print("No CSV was written. No retry or bypass was attempted.", file=sys.stderr)
        if summary_path is not None:
            print(f"Run summary saved to {summary_path}.", file=sys.stderr)
        return 1

    if options.output.exists():
        print(
            f"Warning: replacing {options.output}. Keep manual coding in a separate "
            "file such as posts_coded.csv."
        )
    try:
        rows_written = write_csv(result.records, options.output)
    except OSError as error:
        print(f"Could not write CSV to {options.output}: {error}", file=sys.stderr)
        return 1

    status = "complete" if result.summary.complete else "partial"
    summary_path = _write_summary(options, result=result, status=status)
    _print_collection_summary(result, options.output, rows_written, summary_path)
    return 0


def _write_summary(
    options: CliOptions,
    *,
    result: CollectionResult | None,
    status: str,
    access_error: str | None = None,
) -> Path | None:
    """Save run metadata without storing posts, media, credentials, or cookies."""
    summary_path = options.output.with_suffix(".summary.json")
    payload: dict[str, object] = {
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "username": options.username,
        "start_date_utc": options.start.isoformat(),
        "end_date_utc": options.end.isoformat(),
        "output_csv": str(options.output),
        "max_posts": options.max_posts,
        "status": status,
        "authentication": "anonymous",
    }
    if result is not None:
        summary = result.summary
        payload["collection"] = {
            "complete": summary.complete,
            "posts_inspected": summary.posts_inspected,
            "rows_collected": summary.rows_collected,
            "skipped_out_of_range": summary.skipped_out_of_range,
            "duplicates": summary.duplicates,
            "errors": list(summary.errors),
            "stopped_at_date_boundary": summary.stopped_at_date_boundary,
        }
    if access_error is not None:
        payload["access_error"] = access_error
    try:
        write_run_summary(payload, summary_path)
    except OSError as error:
        print(f"Could not write run summary to {summary_path}: {error}", file=sys.stderr)
        return None
    return summary_path


def _print_collection_summary(
    result: CollectionResult,
    output_path: Path,
    rows_written: int,
    summary_path: Path | None,
) -> None:
    """Print collection completeness and omission counts for the researcher."""
    summary = result.summary
    print("Collection summary:")
    print(f"  Posts inspected: {summary.posts_inspected}")
    print(f"  Rows exported: {rows_written}")
    print(f"  Skipped out of range: {summary.skipped_out_of_range}")
    print(f"  Duplicate shortcodes: {summary.duplicates}")
    print(f"  Metadata issues: {len(summary.errors)}")
    if summary.stopped_at_date_boundary:
        print("  Date boundary: stopped after 10 consecutive older posts")
    print(f"  CSV: {output_path}")
    if summary_path is not None:
        print(f"  Run summary: {summary_path}")
    if summary.complete:
        if summary.stopped_at_date_boundary:
            print("  Status: complete date-window traversal")
        else:
            print("  Status: complete traversal")
    else:
        print("  Status: PARTIAL traversal — do not treat this CSV as complete.")


if __name__ == "__main__":
    raise SystemExit(main())

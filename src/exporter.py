"""CSV schema and deterministic export helpers."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
import json
from pathlib import Path
from typing import Any


CSV_COLUMNS = (
    "post_id",
    "username",
    "date_utc",
    "post_url",
    "post_type",
    "carousel_item_count",
    "image_item_count",
    "video_item_count",
    "caption",
    "likes",
    "comments",
)


def normalize_record(record: Mapping[str, Any]) -> dict[str, Any]:
    """Keep only exported metadata fields and fill missing fields with blanks."""
    return {column: record.get(column, "") for column in CSV_COLUMNS}


def write_csv(records: Iterable[Mapping[str, Any]], output_path: Path) -> int:
    """Replace *output_path* with an Excel-friendly, schema-stable CSV.

    Returns the number of data rows written. The caller is responsible for
    sorting records deterministically before export.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    row_count = 0
    with output_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for record in records:
            writer.writerow(normalize_record(record))
            row_count += 1
    return row_count


def write_run_summary(summary: Mapping[str, Any], output_path: Path) -> None:
    """Replace *output_path* with a small, human-readable run summary JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as summary_file:
        json.dump(summary, summary_file, ensure_ascii=False, indent=2, sort_keys=True)
        summary_file.write("\n")

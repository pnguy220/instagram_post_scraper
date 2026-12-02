# Instagram Post Metadata Collector — Project Plan

## 1. Objective

Build a Python command-line tool that collects metadata for publicly accessible Instagram posts from a specified account and date range. Export one CSV row per post, with a link to the original post for review and a companion JSON run summary.

## 2. Scope and constraints

- Input: Instagram username, inclusive start date, inclusive end date, output CSV path.
- Include all accessible post types: single-image posts, standalone videos/Reels, and carousels. Keep each carousel as **one row**, regardless of slide count. Record its type and available slide counts.
- Limit collection to post metadata such as dates, captions, canonical post URLs, available engagement counts, and post type. Media downloads and content analysis are outside the project scope.
- Use Instaloader's public-post metadata interfaces anonymously. Report login requirements, rate limits, inaccessible posts, and API errors without attempting authentication or bypassing access restrictions.
- CSV should remain usable in Excel and portable to another computer; use Instagram post URLs instead of local file paths or expiring CDN media URLs.

## 3. Output schema

Each row represents one post. The column order is fixed.

| Column | Source | Purpose |
| --- | --- | --- |
| `post_id` | Instagram shortcode | Stable unique key |
| `username` | Instagram | Account handle |
| `date_utc` | Instagram | ISO 8601 post timestamp in UTC |
| `post_url` | Constructed from shortcode | `https://www.instagram.com/p/<shortcode>/` |
| `post_type` | Metadata | `single_image`, `single_video`, `carousel`, or `other` |
| `carousel_item_count` | Metadata | Total slides; 1 for standalone posts |
| `image_item_count` | Metadata | Image slides in post |
| `video_item_count` | Metadata | Video slides in post; zero for image-only |
| `caption` | Instagram | Full text; preserve newlines safely in CSV |
| `likes` | Instagram | Integer or blank if unavailable |
| `comments` | Instagram | Integer or blank if unavailable |

Leave unavailable engagement and carousel counts blank. Log metadata retrieval errors when they occur.

## 4. Repository structure

```text
ig_research/
  README.md
  CODEX_PROJECT_PLAN_REVISED.md
  requirements.txt
  .gitignore
  src/
    __init__.py
    cli.py             # Parse arguments and coordinate collection
    collector.py       # Instaloader profile/post metadata traversal
    exporter.py        # Write metadata CSV and JSON run summary
  tests/
    test_cli.py
    test_collector.py
    test_exporter.py
  output/
    .gitkeep
```

Dependencies: Python 3.11+ and `instaloader`; prefer the standard library (`argparse`, `csv`, `datetime`, `logging`, `pathlib`) for everything else. Pin/test dependency versions. Never commit credentials, session files, or personal data.

## 5. Collection logic

1. Validate username, date range, and output path. Treat dates as UTC calendar dates; include both boundary dates. Document timezone convention.
2. Initialize Instaloader in anonymous mode with media downloads disabled.
3. Fetch the profile and iterate posts. Filter using each post's `date_utc`. To limit requests for older history, stop after 10 consecutive posts older than the start date. A post dated on or after the start date resets the counter. Record when this rule is used and account for the possibility of missed posts when the profile is substantially out of order.
4. Determine whether a post is a single image, standalone video/Reel, carousel, or an unclassified future type. Inspect carousel sidecar metadata without fetching media content. Retain every accessible post.
5. Extract post shortcode, UTC timestamp, caption, canonical URL, type, counts, and available engagement values. Never store direct CDN image links as the main review reference; they can expire.
6. Deduplicate by shortcode, sort by timestamp then shortcode, and export as UTF-8 with BOM (`utf-8-sig`) for convenient Excel opening. Quote captions correctly using Python's `csv` module.
7. Report inspected posts, exported rows, out-of-range posts, duplicates, and metadata errors. If access fails before any posts can be inspected, report the failure and omit the CSV. If access is interrupted later, export the records collected so far and mark the run as partial.
8. Save the run date, counts, status, and access limitations in the companion JSON summary.

## 6. CLI contract

```bash
python -m src.cli --username example_account --start 2026-08-11 --end 2026-11-11 --output output/posts.csv
```

Use `--max-posts` for a limited test run and mark its output as partial. Replace the generated CSV deterministically on each export and warn when the output path already exists.

## 7. Using the output

Open the CSV in a spreadsheet or load it into an analysis tool. Check the JSON run summary for partial results and access errors. Use `post_url` to open the source post. Links depend on the post remaining available on Instagram.

## 8. Testing and acceptance criteria

Use mocked Instaloader post objects to verify the following behaviors offline.

- Date boundaries include both start and end dates; dates outside are excluded.
- Single-image, standalone video/Reel, and carousel posts each produce exactly one row.
- Mixed and video-only carousels are included with accurate image/video counts.
- Captions with commas, quotes, emojis, and line breaks round-trip correctly through CSV.
- Missing captions/engagement fields are handled without crashes or fabricated values.
- Duplicate shortcodes are eliminated and row order is deterministic.
- No image/video files are written, and no media download functions are invoked.
- CSV headers match the 11 metadata fields in the schema, even when input records contain additional fields.
- Errors and incomplete access are clearly reported.

One command should produce a metadata-only CSV of accessible posts in the requested date range, with links to the original posts and a companion JSON summary.

## 9. Implementation milestones

**Milestone 1 — Skeleton.** Set up the Python project, dependencies, README, CLI arguments, and sample CSV schema.

**Milestone 2 — Metadata collector.** Implement profile iteration, date filtering, post-type classification, failure handling, and record normalization.

**Milestone 3 — CSV export.** Write a deterministic, Excel-compatible metadata CSV and a JSON collection summary.

**Milestone 4 — Verification.** Build fixture-based tests and perform an optional small live test on an accessible public account. Report access limitations.

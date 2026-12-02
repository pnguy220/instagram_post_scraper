# Instagram Sports Media Research — CSV Collection Plan

## 1. Objective
Build a small, maintainable Python command-line application that collects **publicly accessible Instagram posts** from a specified company account during a configurable date range (initially the previous three months) and exports **one CSV row per Instagram post**. The researcher will open each post through its permanent Instagram URL and **manually code gender and ethnic representation** in Excel. **Do not download or save image or video files. Do not implement AI analysis.**

## 2. Scope and constraints
- Input: Instagram username, inclusive start date, inclusive end date, output CSV path.
- Include all accessible post types: single-image posts, standalone videos/Reels, and carousels. Keep each carousel as **one row**, regardless of slide count. Record its type and available slide counts.
- Collect post metadata only: dates, captions, canonical post URLs, engagement counts when available, and post type. No local image storage, thumbnails, AI API, demographic inference, or automatic labeling.
- Use Instaloader's Python metadata interfaces when permitted and working. Access to Instagram is not guaranteed: handle login requirements, rate limits, inaccessible posts, and API changes gracefully. Do not circumvent restrictions or automate evasion.
- CSV should remain usable in Excel and portable to another computer; use Instagram post URLs instead of local file paths or expiring CDN media URLs.

## 3. Output schema
Each row represents one post. Use stable column order:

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
| `gender_representation` | Manual | Empty on export |
| `ethnic_representation` | Manual | Empty on export |
| `sport` | Manual | Empty on export |
| `representation_notes` | Manual | Empty on export |
| `review_status` | Manual | Empty on export |

Do not guess missing engagement values. If a metadata field cannot be fetched, leave it blank and log the issue. Research categories are user-defined and must not be populated by software.

## 4. Proposed repository structure
```text
instagram-research/
  README.md
  requirements.txt
  .gitignore
  src/
    __init__.py
    cli.py             # Parse arguments and coordinate collection
    collector.py       # Instaloader profile/post metadata traversal
    exporter.py        # Normalize records and write CSV
  tests/
    test_collector.py
    test_exporter.py
  output/
    .gitkeep
```

Dependencies: Python 3.11+ and `instaloader`; prefer the standard library (`argparse`, `csv`, `datetime`, `logging`, `pathlib`) for everything else. Pin/test dependency versions. Never commit credentials, session files, or personal data.

## 5. Collection logic
1. Validate username, date range, and output path. Treat dates as UTC calendar dates; include both boundary dates. Document timezone convention.
2. Initialize Instaloader for **metadata access only**. Do not call `download_post`, `download_pic`, or other media-download methods. Prefer anonymous access when available; optional user-controlled authentication may be documented but not required for MVP.
3. Fetch the profile and iterate posts. Filter using each post's `date_utc`; do not assume a CLI post filter limits metadata requests. Stop only after 10 consecutive posts older than the inclusive start date; a newer or in-range post resets that counter, so a single old pinned post does not end collection. Record when this date-boundary stop is used.
4. Determine whether a post is a single image, standalone video/Reel, carousel, or an unclassified future type. Inspect carousel sidecar metadata without fetching media content. Retain every accessible post.
5. Extract post shortcode, UTC timestamp, caption, canonical URL, type, counts, and available engagement values. Never store direct CDN image links as the main review reference; they can expire.
6. Deduplicate by shortcode, sort by timestamp then shortcode, and export as UTF-8 with BOM (`utf-8-sig`) for convenient Excel opening. Quote captions correctly using Python's `csv` module.
7. Print summary: posts inspected, rows exported, skipped out-of-range, duplicates, and errors. Fail with an actionable message if no posts can be accessed; do not silently produce a misleading complete dataset.
8. Save a lightweight run log or summary with collection date and any access limitations. Do not claim completeness unless the date window was traversed successfully.

## 6. CLI contract
Example command (implement this interface):
```bash
python -m src.cli --username example_company --start 2026-08-11 --end 2026-11-11 --output output/posts.csv
```
Add `--max-posts` for testing only, with a clear warning that this creates an incomplete sample. A dry-run or fixture mode is useful but optional. Avoid duplicate rows on repeated runs; for MVP, replace the generated CSV deterministically rather than appending. Warn that regenerating overwrites manually entered research columns; recommend keeping manual coding in a separate working copy, e.g. `posts_coded.csv`, or implement a safe merge later.

## 7. Manual research workflow
Open `output/posts.csv` in Excel. Use the `post_url` column to open the original Instagram post and inspect all images in a carousel. Fill in the five manual research columns based on the entire carousel. Define your own codebook before coding. Do not infer athletes' ethnicity or gender identity from appearance alone; use explicit, verifiable context, and allow `unknown` or `not specified`. A post URL may become unavailable if content is removed or privacy changes; the CSV preserves captions and metadata but **does not archive the images**.

## 8. Testing and acceptance criteria
Use mocked Instaloader post objects (no live Instagram access required for unit tests) to verify:
- Date boundaries include both start and end dates; dates outside are excluded.
- Single-image, standalone video/Reel, and carousel posts each produce exactly one row.
- Mixed and video-only carousels are included with accurate image/video counts.
- Captions with commas, quotes, emojis, and line breaks round-trip correctly through CSV.
- Missing captions/engagement fields are handled without crashes or fabricated values.
- Duplicate shortcodes are eliminated and row order is deterministic.
- No image/video files are written, and no media download functions are invoked.
- Manual coding columns exist and are blank on initial export.
- Errors and incomplete access are clearly reported.

**Definition of done:** One command creates a well-formed CSV of accessible, eligible posts in the requested date range, with clickable permanent post links and blank manual-coding fields, without saving any images or videos.

## 9. Implementation sequence for Codex
**Milestone 1 — Skeleton:** Set up Python project, dependencies, README, CLI arguments, and sample CSV schema.

**Milestone 2 — Metadata collector:** Implement profile iteration, date filtering, image/carousel inclusion logic, graceful failures, and record normalization.

**Milestone 3 — CSV export:** Write deterministic Excel-compatible CSV, blank manual columns, and collection summary. No media downloads.

**Milestone 4 — Verification:** Build fixture-based tests and perform an optional small live test on an accessible public account. Report access limitations honestly.

## 10. Initial Codex instruction
> Read `CODEX_PROJECT_PLAN_REVISED.md` and implement only Milestone 1 first. Explain the planned module boundaries and the exact Instaloader metadata properties you intend to use. Do not download media, implement AI analysis, or populate demographic categories. Write simple, readable code and unit tests. Wait for my approval before proceeding to Milestone 2.

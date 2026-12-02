# Instagram Sports Media Research

A small Python command-line project for exporting metadata about publicly
accessible Instagram posts to CSV for manual research coding.

The project deliberately does **not** download images or videos, save media
URLs, perform AI analysis, or populate demographic research fields.

## Status

Milestones 1–3 are complete: the command-line application anonymously
collects accessible post metadata and creates an Excel-friendly CSV plus a
small run-summary JSON file.

## Requirements

- Python 3.11 or newer
- WSL Ubuntu (or another supported Python environment)

Create and activate a virtual environment from the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run a collection

The collector starts in anonymous mode only. It does not request credentials,
load browser cookies, create sessions, download images/videos, or try to work
around Instagram restrictions.

```bash
python -m src.cli \
  --username example_company \
  --start 2026-08-11 \
  --end 2026-11-11 \
  --output output/posts.csv
```

Dates are UTC calendar dates and both endpoints are inclusive. `--max-posts`
is for testing only and produces a potentially incomplete sample:

```bash
python -m src.cli \
  --username example_company \
  --start 2026-08-11 \
  --end 2026-11-11 \
  --output output/posts_sample.csv \
  --max-posts 10
```

Each successful run replaces the requested CSV and writes a sibling summary,
for example `output/posts.summary.json`. The summary records the collection
time, counts, completion status, and access limitations. Keep manual coding in
a separate file such as `posts_coded.csv`.

If anonymous access is restricted, the program reports the error, saves a
failed run summary when possible, writes no CSV, and stops. It does not retry,
prompt for authentication, load cookies, or attempt a bypass.

## Metadata collection behavior

The CLI initializes Instaloader with every media-download and metadata-file
option disabled, then uses metadata only. It stops after 10 consecutive posts
older than the requested start date, reducing requests for older account
history. A single old pinned post cannot trigger the stop because any newer or
in-range post resets the count. The run summary records when this date-boundary
stop was used. It includes single-image posts, standalone videos and Reels,
and every carousel, including video-only carousels.

The collector uses the post shortcode, UTC timestamp, caption, engagement
counts when available, and sidecar `is_video` flags. `post_type` is
`single_image`, `single_video`, `carousel`, or `other` if Instagram exposes a
new type that cannot yet be classified. It never reads or stores image/video
URLs or media bytes. It reports a partial/incomplete traversal if Instagram
errors partway through and does not claim the resulting records are complete.

## CSV schema

The exporter creates a UTF-8-with-BOM CSV in this stable column order:

```text
post_id,username,date_utc,post_url,post_type,carousel_item_count,image_item_count,video_item_count,caption,likes,comments,gender_representation,ethnic_representation,sport,representation_notes,review_status
```

The five research columns at the end are always blank on initial export. Keep
manual coding in a separate copy such as `posts_coded.csv`, since later
collections will replace generated CSV files deterministically.

## Tests

The test suite is offline and requires no Instagram access:

```bash
python -m unittest discover -s tests -v
```

## Safety and privacy

Do not commit passwords, cookies, session files, generated research data, or
manually coded data. The included `.gitignore` excludes common session and
output files. The collector uses only Instaloader metadata interfaces and
never invokes media-download methods.

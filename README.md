# Instagram Post Metadata Collector

A Python command-line tool that collects publicly accessible Instagram post
metadata for a specified account and date range. It produces an Excel-friendly
CSV with one row per post and a companion JSON run summary. The tool collects
metadata only and links to the original posts.

## Requirements

- Python 3.11 or newer
- Windows, macOS, or Linux (including WSL)

Run the setup commands for your shell from the project directory.

### macOS, Linux, and WSL (Bash or Zsh)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Windows (PowerShell)

Create a virtual environment and use its Python directly. Activation is optional.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run a collection

The collector starts in anonymous mode only. It does not request credentials,
load browser cookies, create sessions, download images/videos, or try to work
around Instagram restrictions.

On macOS, Linux, or WSL, run this from the project directory with the virtual
environment activated.

```bash
python -m src.cli \
  --username example_account \
  --start 2026-08-11 \
  --end 2026-11-11 \
  --output output/posts.csv
```

On Windows PowerShell, run the same collection on one line.

```powershell
.\.venv\Scripts\python.exe -m src.cli --username example_account --start 2026-08-11 --end 2026-11-11 --output output/posts.csv
```

Replace `example_account` with the account you want to collect from.

Dates are UTC calendar dates and both endpoints are inclusive. `--max-posts`
is for testing only and produces a potentially incomplete sample:

```bash
python -m src.cli \
  --username example_account \
  --start 2026-08-11 \
  --end 2026-11-11 \
  --output output/posts_sample.csv \
  --max-posts 10
```

An export replaces the requested CSV and writes a companion summary, for
example `output/posts.summary.json`. The summary records the collection time,
counts, completion status, and access limitations. If access fails before any
posts can be inspected, the tool reports the failure and attempts to save a
failed summary without writing a CSV. If traversal is interrupted after some
posts have been inspected, the tool exports the records collected so far and
marks the run as `partial`.

## Metadata collection behavior

The CLI initializes Instaloader with every media-download and metadata-file
option disabled, then uses metadata only. It stops after 10 consecutive posts
older than the requested start date, reducing requests for older account
history. A single old pinned post cannot trigger the stop because any newer or
in-range post resets the count. The run summary records when this date-boundary
stop was used. This rule assumes the profile timeline is mostly chronological,
so unusual ordering can still lead to missed posts. The collector includes
single-image posts, standalone videos and Reels, and carousels of any media mix.

The collector deduplicates posts by shortcode and sorts them by UTC timestamp,
then shortcode. `post_type` is `single_image`, `single_video` (including Reels),
`carousel`, or `other` for an unclassified type. Each carousel occupies one row.

## CSV schema

The exporter creates a UTF-8-with-BOM CSV in this stable column order:

```text
post_id,username,date_utc,post_url,post_type,carousel_item_count,image_item_count,video_item_count,caption,likes,comments
```

`post_id` is the Instagram shortcode, and `post_url` links to the original
post. Captions retain Unicode and line breaks. Unavailable engagement counts
and carousel counts are left blank. Open the CSV in a spreadsheet or load it
into another tool using the header above.

## Tests

The test suite is offline and requires no Instagram access:

```bash
python -m unittest discover -s tests -v
```

## Safety and privacy

The included `.gitignore` excludes common session files and generated exports
under `output/`.

"""Metadata-only collection and post classification for Instagram research.

The module deliberately never calls Instaloader's download methods and never
reads ``Post.url``, ``PostSidecarNode.display_url``, or video URLs. It uses
only post metadata and constructs permanent review links from shortcodes.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timezone
import logging
from typing import Any


LOGGER = logging.getLogger(__name__)

# Instagram profile posts are ordinarily newest-first. Requiring a substantial
# run of posts before the start date protects against an old pinned post or a
# small ordering anomaly without traversing an account's entire history.
EARLY_STOP_OLDER_POSTS = 10


class CollectionAccessError(RuntimeError):
    """Raised when Instagram metadata cannot be accessed for a collection run."""


@dataclass(frozen=True)
class CollectionSummary:
    """Counts and completeness information for one metadata traversal."""

    posts_inspected: int
    rows_collected: int
    skipped_out_of_range: int
    duplicates: int
    errors: tuple[str, ...]
    complete: bool
    stopped_at_date_boundary: bool


@dataclass(frozen=True)
class CollectionResult:
    """Normalized, sorted records and an honest accounting of the traversal."""

    records: list[dict[str, object]]
    summary: CollectionSummary


def create_metadata_loader() -> Any:
    """Create Instaloader configured defensively for metadata access only.

    No collection code calls a download method. These disabled options provide
    an additional safeguard if this loader is ever reused accidentally. This
    function does not login, load cookies, or create a session.
    """
    try:
        import instaloader
    except ImportError as error:
        raise CollectionAccessError(
            "Instaloader is not installed. Activate the project virtual environment "
            "and run: python -m pip install -r requirements.txt"
        ) from error

    return instaloader.Instaloader(
        quiet=True,
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False,
        compress_json=False,
        post_metadata_txt_pattern="",
        storyitem_metadata_txt_pattern="",
        max_connection_attempts=1,
    )


def collect_posts(
    username: str,
    start: date,
    end: date,
    *,
    max_posts: int | None = None,
    loader: Any | None = None,
    profile_factory: Callable[[Any, str], Any] | None = None,
) -> CollectionResult:
    """Collect eligible post metadata from one accessible Instagram profile.

    ``start`` and ``end`` are inclusive UTC calendar dates. Traversal stops
    after a conservative run of posts older than ``start``; an old pinned post
    alone cannot trigger that stop. Supplying ``max_posts`` intentionally
    creates a possibly incomplete testing sample.
    """
    if start > end:
        raise ValueError("start must be on or before end")
    if max_posts is not None and max_posts < 1:
        raise ValueError("max_posts must be a positive integer")

    if loader is None:
        loader = create_metadata_loader()
    if profile_factory is None:
        profile_factory = _profile_from_username

    try:
        profile = profile_factory(loader, username)
        posts = profile.get_posts()
    except Exception as error:
        raise CollectionAccessError(
            f"Could not access posts for @{username}. The account may be private, "
            "unavailable, login-restricted, or rate-limited."
        ) from error

    profile_username = _optional_text(profile, "username") or username
    return collect_from_posts(
        posts,
        username=profile_username,
        start=start,
        end=end,
        max_posts=max_posts,
    )


def collect_from_posts(
    posts: Iterable[Any],
    *,
    username: str,
    start: date,
    end: date,
    max_posts: int | None = None,
) -> CollectionResult:
    """Normalize an iterable of post-like objects without network access.

    This seam permits fixture-based testing and keeps Instaloader network logic
    outside post filtering and classification.
    """
    if start > end:
        raise ValueError("start must be on or before end")
    if max_posts is not None and max_posts < 1:
        raise ValueError("max_posts must be a positive integer")

    records_by_shortcode: dict[str, dict[str, object]] = {}
    errors: list[str] = []
    inspected = skipped_out_of_range = 0
    duplicates = 0
    complete = max_posts is None
    stopped_at_date_boundary = False
    older_post_streak = 0

    try:
        for post in posts:
            if max_posts is not None and inspected >= max_posts:
                break
            inspected += 1
            try:
                timestamp = _utc_datetime(getattr(post, "date_utc"))
                if not start <= timestamp.date() <= end:
                    skipped_out_of_range += 1
                    if timestamp.date() < start:
                        older_post_streak += 1
                        if older_post_streak >= EARLY_STOP_OLDER_POSTS:
                            stopped_at_date_boundary = True
                            break
                    else:
                        older_post_streak = 0
                    continue

                older_post_streak = 0

                record = normalize_post(post, username, timestamp, errors)

                shortcode = str(record["post_id"])
                if shortcode in records_by_shortcode:
                    duplicates += 1
                    continue
                records_by_shortcode[shortcode] = record
            except Exception as error:
                older_post_streak = 0
                message = f"Could not process post {inspected}: {error}"
                LOGGER.warning(message)
                errors.append(message)
    except Exception as error:
        message = f"Post traversal stopped before completion: {error}"
        LOGGER.warning(message)
        errors.append(message)
        complete = False
        if inspected == 0:
            raise CollectionAccessError(
                f"Could not access posts for @{username}. The account may be private, "
                "unavailable, login-restricted, or rate-limited."
            ) from error

    records = sorted(
        records_by_shortcode.values(),
        key=lambda record: (str(record["date_utc"]), str(record["post_id"])),
    )
    return CollectionResult(
        records=records,
        summary=CollectionSummary(
            posts_inspected=inspected,
            rows_collected=len(records),
            skipped_out_of_range=skipped_out_of_range,
            duplicates=duplicates,
            errors=tuple(errors),
            complete=complete,
            stopped_at_date_boundary=stopped_at_date_boundary,
        ),
    )


def normalize_post(
    post: Any,
    username: str,
    timestamp: datetime | None = None,
    issues: list[str] | None = None,
) -> dict[str, object]:
    """Return one record for every accessible post, regardless of media type."""
    timestamp = _utc_datetime(timestamp or getattr(post, "date_utc"))
    shortcode = str(getattr(post, "shortcode"))
    typename = getattr(post, "typename")

    if typename == "GraphImage":
        post_type = "single_image"
        carousel_item_count, image_item_count, video_item_count = 1, 1, 0
    elif typename == "GraphSidecar":
        carousel_item_count, image_item_count, video_item_count = _sidecar_counts(
            post, issues, shortcode
        )
        post_type = "carousel"
    elif _is_video_post(post, typename, issues, shortcode):
        post_type = "single_video"
        carousel_item_count, image_item_count, video_item_count = 1, 0, 1
    else:
        # Preserve an accessible post even if Instagram introduces a new type
        # that this version of Instaloader does not classify yet.
        post_type = "other"
        carousel_item_count, image_item_count, video_item_count = 1, 0, 0

    return {
        "post_id": shortcode,
        "username": username,
        "date_utc": timestamp.isoformat(),
        "post_url": f"https://www.instagram.com/p/{shortcode}/",
        "post_type": post_type,
        "carousel_item_count": carousel_item_count,
        "image_item_count": image_item_count,
        "video_item_count": video_item_count,
        "caption": _optional_text(post, "caption", issues, shortcode),
        "likes": _optional_count(post, "likes", issues, shortcode),
        "comments": _optional_count(post, "comments", issues, shortcode),
    }


def _sidecar_counts(
    post: Any, issues: list[str] | None, shortcode: str
) -> tuple[int | str, int | str, int | str]:
    """Count sidecar item types without retrieving any media bytes."""
    try:
        nodes = list(post.get_sidecar_nodes())
        carousel_item_count = len(nodes)
        video_item_count = sum(bool(getattr(node, "is_video")) for node in nodes)
    except Exception as error:
        _record_optional_issue(issues, shortcode, "sidecar metadata", error)
        return "", "", ""
    return carousel_item_count, carousel_item_count - video_item_count, video_item_count


def _is_video_post(
    post: Any, typename: str, issues: list[str] | None, shortcode: str
) -> bool:
    """Identify standalone videos/Reels while preserving unknown post types."""
    if typename in {"GraphVideo", "GraphClip", "GraphReel"}:
        return True
    try:
        return bool(getattr(post, "is_video"))
    except Exception as error:
        _record_optional_issue(issues, shortcode, "is_video", error)
        return False


def _profile_from_username(loader: Any, username: str) -> Any:
    """Resolve a profile through Instaloader only when a live run is requested."""
    import instaloader

    return instaloader.Profile.from_username(loader.context, username)


def _utc_datetime(value: datetime) -> datetime:
    """Normalize a post timestamp to a timezone-aware UTC datetime."""
    if not isinstance(value, datetime):
        raise ValueError("post has no valid UTC timestamp")
    if value.tzinfo is None:
        # Older Instaloader versions returned naive date_utc values; their
        # documented convention is UTC, so preserve that meaning explicitly.
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _optional_text(
    source: Any,
    attribute: str,
    issues: list[str] | None = None,
    shortcode: str | None = None,
) -> str:
    """Read optional text without losing an otherwise usable post."""
    try:
        value = getattr(source, attribute)
    except Exception as error:
        _record_optional_issue(issues, shortcode, attribute, error)
        return ""
    return "" if value is None else str(value)


def _optional_count(
    source: Any,
    attribute: str,
    issues: list[str] | None,
    shortcode: str,
) -> int | str:
    """Read an optional engagement count, leaving unavailable values blank."""
    try:
        value = getattr(source, attribute)
    except Exception as error:
        _record_optional_issue(issues, shortcode, attribute, error)
        return ""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if value is not None:
        _record_optional_issue(issues, shortcode, attribute, ValueError("not an integer"))
    return ""


def _record_optional_issue(
    issues: list[str] | None,
    shortcode: str | None,
    attribute: str,
    error: Exception,
) -> None:
    """Log an unavailable optional field without excluding the post."""
    message = (
        f"Post {shortcode or '<unknown>'}: {attribute} unavailable; "
        f"exporting a blank value ({error})."
    )
    LOGGER.warning(message)
    if issues is not None:
        issues.append(message)

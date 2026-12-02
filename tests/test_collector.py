"""Fixture-based tests for metadata-only post collection."""

from datetime import date, datetime, timezone
import unittest

from src.collector import (
    EARLY_STOP_OLDER_POSTS,
    CollectionAccessError,
    collect_from_posts,
    collect_posts,
)


class FakeNode:
    def __init__(self, is_video: bool) -> None:
        self.is_video = is_video


class FakePost:
    def __init__(
        self,
        shortcode: str,
        timestamp: datetime,
        typename: str,
        *,
        nodes: list[FakeNode] | None = None,
        caption: str | None = "Caption",
        likes: int | None = 10,
        comments: int | None = 2,
        is_video: bool = False,
    ) -> None:
        self.shortcode = shortcode
        self.date_utc = timestamp
        self.typename = typename
        self._nodes = nodes or []
        self.caption = caption
        self.likes = likes
        self.comments = comments
        self.is_video = is_video
        self.download_calls = 0

    def get_sidecar_nodes(self) -> list[FakeNode]:
        return self._nodes

    def download_post(self) -> None:
        self.download_calls += 1
        raise AssertionError("media download must never be called")


class UnavailableEngagementPost(FakePost):
    @property
    def likes(self) -> int:
        raise RuntimeError("login required")

    @likes.setter
    def likes(self, value: int | None) -> None:
        del value


class FakeProfile:
    username = "canonical_company"

    def __init__(self, posts: list[FakePost]) -> None:
        self._posts = posts

    def get_posts(self) -> list[FakePost]:
        return self._posts


def utc(year: int, month: int, day: int, hour: int = 12) -> datetime:
    return datetime(year, month, day, hour, tzinfo=timezone.utc)


class CollectorTests(unittest.TestCase):
    def test_includes_boundaries_and_excludes_outside_dates(self) -> None:
        posts = [
            FakePost("start", utc(2026, 8, 1), "GraphImage"),
            FakePost("end", utc(2026, 8, 31), "GraphImage"),
            FakePost("before", utc(2026, 7, 31), "GraphImage"),
            FakePost("after", utc(2026, 9, 1), "GraphImage"),
        ]

        result = collect_from_posts(
            posts,
            username="example_company",
            start=date(2026, 8, 1),
            end=date(2026, 8, 31),
        )

        self.assertEqual([record["post_id"] for record in result.records], ["start", "end"])
        self.assertEqual(result.summary.skipped_out_of_range, 2)
        self.assertTrue(result.summary.complete)

    def test_collects_images_videos_reels_and_all_carousels(self) -> None:
        single = FakePost("single", utc(2026, 8, 2), "GraphImage")
        carousel = FakePost(
            "carousel", utc(2026, 8, 3), "GraphSidecar", nodes=[FakeNode(False), FakeNode(False)]
        )
        mixed = FakePost(
            "mixed", utc(2026, 8, 4), "GraphSidecar", nodes=[FakeNode(False), FakeNode(True)]
        )
        video = FakePost("video", utc(2026, 8, 5), "GraphVideo", is_video=True)
        video_carousel = FakePost(
            "video-carousel", utc(2026, 8, 6), "GraphSidecar", nodes=[FakeNode(True)]
        )
        reel = FakePost("reel", utc(2026, 8, 7), "GraphClip")
        other = FakePost("other", utc(2026, 8, 8), "FutureInstagramType")

        result = collect_from_posts(
            [single, carousel, mixed, video, video_carousel, reel, other],
            username="example_company",
            start=date(2026, 8, 1),
            end=date(2026, 8, 31),
        )

        rows = {record["post_id"]: record for record in result.records}
        self.assertEqual(rows["single"]["post_type"], "single_image")
        self.assertEqual(rows["carousel"]["carousel_item_count"], 2)
        self.assertEqual(rows["carousel"]["image_item_count"], 2)
        self.assertEqual(rows["mixed"]["image_item_count"], 1)
        self.assertEqual(rows["mixed"]["video_item_count"], 1)
        self.assertEqual(rows["video"]["post_type"], "single_video")
        self.assertEqual(rows["video"]["video_item_count"], 1)
        self.assertEqual(rows["video-carousel"]["post_type"], "carousel")
        self.assertEqual(rows["video-carousel"]["image_item_count"], 0)
        self.assertEqual(rows["video-carousel"]["video_item_count"], 1)
        self.assertEqual(rows["reel"]["post_type"], "single_video")
        self.assertEqual(rows["other"]["post_type"], "other")
        self.assertEqual(result.summary.rows_collected, 7)
        self.assertEqual(sum(post.download_calls for post in [single, carousel, mixed]), 0)

    def test_deduplicates_and_sorts_records_deterministically(self) -> None:
        result = collect_from_posts(
            [
                FakePost("b", utc(2026, 8, 2), "GraphImage"),
                FakePost("a", utc(2026, 8, 1), "GraphImage"),
                FakePost("b", utc(2026, 8, 2), "GraphImage"),
            ],
            username="example_company",
            start=date(2026, 8, 1),
            end=date(2026, 8, 31),
        )

        self.assertEqual([record["post_id"] for record in result.records], ["a", "b"])
        self.assertEqual(result.summary.duplicates, 1)
        self.assertEqual(result.records[0]["post_url"], "https://www.instagram.com/p/a/")

    def test_stops_after_conservative_run_of_posts_before_start_date(self) -> None:
        old_pinned_post = FakePost("pinned-old", utc(2026, 1, 1), "GraphImage")
        in_range_post = FakePost("in-range", utc(2026, 6, 1), "GraphImage")
        old_posts = [
            FakePost(f"old-{index}", utc(2026, 4, 1), "GraphImage")
            for index in range(EARLY_STOP_OLDER_POSTS)
        ]
        posts = [old_pinned_post, in_range_post, *old_posts]

        result = collect_from_posts(
            posts,
            username="example_company",
            start=date(2026, 5, 1),
            end=date(2026, 6, 30),
        )

        self.assertEqual([record["post_id"] for record in result.records], ["in-range"])
        self.assertEqual(result.summary.posts_inspected, 2 + EARLY_STOP_OLDER_POSTS)
        self.assertTrue(result.summary.stopped_at_date_boundary)
        self.assertTrue(result.summary.complete)

    def test_missing_optional_metadata_is_blank_and_recorded(self) -> None:
        post = UnavailableEngagementPost(
            "restricted", utc(2026, 8, 2), "GraphImage", caption=None, comments=None
        )
        result = collect_from_posts(
            [post],
            username="example_company",
            start=date(2026, 8, 1),
            end=date(2026, 8, 31),
        )

        self.assertEqual(result.records[0]["caption"], "")
        self.assertEqual(result.records[0]["likes"], "")
        self.assertEqual(result.records[0]["comments"], "")
        self.assertEqual(len(result.summary.errors), 1)

    def test_collect_posts_uses_canonical_profile_username_without_network(self) -> None:
        profile = FakeProfile([FakePost("post", utc(2026, 8, 2), "GraphImage")])
        result = collect_posts(
            "requested_company",
            date(2026, 8, 1),
            date(2026, 8, 31),
            loader=object(),
            profile_factory=lambda loader, username: profile,
        )

        self.assertEqual(result.records[0]["username"], "canonical_company")

    def test_marks_result_incomplete_when_iteration_fails_after_a_post(self) -> None:
        def interrupted_posts() -> object:
            yield FakePost("first", utc(2026, 8, 2), "GraphImage")
            raise RuntimeError("rate limited")

        result = collect_from_posts(
            interrupted_posts(),
            username="example_company",
            start=date(2026, 8, 1),
            end=date(2026, 8, 31),
        )

        self.assertEqual(result.summary.rows_collected, 1)
        self.assertFalse(result.summary.complete)
        self.assertIn("Post traversal stopped", result.summary.errors[0])

    def test_raises_actionable_error_when_no_posts_can_be_accessed(self) -> None:
        def inaccessible_posts() -> object:
            raise RuntimeError("login required")
            yield None

        with self.assertRaises(CollectionAccessError):
            collect_from_posts(
                inaccessible_posts(),
                username="example_company",
                start=date(2026, 8, 1),
                end=date(2026, 8, 31),
            )

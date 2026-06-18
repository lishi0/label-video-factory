import unittest
from pathlib import Path

from video_auto_editor.config import RoughCutConfig
from video_auto_editor.media import MediaFile
from video_auto_editor.planner import build_rough_cut_plan


class PlannerTests(unittest.TestCase):
    def test_build_rough_cut_plan_splits_long_sources_and_keeps_order(self):
        media = [
            MediaFile(path=Path("raw/a.mp4"), duration=13.0, width=1920, height=1080, has_audio=True),
            MediaFile(path=Path("raw/b.mp4"), duration=4.0, width=1920, height=1080, has_audio=False),
        ]
        rough_cut = RoughCutConfig(min_clip_seconds=3, max_clip_seconds=5, handle_seconds=0.25)

        plan = build_rough_cut_plan(media, rough_cut)

        self.assertEqual([clip.source.name for clip in plan.clips], ["a.mp4", "a.mp4", "a.mp4", "b.mp4"])
        self.assertEqual([(clip.start, clip.end) for clip in plan.clips], [(0.0, 5.0), (4.75, 9.75), (9.5, 13.0), (0.0, 4.0)])
        self.assertAlmostEqual(plan.duration, 17.5)

    def test_build_rough_cut_plan_skips_sources_below_minimum_duration(self):
        media = [
            MediaFile(path=Path("raw/tiny.mp4"), duration=1.2, width=1920, height=1080, has_audio=True),
            MediaFile(path=Path("raw/keep.mp4"), duration=3.5, width=1920, height=1080, has_audio=True),
        ]

        plan = build_rough_cut_plan(media, RoughCutConfig(min_clip_seconds=3, max_clip_seconds=10))

        self.assertEqual([clip.source.name for clip in plan.clips], ["keep.mp4"])


if __name__ == "__main__":
    unittest.main()

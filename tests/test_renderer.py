import tempfile
import unittest
from pathlib import Path

from video_auto_editor.config import TargetConfig
from video_auto_editor.media import MediaFile
from video_auto_editor.planner import Clip, RoughCutPlan
from video_auto_editor.renderer import build_ffmpeg_render_command, write_concat_file


class RendererTests(unittest.TestCase):
    def test_write_concat_file_uses_inpoint_and_outpoint_for_each_clip(self):
        plan = RoughCutPlan(
            clips=[
                Clip(source=Path("raw/a.mp4"), start=1.0, end=4.5),
                Clip(source=Path("raw/b.mp4"), start=0.0, end=2.0),
            ]
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            concat_path = write_concat_file(plan, Path(temp_dir))
            content = concat_path.read_text(encoding="utf-8")

        self.assertIn("file 'raw/a.mp4'", content)
        self.assertIn("inpoint 1.000", content)
        self.assertIn("outpoint 4.500", content)
        self.assertIn("file 'raw/b.mp4'", content)

    def test_build_ffmpeg_render_command_sets_publish_friendly_defaults(self):
        command = build_ffmpeg_render_command(
            concat_file=Path("work/concat.txt"),
            output_file=Path("output/final.mp4"),
            target=TargetConfig(width=1080, height=1920, fps=30),
        )

        joined = " ".join(command)
        self.assertEqual(command[:4], ["ffmpeg", "-y", "-f", "concat"])
        self.assertIn("scale=1080:1920:force_original_aspect_ratio=decrease", joined)
        self.assertIn("pad=1080:1920:(ow-iw)/2:(oh-ih)/2", joined)
        self.assertIn("-movflags", command)
        self.assertIn("+faststart", command)


if __name__ == "__main__":
    unittest.main()

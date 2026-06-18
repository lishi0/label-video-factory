import json
import tempfile
import unittest
from pathlib import Path

from video_auto_editor.config import WorkflowConfig, load_config


class ConfigTests(unittest.TestCase):
    def test_load_config_merges_defaults_with_file_values(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "workflow.json"
            config_path.write_text(
                json.dumps(
                    {
                        "project_name": "launch-cut",
                        "raw_dir": "footage",
                        "output_dir": "published",
                        "target": {"width": 1080, "height": 1920},
                        "rough_cut": {"max_clip_seconds": 8},
                    }
                ),
                encoding="utf-8",
            )

            config = load_config(config_path)

        self.assertEqual(config.project_name, "launch-cut")
        self.assertEqual(config.raw_dir, Path("footage"))
        self.assertEqual(config.output_dir, Path("published"))
        self.assertEqual(config.target.width, 1080)
        self.assertEqual(config.target.height, 1920)
        self.assertEqual(config.rough_cut.max_clip_seconds, 8)
        self.assertEqual(config.rough_cut.min_clip_seconds, WorkflowConfig().rough_cut.min_clip_seconds)


if __name__ == "__main__":
    unittest.main()

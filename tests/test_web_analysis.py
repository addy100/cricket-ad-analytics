import tempfile
import unittest
import csv
import io
from pathlib import Path

from cricket_ads.video import AdSegment
from cricket_ads.web_analysis import (
    MAX_UPLOAD_BYTES,
    MAX_VIDEO_DURATION_SEC,
    MAX_CONFIGURED_NAMES,
    MAX_NAME_LENGTH,
    analyze_upload,
    rows_to_csv,
    validate_upload,
    validate_brand_names,
)


class WebAnalysisTests(unittest.TestCase):
    def test_enforces_size_duration_and_extension_limits(self):
        with self.assertRaisesRegex(ValueError, "200 MB"):
            validate_upload("match.mp4", MAX_UPLOAD_BYTES + 1, 60)
        with self.assertRaisesRegex(ValueError, "5-minute"):
            validate_upload("match.mp4", 100, MAX_VIDEO_DURATION_SEC + 1)
        with self.assertRaisesRegex(ValueError, "Unsupported video format"):
            validate_upload("match.exe", 100, 60)

    def test_upload_file_is_removed_after_successful_analysis(self):
        observed_paths = []

        def duration_reader(path):
            observed_paths.append(Path(path))
            self.assertTrue(Path(path).is_file())
            return 60

        def scanner(path, brands, players, **kwargs):
            self.assertTrue(Path(path).is_file())
            return 60, [
                AdSegment(
                    start_sec=10,
                    end_sec=30,
                    over=4,
                    match_phase="initial_overs",
                    star_context="",
                    brands={"Dream11": 0.9},
                )
            ]

        with tempfile.TemporaryDirectory() as directory:
            duration, rows = analyze_upload(
                "match.mp4",
                b"video-data",
                ["Dream11"],
                [],
                duration_reader=duration_reader,
                scanner=scanner,
            )

        self.assertEqual(duration, 60)
        self.assertEqual(rows[0]["brand"], "Dream11")
        self.assertFalse(observed_paths[0].exists())

    def test_upload_file_is_removed_after_scanner_error(self):
        observed_paths = []

        def scanner(path, brands, players, **kwargs):
            observed_paths.append(Path(path))
            raise RuntimeError("controlled scanner failure")

        with self.assertRaisesRegex(RuntimeError, "controlled scanner failure"):
            analyze_upload(
                "match.mp4",
                b"video-data",
                ["Dream11"],
                [],
                duration_reader=lambda _path: 60,
                scanner=scanner,
            )

        self.assertFalse(observed_paths[0].exists())

    def test_csv_has_header_for_empty_results(self):
        contents = rows_to_csv([])

        self.assertIn(b"file_name,start_sec,end_sec", contents)

    def test_csv_escapes_formula_values_and_name_limits(self):
        contents = rows_to_csv(
            [
                {
                    "file_name": "=1+1.mp4",
                    "brand": "@SUM(1,1)",
                    "match_phase": "initial_overs",
                    "star_context": "",
                }
            ]
        ).decode("utf-8-sig")
        row = next(csv.DictReader(io.StringIO(contents)))

        self.assertEqual(row["file_name"], "'=1+1.mp4")
        self.assertEqual(row["brand"], "'@SUM(1,1)")
        with self.assertRaisesRegex(ValueError, "at least one brand"):
            validate_brand_names([], [])
        with self.assertRaisesRegex(ValueError, "no more than"):
            validate_brand_names(["brand"] * (MAX_CONFIGURED_NAMES + 1), [])
        with self.assertRaisesRegex(ValueError, "characters or fewer"):
            validate_brand_names(["x" * (MAX_NAME_LENGTH + 1)], [])


if __name__ == "__main__":
    unittest.main()

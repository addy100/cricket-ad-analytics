import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from cricket_ads.video import scan_video


class FakeFrame:
    shape = (100, 100, 3)

    def __init__(self, number):
        self.number = number


class FakeCapture:
    def __init__(self, _path):
        self.position = 0

    def isOpened(self):
        return True

    def get(self, prop):
        return {
            1: 1.0,
            2: 81,
        }.get(prop, 0)

    def set(self, _prop, value):
        self.position = int(value)

    def read(self):
        frame = FakeFrame(self.position)
        self.position += 1
        return True, frame

    def release(self):
        pass


class FakeReader:
    def readtext(self, frame, detail, paragraph):
        self.assertions = (detail, paragraph)
        number = frame.number
        if number == 0:
            return [([[0, 75], [20, 75], [20, 85], [0, 85]], "3.2 CRR", 0.99)]
        if number >= 50:
            return [([[0, 75], [20, 75], [20, 85], [0, 85]], "4.1 CRR", 0.99)]
        if number == 20:
            return [([[0, 10], [30, 10], [30, 20], [0, 20]], "Dream11", 0.95)]
        if number == 30:
            return [([[0, 10], [20, 10], [20, 20], [0, 20]], "Jio", 0.9)]
        return []


class ScanVideoTests(unittest.TestCase):
    def test_scans_sampled_scoreboard_and_brands_into_candidate_segments(self):
        fake_cv2 = types.SimpleNamespace(
            VideoCapture=FakeCapture,
            CAP_PROP_FPS=1,
            CAP_PROP_FRAME_COUNT=2,
            CAP_PROP_POS_FRAMES=3,
        )
        fake_easyocr = types.SimpleNamespace(
            Reader=lambda _languages, gpu: FakeReader()
        )
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "match.mp4"
            video.touch()
            with patch.dict(sys.modules, {"cv2": fake_cv2, "easyocr": fake_easyocr}):
                duration, segments = scan_video(
                    video,
                    brands=["Dream11", "Jio"],
                    star_players=[],
                    sample_interval_sec=10,
                )

        self.assertEqual(duration, 81)
        self.assertEqual(len(segments), 2)
        self.assertEqual([segment.brands for segment in segments], [
            {"Dream11": 0.95},
            {"Jio": 0.9},
        ])
        self.assertTrue(all(segment.match_phase == "initial_overs" for segment in segments))


if __name__ == "__main__":
    unittest.main()

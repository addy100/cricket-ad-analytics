import unittest

from cricket_ads.video import (
    FrameObservation,
    build_ad_segments,
    classify_phase,
    match_brand_mentions,
)
from cricket_ads.forecast import append_match_history, forecast_next_match


class VideoAnalysisTests(unittest.TestCase):
    def test_splits_ad_break_into_eligible_bounded_slots(self):
        observations = [
            FrameObservation(0, True, 4, None),
            FrameObservation(10, False, None, None, {"Dream11": 0.9}),
            FrameObservation(40, False, None, None, {"Jio": 0.8}),
            FrameObservation(75, True, 5, None),
        ]

        segments = build_ad_segments(observations, duration_sec=90)

        self.assertEqual(len(segments), 3)
        self.assertTrue(all(15 <= segment.duration_sec <= 30 for segment in segments))
        self.assertEqual(segments[0].brands, {"Dream11": 0.9})
        self.assertEqual(segments[1].brands, {"Jio": 0.8})
        self.assertEqual(segments[0].match_phase, "initial_overs")

    def test_discards_short_false_positive_and_preserves_unknown_phase(self):
        observations = [
            FrameObservation(0, False, None, None, {"Tata": 0.9}),
            FrameObservation(8, True, 10, None),
            FrameObservation(20, False, None, None),
        ]

        segments = build_ad_segments(observations, duration_sec=30)

        self.assertEqual(segments, [])
        self.assertEqual(classify_phase(None, None), "unknown")

    def test_brand_matching_handles_ocr_typo(self):
        matches = match_brand_mentions([("DR3AM11", 0.95)], ["Dream11"])

        self.assertIn("Dream11", matches)
        self.assertGreater(matches["Dream11"], 0.7)

    def test_brand_matching_ignores_low_confidence_ocr(self):
        matches = match_brand_mentions([("Dream11", 0.1)], ["Dream11"])

        self.assertEqual(matches, {})

    def test_forecast_requires_match_level_history(self):
        result = forecast_next_match(
            [
                {"match_id": "match-1", "brand": "Jio"},
                {"match_id": "match-2", "brand": "Tata"},
            ]
        )

        self.assertIn("need at least 3 prior matches", result)

    def test_reprocessing_match_replaces_its_history(self):
        history = [
            {"match_id": "match-1", "brand": "Jio"},
            {"match_id": "match-2", "brand": "Tata"},
        ]
        current = [{"match_id": "match-1", "brand": "CRED"}]

        updated = append_match_history(history, current, "match-1")

        self.assertEqual([row["brand"] for row in updated], ["Tata", "CRED"])


if __name__ == "__main__":
    unittest.main()

import unittest

from cricket_ads.session_store import (
    clear_session_database,
    get_session_database,
    load_latest_analysis,
    load_settings,
    save_analysis,
    save_settings,
)


class SessionDatabaseTests(unittest.TestCase):
    def test_separate_sessions_have_isolated_settings_and_results(self):
        first_state = {}
        second_state = {}
        first_db = get_session_database(first_state)
        second_db = get_session_database(second_state)

        save_settings(first_db, {"brands": ["Dream11"]})
        save_analysis(first_db, "match.mp4", 60, [{"brand": "Dream11"}])

        self.assertEqual(load_settings(first_db), {"brands": ["Dream11"]})
        self.assertEqual(load_settings(second_db), {})
        self.assertIsNotNone(load_latest_analysis(first_db))
        self.assertIsNone(load_latest_analysis(second_db))
        clear_session_database(first_state)
        second_db.close()


if __name__ == "__main__":
    unittest.main()

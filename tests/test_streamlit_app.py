import unittest

from streamlit.testing.v1 import AppTest


class StreamlitAppTests(unittest.TestCase):
    def test_app_renders_without_errors(self):
        app = AppTest.from_file("streamlit_app.py").run(timeout=30)

        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("Cricket Ad Analyzer" in title.value for title in app.title))
        self.assertTrue(any(button.label == "Analyze video" for button in app.button))


if __name__ == "__main__":
    unittest.main()

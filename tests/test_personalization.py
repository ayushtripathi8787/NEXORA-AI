import tempfile
import unittest
from agent import Store
from nexora import personalization as learning


class PersonalizationTests(unittest.TestCase):
    def test_patterns_feedback_pause_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp)
            def ask(): learning.observe(store,"auto","Compare sensors in a table")
            ask()
            learning.change(store,"enable")
            ask()
            self.assertEqual(learning.profile(store)["suggestions"],[])
            ask()
            profile=learning.profile(Store(tmp))
            self.assertEqual(profile["style"]["key"],"table")
            self.assertEqual(profile["suggestions"][0]["key"],"engineering")
            learning.change(store,"dismiss","engineering")
            learning.change(store,"pause")
            ask()
            self.assertIsNone(learning.profile(store)["style"])
            learning.change(store,"enable")
            self.assertEqual(learning.profile(store)["style"]["count"],2)
            self.assertFalse(learning.profile(store)["suggestions"])
            for _ in range(30): learning.observe(store,"coding","debug")
            self.assertIsNone(learning.profile(store)["style"])
            learning.change(store,"reset")
            self.assertFalse(learning.profile(store)["suggestions"])

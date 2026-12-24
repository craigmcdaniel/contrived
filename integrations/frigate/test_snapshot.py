import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("snapshot", Path(__file__).with_name("snapshot.py"))
snapshot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snapshot)


class SnapshotTests(unittest.TestCase):
    def test_url_requires_https_by_default(self):
        with self.assertRaises(ValueError):
            snapshot.validate_base("http://example.test")
        self.assertEqual(snapshot.validate_base("http://example.test/", True), "http://example.test")

    def test_url_rejects_embedded_credentials(self):
        with self.assertRaises(ValueError):
            snapshot.validate_base("https://user:pass@example.test")

    def test_event_id_rejects_path_components(self):
        for value in ("../secret", "a/b", "", ".."):
            with self.assertRaises(ValueError):
                snapshot.event_id(value)
        self.assertEqual(snapshot.event_id("123.45-abc"), "123.45-abc")

    def test_provenance_preserves_empty_attributes(self):
        event = {"id": "123.45-abc", "camera": "test", "label": "person",
                 "zones": ["door"], "data": {"attributes": [], "score": 0.9}}
        data = snapshot.provenance(event, b"image")
        self.assertEqual(data["source"], "Frigate")
        self.assertEqual(data["attributes"], [])
        self.assertEqual(data["score"], 0.9)
        self.assertEqual(len(data["sha256"]), 64)
        self.assertNotIn("thumbnail", data)


if __name__ == "__main__":
    unittest.main()

import unittest
import tempfile
from pathlib import Path
from core.storage import StorageManager, TrackedComic

class TestStorage(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.storage_file = Path(self.temp_dir.name) / "test_library.json"
        self.mgr = StorageManager(storage_path=self.storage_file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_save_and_retrieve_comic(self):
        comic = TrackedComic(
            id="wonder-woman",
            title="Absolute Wonder Woman",
            query="absoloute woonder woman",
            crg_url="http://lamansion-crg.net/forum/index.php?showtopic=110657",
            origin_count=12,
            crg_count=15,
            crg_links=["ed2k://|file|sample.cbr|100|HASH|/"]
        )
        self.mgr.save_comic(comic)
        
        retrieved = self.mgr.get_comic("wonder-woman")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.title, "Absolute Wonder Woman")
        self.assertEqual(retrieved.origin_count, 12)
        self.assertEqual(retrieved.crg_count, 15)

if __name__ == "__main__":
    unittest.main()

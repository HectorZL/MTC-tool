import unittest
from modules.emule.models import ED2KLink
from modules.emule.manager import EMuleManager

class TestEMule(unittest.TestCase):
    def test_parse_ed2k_link(self):
        link = "ed2k://|file|Absolute%20Wonder%20Woman%2015%20by%20ALHma[CRG].cbr|61235442|D4D7149F01BAD8E6A10CDAB0517CA59F|h=6JQ4O2BMENMZODV22O737FHRVQTSAYRU|/"
        parsed = ED2KLink.parse(link)
        self.assertEqual(parsed.filename, "Absolute Wonder Woman 15 by ALHma[CRG].cbr")
        self.assertEqual(parsed.size_bytes, 61235442)
        self.assertEqual(parsed.size_mb, 58.4)
        self.assertEqual(parsed.file_hash, "D4D7149F01BAD8E6A10CDAB0517CA59F")
        self.assertEqual(parsed.aich_hash, "6JQ4O2BMENMZODV22O737FHRVQTSAYRU")
        self.assertEqual(parsed.issue_number, 15)

    def test_create_collection_file(self):
        mgr = EMuleManager()
        links = [
            "ed2k://|file|Absolute%20Wonder%20Woman%2001.cbr|97069626|98B74520A147859B7AA4AA789BB73AF0|/",
            "ed2k://|file|Absolute%20Wonder%20Woman%2002.cbr|72179269|0D90DC2599CDD35C4F14278C328097F8|/"
        ]
        col_file = mgr.create_collection_file(links, "test_collection")
        self.assertTrue(col_file.exists())
        with open(col_file, "r", encoding="utf-8") as f:
            content = f.read()
    def test_installer_configuration(self):
        import tempfile
        from pathlib import Path
        from modules.emule.installer import EMuleInstaller
        with tempfile.TemporaryDirectory() as tmpdir:
            inst = EMuleInstaller(base_dir=Path(tmpdir))
            inst.configure()
            pref_file = inst.config_dir / "preferences.ini"
            self.assertTrue(pref_file.exists())
            with open(pref_file, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("NetworkKademlia=1", content)
            self.assertIn("WSPort=4711", content)

if __name__ == "__main__":
    unittest.main()

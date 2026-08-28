import unittest
from modules.comparator.comparator import ComicComparator

class TestComparator(unittest.TestCase):
    def test_comparator_delta_calculation(self):
        links = [
            f"ed2k://|file|Comic_Issue_{i:02d}.cbr|10000000|HASH{i:02d}|/"
            for i in range(1, 16)
        ]
        
        # Origen tiene 12 tomos, CRG tiene 15
        result = ComicComparator.compare(
            comic_title="Absolute Wonder Woman",
            crg_raw_links=links,
            origin_count_override=12,
            origin_source="Discord"
        )
        
        self.assertEqual(result.origin_count, 12)
        self.assertEqual(result.crg_count, 15)
        self.assertEqual(result.diff_count, 3)
        self.assertFalse(result.is_up_to_date)
        self.assertEqual(len(result.new_links), 3)
        self.assertEqual(len(result.existing_links), 12)
        self.assertIn("12 ➔ 15 (+3 nuevos)", result.badge_text)

    def test_comparator_up_to_date(self):
        links = [
            f"ed2k://|file|Comic_Issue_{i:02d}.cbr|10000000|HASH{i:02d}|/"
            for i in range(1, 13)
        ]
        
        result = ComicComparator.compare(
            comic_title="Absolute Wonder Woman",
            crg_raw_links=links,
            origin_count_override=12,
            origin_source="Discord"
        )
        
        self.assertEqual(result.diff_count, 0)
        self.assertTrue(result.is_up_to_date)
        self.assertEqual(len(result.new_links), 0)
        self.assertIn("Al día", result.badge_text)

if __name__ == "__main__":
    unittest.main()

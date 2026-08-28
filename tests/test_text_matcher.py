import unittest
from utils.text_matcher import normalize_text, calculate_similarity

class TestTextMatcher(unittest.TestCase):
    def test_normalize_text(self):
        self.assertEqual(normalize_text("Cómic #1: ¡Acción!"), "comic 1 accion")
        self.assertEqual(normalize_text("  Espacios   Múltiples  "), "espacios multiples")

    def test_fuzzy_matching_typos(self):
        # El caso del usuario: "absoltie wonder woman" vs "Absolute Wonder Woman"
        query = "absoltie wonder woman"
        target = "Absolute Wonder Woman (2024)"
        score = calculate_similarity(query, target)
        self.assertGreater(score, 75.0, f"Score {score} debería ser mayor a 75%")

    def test_exact_substring(self):
        query = "batman"
        target = "Batman / Superman: World's Finest #01"
        score = calculate_similarity(query, target)
        self.assertGreaterEqual(score, 90.0)

if __name__ == "__main__":
    unittest.main()

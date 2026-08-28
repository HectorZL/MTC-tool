import unittest
from modules.crg.parser import CRGParser

MOCK_SEARCH_HTML = """
<!DOCTYPE html>
<html>
<body>
<table class="ipbtable">
  <tr>
    <td>
      <a href="http://lamansion-crg.net/forum/index.php?showtopic=98765">Absolute Wonder Woman (2024) [Vol 1]</a>
      <span class="desc">DC Comics - Serie Regular</span>
    </td>
    <td><a href="http://lamansion-crg.net/forum/index.php?showforum=72">DC Comics</a></td>
    <td><a href="http://lamansion-crg.net/forum/index.php?showuser=1234">CRG_Uploader</a></td>
  </tr>
  <tr>
    <td>
      <a href="http://lamansion-crg.net/forum/index.php?showtopic=54321">Wonder Woman: Tierra Uno</a>
    </td>
    <td><a href="http://lamansion-crg.net/forum/index.php?showforum=72">DC Comics</a></td>
    <td><a href="http://lamansion-crg.net/forum/index.php?showuser=5678">Traductor_Master</a></td>
  </tr>
</table>
</body>
</html>
"""

class TestCRGParser(unittest.TestCase):
    def test_parse_search_results(self):
        query = "absoltie wonder woman"
        results = CRGParser.parse_search_results(MOCK_SEARCH_HTML, query)
        
        self.assertEqual(len(results), 2)
        # El primer resultado debe ser el más relevante ("Absolute Wonder Woman")
        best = results[0]
        self.assertIn("Absolute Wonder Woman", best.title)
        self.assertEqual(best.topic_url, "http://lamansion-crg.net/forum/index.php?showtopic=98765")
        self.assertEqual(best.forum_name, "DC Comics")
        self.assertEqual(best.author, "CRG_Uploader")
        self.assertGreater(best.match_score, 70.0)

if __name__ == "__main__":
    unittest.main()

import unittest
from modules.discord.parser import DiscordComicParser
from modules.discord.models import DiscordSearchResult, DiscordMessageResult, ComicIssueExtraction
from modules.comparator.comparator import ComicComparator

class TestDiscordParser(unittest.TestCase):
    def test_range_format_al(self):
        text = "⚡ Absolute Wonder Woman #01 al #03 [Español] [Mega / Drive]"
        info = DiscordComicParser.extract_issue_info(text)
        self.assertEqual(info.total_count, 3)
        self.assertEqual(info.highest_issue, 3)
        self.assertIn(1, info.issues_found)
        self.assertIn(2, info.issues_found)
        self.assertIn(3, info.issues_found)

    def test_range_format_dash(self):
        text = "Batman - La Broma Asesina #1 - #12 Completo en CBR"
        info = DiscordComicParser.extract_issue_info(text)
        self.assertEqual(info.total_count, 12)
        self.assertEqual(info.highest_issue, 12)

    def test_list_of_issues(self):
        text = """
        [APORTE] The Boy Wonder
        #01: https://mega.nz/file/abc
        #02: https://mega.nz/file/def
        #03: https://mega.nz/file/ghi
        #04: https://mega.nz/file/jkl
        """
        info = DiscordComicParser.extract_issue_info(text)
        self.assertEqual(info.total_count, 4)
        self.assertEqual(info.highest_issue, 4)

    def test_explicit_total(self):
        text = "Ultimate Spider-Man (2024) - Total: 8 tomos disponibles"
        info = DiscordComicParser.extract_issue_info(text)
        self.assertEqual(info.total_count, 8)

    def test_tomos_format(self):
        text = "Crisis en Tierras Infinitas - Tomo 1, Tomo 2, Tomo 3, Tomo 4, Tomo 5"
        info = DiscordComicParser.extract_issue_info(text)
        self.assertEqual(info.total_count, 5)
        self.assertEqual(info.highest_issue, 5)

    def test_the_one_above_all_update_embed(self):
        text = """
        POST ACTUALIZADO | ABSOLUTE BATMAN - EDICION PANINI 2025 | DC COMICS [ESPAÑOL] ✔

        Se ha actualizado el post con los capítulos:

        1. Absolute Batman Panini - Tomo 06 al Tomo 13
        """
        info = DiscordComicParser.extract_issue_info(text)
        self.assertEqual(info.highest_issue, 13)
        self.assertEqual(info.total_count, 13)
        self.assertIn(6, info.issues_found)
        self.assertIn(13, info.issues_found)

    def test_empty_or_no_issues(self):
        text = "Hola grupo, alguien tiene cómics de Wonder Woman?"
        info = DiscordComicParser.extract_issue_info(text)
        self.assertEqual(info.total_count, 0)
        self.assertEqual(info.highest_issue, 0)

    def test_comparator_with_discord_search_result(self):
        # Simular resultado de Discord: Post con #01 al #03
        discord_msg = DiscordMessageResult(
            content="Absolute Wonder Woman #01 al #03 disponible en el canal",
            channel_name="dc-comics",
            author="UploaderMTC",
            match_score=95.0
        )
        issue_info = DiscordComicParser.extract_issue_info(discord_msg.content)
        
        discord_res = DiscordSearchResult(
            query="Absolute Wonder Woman",
            server_name="Marvel Todo Comics",
            best_message=discord_msg,
            issue_info=issue_info,
            found=True
        )

        # 4 enlaces en CRG
        crg_links = [
            f"ed2k://|file|Absolute_Wonder_Woman_{i:02d}.cbr|50000000|HASH{i:02d}|/"
            for i in range(1, 5)
        ]

        result = ComicComparator.compare_with_discord(
            comic_title="Absolute Wonder Woman",
            crg_raw_links=crg_links,
            discord_search_result=discord_res
        )

        self.assertEqual(result.origin_count, 3)
        self.assertEqual(result.crg_count, 4)
        self.assertEqual(result.diff_count, 1)
        self.assertFalse(result.is_up_to_date)
        self.assertEqual(len(result.new_links), 1)
        self.assertIn("3 ➔ 4 (+1 nuevos)", result.badge_text)
        self.assertIsNotNone(result.discord_post_info)
        self.assertEqual(result.discord_post_info["tomos_detectados"], 3)

if __name__ == "__main__":
    unittest.main()

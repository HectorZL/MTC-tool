import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

from modules.search_bank.models import ComicEntity, EntityType, WebLookupResult
from modules.search_bank.alias_bank import SearchBank, search_bank, normalize_key
from modules.search_bank.web_lookup import WebAliasLookup
from utils.text_matcher import calculate_similarity

class TestSearchBank(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.custom_file = Path(self.temp_dir.name) / "custom_aliases.json"
        self.bank = SearchBank(custom_file=self.custom_file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_direct_alias_resolution(self):
        """Verifica la resolución directa de nombres y alias populares."""
        # Wolverine / Lobezno
        self.assertEqual(self.bank.get_canonical_name("lobezno"), "Wolverine")
        self.assertEqual(self.bank.get_canonical_name("logan"), "Wolverine")
        self.assertEqual(self.bank.get_canonical_name("wolverine"), "Wolverine")

        # Spider-Man / El Hombre Araña
        self.assertEqual(self.bank.get_canonical_name("el hombre araña"), "Spider-Man")
        self.assertEqual(self.bank.get_canonical_name("spiderman"), "Spider-Man")

        # X-Men / Patrulla-X
        self.assertEqual(self.bank.get_canonical_name("patrulla x"), "X-Men")
        self.assertEqual(self.bank.get_canonical_name("patrulla-x"), "X-Men")
        self.assertEqual(self.bank.get_canonical_name("uncanny x-men"), "X-Men")

        # Deadpool / Masacre
        self.assertEqual(self.bank.get_canonical_name("masacre"), "Deadpool")

        # Daredevil / Dan Defensor
        self.assertEqual(self.bank.get_canonical_name("dan defensor"), "Daredevil")

        # Joker / El Guasón
        self.assertEqual(self.bank.get_canonical_name("el guason"), "Joker")
        self.assertEqual(self.bank.get_canonical_name("el guasón"), "Joker")

        # Sagas / Eventos
        self.assertEqual(self.bank.get_canonical_name("guerra civil"), "Civil War")
        self.assertEqual(self.bank.get_canonical_name("guerras secretas"), "Secret Wars")
        self.assertEqual(self.bank.get_canonical_name("dinastia de m"), "House of M")
        self.assertEqual(self.bank.get_canonical_name("era de apocalipsis"), "Age of Apocalypse")
        self.assertEqual(self.bank.get_canonical_name("crisis en tierras infinitas"), "Crisis on Infinite Earths")

    def test_compound_query_expansion(self):
        """Verifica la descomposición y generación de variantes en búsquedas compuestas."""
        exp = self.bank.expand_query("lobezno arma x")
        self.assertIn("lobezno arma x", [q.lower() for q in exp.expanded_queries])
        # Debe generar variantes que contengan 'wolverine'
        has_wolverine = any("wolverine" in q.lower() for q in exp.expanded_queries)
        self.assertTrue(has_wolverine, f"No se generó variante con Wolverine en {exp.expanded_queries}")

        # Comprobar eventos compuestos
        exp2 = self.bank.expand_query("patrulla x dinastia de m")
        has_xmen = any("x-men" in q.lower() or "house of m" in q.lower() for q in exp2.expanded_queries)
        self.assertTrue(has_xmen, f"No se generaron variantes compuestas para X-Men House of M en {exp2.expanded_queries}")

    def test_text_matcher_with_alias_awareness(self):
        """Verifica que calculate_similarity reconozca alias con puntuación alta."""
        score_wolverine = calculate_similarity("Lobezno", "Wolverine #01")
        self.assertGreaterEqual(score_wolverine, 85.0, f"Score insuficiente para Lobezno vs Wolverine: {score_wolverine}")

        score_spiderman = calculate_similarity("El Hombre Araña", "Spider-Man Vol 1")
        self.assertGreaterEqual(score_spiderman, 85.0, f"Score insuficiente para Hombre Araña vs Spider-Man: {score_spiderman}")

        score_xmen = calculate_similarity("Patrulla X", "Uncanny X-Men #100")
        self.assertGreaterEqual(score_xmen, 85.0, f"Score insuficiente para Patrulla X vs X-Men: {score_xmen}")

    def test_custom_aliases_persistence(self):
        """Verifica la creación, persistencia y eliminación de alias personalizados."""
        added = self.bank.add_custom_alias(
            canonical_name="Moon Knight",
            alias="Caballero de la Noche Blanca"
        )
        self.assertTrue(added)
        self.assertEqual(self.bank.get_canonical_name("caballero de la noche blanca"), "Moon Knight")

        # Eliminar
        removed = self.bank.remove_custom_alias("Moon Knight", "Caballero de la Noche Blanca")
        self.assertTrue(removed)
        self.assertIsNone(self.bank.get_canonical_name("caballero de la noche blanca"))

    def test_web_lookup_mock(self):
        """Verifica el flujo del motor de búsqueda web con datos simulados."""
        cache_file = Path(self.temp_dir.name) / "web_cache.json"
        lookup = WebAliasLookup(cache_file=cache_file)

        mock_opensearch = [
            "Gatubela",
            ["Catwoman"],
            ["Catwoman es un personaje ficticio..."],
            ["https://es.wikipedia.org/wiki/Catwoman"]
        ]

        mock_query_data = {
            "query": {
                "pages": {
                    "123": {
                        "extract": "Catwoman es una superheroína y villana de DC Comics.",
                        "langlinks": [{"lang": "en", "*": "Catwoman (character)"}]
                    }
                }
            }
        }

        with patch.object(lookup, '_http_get_json', side_effect=[mock_opensearch, mock_query_data]):
            res = lookup.search_online("Gatubela")
            self.assertTrue(res.found)
            self.assertEqual(res.canonical_name, "Catwoman")
            self.assertEqual(res.publisher, "DC")

    def test_no_hardcoded_passwords_in_env_example(self):
        """Verifica que .env.example no contenga contraseñas ni correos hardcodeados."""
        env_example_path = Path(__file__).resolve().parent.parent / ".env.example"
        self.assertTrue(env_example_path.exists())
        content = env_example_path.read_text(encoding="utf-8")

        self.assertNotIn("hectorzl04@protonmail.com", content)
        self.assertNotIn("@Hector0406D", content)
        self.assertNotIn("@Hector0406CRG", content)

if __name__ == "__main__":
    unittest.main()

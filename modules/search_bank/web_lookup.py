import json
import urllib.parse
import urllib.request
from pathlib import Path
from typing import List, Optional, Dict, Any

from config.settings import settings
from modules.search_bank.models import WebLookupResult, ComicEntity, EntityType
from modules.search_bank.alias_bank import search_bank, normalize_key
from utils.logger import logger

class WebAliasLookup:
    """
    Motor de búsqueda web para descubrir y resolver alias de personajes, cómics y eventos
    en tiempo real a través de Wikipedia (ES/EN) y APIs públicas abiertas sin claves API.
    Guarda los resultados descubiertos en caché persistente.
    """
    def __init__(self, cache_file: Optional[Path] = None):
        self.cache_file = cache_file or (settings.STORAGE_DIR / "web_aliases_cache.json")
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._load_cache()

    def _load_cache(self):
        if self.cache_file.exists():
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
                logger.debug(f"WebAliasLookup: {len(self._cache)} consultas en caché.")
            except Exception as e:
                logger.error(f"Error cargando web_aliases_cache.json: {e}")

    def _save_cache(self):
        try:
            settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
            with open(self.cache_file, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Error guardando web_aliases_cache.json: {e}")

    def _http_get_json(self, url: str, timeout: int = 5) -> Optional[Any]:
        try:
            headers = {
                "User-Agent": "MTC-P-ComicHub/1.0 (Comic Research Assistant; Python/urllib)"
            }
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as response:
                if response.status == 200:
                    raw_data = response.read().decode("utf-8")
                    return json.loads(raw_data)
        except Exception as e:
            logger.debug(f"Error HTTP en {url}: {e}")
        return None

    def search_online(self, query: str) -> WebLookupResult:
        """
        Busca un término de cómic en la web.
        1. Consulta Wikipedia ES y EN para obtener enlaces interlingüísticos (español <-> inglés).
        2. Extrae extractos/resúmenes y títulos alternativos.
        3. Enriquecer el banco de alias y guardar en caché.
        """
        clean_query = query.strip()
        if not clean_query:
            return WebLookupResult(query=clean_query, found=False)

        norm = normalize_key(clean_query)
        if norm in self._cache:
            data = self._cache[norm]
            return WebLookupResult(**data)

        # 1. Intentar buscar en Wikipedia en Español
        encoded = urllib.parse.quote(clean_query)
        
        # OpenSearch en Wikipedia ES
        opensearch_url = f"https://es.wikipedia.org/w/api.php?action=opensearch&search={encoded}&limit=3&namespace=0&format=json"
        es_search_data = self._http_get_json(opensearch_url)
        
        canonical_name = None
        aliases: List[str] = [clean_query]
        summary = ""
        source_url = ""
        publisher = "Marvel / DC"

        best_title_es = None
        if es_search_data and isinstance(es_search_data, list) and len(es_search_data) >= 2:
            titles = es_search_data[1]
            if titles:
                best_title_es = titles[0]
                if best_title_es not in aliases:
                    aliases.append(best_title_es)

        # Si encontramos título en ES, consultar interlanguage links (enlaces a EN)
        if best_title_es:
            enc_best = urllib.parse.quote(best_title_es)
            langlink_url = f"https://es.wikipedia.org/w/api.php?action=query&titles={enc_best}&prop=langlinks|extracts&lllang=en&exintro=1&explaintext=1&format=json"
            q_data = self._http_get_json(langlink_url)
            
            if q_data and "query" in q_data and "pages" in q_data["query"]:
                pages = q_data["query"]["pages"]
                for p_id, p_info in pages.items():
                    if p_id != "-1":
                        summary = p_info.get("extract", "")[:300]
                        source_url = f"https://es.wikipedia.org/wiki/{enc_best}"
                        
                        # Extraer link en inglés
                        if "langlinks" in p_info:
                            for ll in p_info["langlinks"]:
                                if ll.get("lang") == "en":
                                    en_title = ll.get("*", "")
                                    # Limpiar sufijos como '(character)' o '(comics)'
                                    clean_en = en_title.split("(")[0].strip()
                                    canonical_name = clean_en or en_title
                                    if en_title not in aliases:
                                        aliases.append(en_title)
                                    if clean_en and clean_en not in aliases:
                                        aliases.append(clean_en)

        # 2. Si no obtuvimos canonical de ES, intentar búsqueda inversa en Wikipedia EN
        if not canonical_name:
            en_opensearch_url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={encoded}&limit=3&namespace=0&format=json"
            en_search_data = self._http_get_json(en_opensearch_url)
            if en_search_data and isinstance(en_search_data, list) and len(en_search_data) >= 2:
                en_titles = en_search_data[1]
                if en_titles:
                    best_title_en = en_titles[0]
                    canonical_name = best_title_en.split("(")[0].strip()
                    if best_title_en not in aliases:
                        aliases.append(best_title_en)
                    
                    # Consultar enlaces a español
                    enc_en = urllib.parse.quote(best_title_en)
                    en_q_url = f"https://en.wikipedia.org/w/api.php?action=query&titles={enc_en}&prop=langlinks|extracts&lllang=es&exintro=1&explaintext=1&format=json"
                    en_q_data = self._http_get_json(en_q_url)
                    if en_q_data and "query" in en_q_data and "pages" in en_q_data["query"]:
                        for p_id, p_info in en_q_data["query"]["pages"].items():
                            if p_id != "-1":
                                if not summary:
                                    summary = p_info.get("extract", "")[:300]
                                if not source_url:
                                    source_url = f"https://en.wikipedia.org/wiki/{enc_en}"
                                if "langlinks" in p_info:
                                    for ll in p_info["langlinks"]:
                                        if ll.get("lang") == "es":
                                            es_title = ll.get("*", "").split("(")[0].strip()
                                            if es_title and es_title not in aliases:
                                                aliases.append(es_title)

        found = bool(canonical_name or len(aliases) > 1 or summary)
        if not canonical_name:
            canonical_name = clean_query

        # Detectar editorial en summary
        summary_low = summary.lower()
        if "marvel" in summary_low:
            publisher = "Marvel"
        elif "dc comics" in summary_low or "vertigo" in summary_low:
            publisher = "DC"
        elif "image comics" in summary_low:
            publisher = "Image"
        elif "dark horse" in summary_low:
            publisher = "Dark Horse"

        result = WebLookupResult(
            query=clean_query,
            found=found,
            canonical_name=canonical_name,
            aliases=aliases,
            summary=summary,
            source_url=source_url,
            publisher=publisher
        )

        # Guardar en caché
        self._cache[norm] = result.model_dump()
        self._save_cache()

        # Si se descubrieron alias útiles, registrar en search_bank
        if found and len(aliases) > 1:
            discovered_entity = ComicEntity(
                canonical_name=canonical_name,
                aliases=[a for a in aliases if normalize_key(a) != normalize_key(canonical_name)],
                entity_type=EntityType.CHARACTER,
                publisher=publisher,
                description=summary,
                source="web"
            )
            search_bank._register_entity(discovered_entity)
            search_bank._build_phrase_index()
            logger.info(f"Web Lookup: Alias descubiertos y registrados para '{clean_query}': {aliases}")

        return result

# Instancia singleton de búsqueda web
web_lookup = WebAliasLookup()

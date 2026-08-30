import json
import re
import unicodedata
from pathlib import Path
from typing import List, Dict, Set, Optional, Tuple, Any

from config.settings import settings
from modules.search_bank.models import ComicEntity, EntityType, QueryExpansionResult
from utils.logger import logger

def normalize_key(text: str) -> str:
    """Normaliza texto para búsquedas rápidas: sin tildes, minúsculas, sin signos."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

class SearchBank:
    """
    Banco de Búsqueda y Motor de Alias para Cómics, Personajes, Eventos y Editoriales.
    Permite traducción bidireccional de nombres (ej: Lobezno <-> Wolverine, Patrulla-X <-> X-Men),
    desglose y expansión automática de consultas compuestas.
    """
    def __init__(self, data_file: Optional[Path] = None, custom_file: Optional[Path] = None):
        bundled_path = settings.BUNDLE_DIR / "modules" / "search_bank" / "data" / "comic_dictionary.json"
        local_path = Path(__file__).parent / "data" / "comic_dictionary.json"
        self.data_file = data_file or (bundled_path if bundled_path.exists() else local_path)
        self.custom_file = custom_file or (settings.STORAGE_DIR / "custom_aliases.json")
        
        self.entities: List[ComicEntity] = []
        self._alias_map: Dict[str, ComicEntity] = {}
        self._canonical_map: Dict[str, ComicEntity] = {}
        self._phrases_sorted_by_len: List[Tuple[str, str, ComicEntity]] = [] # (normalized_phrase, raw_alias, entity)
        
        self.load_dictionary()

    def load_dictionary(self):
        """Carga el diccionario estático y los alias personalizados persistentes."""
        self.entities.clear()
        self._alias_map.clear()
        self._canonical_map.clear()
        
        # 1. Cargar diccionario integrado
        if self.data_file.exists():
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for item in data:
                        entity = ComicEntity(**item)
                        self._register_entity(entity)
                logger.debug(f"SearchBank: {len(self.entities)} entidades cargadas del diccionario base.")
            except Exception as e:
                logger.error(f"Error cargando comic_dictionary.json: {e}")

        # 2. Cargar alias personalizados de usuario
        if self.custom_file.exists():
            try:
                with open(self.custom_file, "r", encoding="utf-8") as f:
                    custom_data = json.load(f)
                    for item in custom_data:
                        entity = ComicEntity(**item)
                        entity.source = "custom"
                        self._register_entity(entity, override=True)
                logger.debug(f"SearchBank: Entidades personalizadas cargadas de {self.custom_file.name}.")
            except Exception as e:
                logger.error(f"Error cargando alias personalizados: {e}")

        self._build_phrase_index()

    def _register_entity(self, entity: ComicEntity, override: bool = False):
        norm_canonical = normalize_key(entity.canonical_name)
        
        # Si la entidad ya existe por canonical_name, unificar alias
        if norm_canonical in self._canonical_map and not override:
            existing = self._canonical_map[norm_canonical]
            existing_aliases = set(existing.aliases)
            for a in entity.aliases:
                if a not in existing_aliases:
                    existing.aliases.append(a)
            entity = existing
        else:
            self._canonical_map[norm_canonical] = entity
            if entity not in self.entities:
                self.entities.append(entity)

        # Mapear canonical y todos sus alias
        all_names = [entity.canonical_name] + entity.aliases
        for name in all_names:
            norm_name = normalize_key(name)
            if norm_name:
                self._alias_map[norm_name] = entity

    def _build_phrase_index(self):
        """Construye lista ordenada por longitud descendente para reemplazo de frases compuestas."""
        phrases = []
        for entity in self.entities:
            all_names = [entity.canonical_name] + entity.aliases
            for name in all_names:
                norm = normalize_key(name)
                if norm:
                    phrases.append((norm, name, entity))
        
        # Ordenar por longitud de caracteres (frases más largas primero para evitar sub-coincidencias cortas prematuras)
        self._phrases_sorted_by_len = sorted(phrases, key=lambda x: len(x[0]), reverse=True)

    def resolve(self, query: str) -> Optional[ComicEntity]:
        """Resuelve un nombre o alias exacto directamente a su entidad."""
        norm = normalize_key(query)
        return self._alias_map.get(norm)

    def get_canonical_name(self, query: str) -> Optional[str]:
        """Obtiene el nombre canónico principal para una consulta o alias."""
        entity = self.resolve(query)
        if entity:
            return entity.canonical_name
        return None

    def find_entities_in_text(self, text: str) -> List[ComicEntity]:
        """Detecta todas las entidades de cómic referenciadas dentro de un texto o título (longest-match first)."""
        norm_text = f" {normalize_key(text)} "
        found: List[ComicEntity] = []
        seen_canonicals: Set[str] = set()
        matched_spans: List[Tuple[int, int]] = []

        for norm_phrase, _, entity in self._phrases_sorted_by_len:
            pattern = rf"\b{re.escape(norm_phrase)}\b"
            for match in re.finditer(pattern, norm_text):
                start, end = match.span()
                # Verificar si este span ya está cubierto por una frase más larga
                is_subspan = any(s <= start and end <= e for s, e in matched_spans)
                if not is_subspan:
                    matched_spans.append((start, end))
                    if entity.canonical_name not in seen_canonicals:
                        seen_canonicals.add(entity.canonical_name)
                        found.append(entity)
        return found

    def expand_query(self, query: str, max_expansions: int = 6) -> QueryExpansionResult:
        """
        Analiza una consulta compuesta (ej: 'lobezno arma x', 'el hombre araña guerras secretas')
        y genera variantes intercambiando los alias detectados por sus canónicos y traducciones.
        """
        clean_query = query.strip()
        if not clean_query:
            return QueryExpansionResult(original_query=clean_query)

        detected_entities = self.find_entities_in_text(clean_query)
        
        # Si no se detectó ninguna entidad compuesta, intentar coincidencia directa
        if not detected_entities:
            direct_entity = self.resolve(clean_query)
            if direct_entity:
                detected_entities = [direct_entity]

        if not detected_entities:
            return QueryExpansionResult(
                original_query=clean_query,
                expanded_queries=[clean_query],
                best_canonical_query=clean_query
            )

        # Generar sustituciones
        variants: Set[str] = {clean_query}
        best_canonical = clean_query

        norm_query = f" {normalize_key(clean_query)} "

        # Para cada entidad detectada, encontrar qué frase coincide en la consulta y sustituir
        for entity in detected_entities:
            all_forms = [entity.canonical_name] + entity.aliases
            
            # Hallar qué forma fue la usada en la consulta
            matched_phrase = None
            for form in all_forms:
                norm_form = normalize_key(form)
                pattern = rf"\b{re.escape(norm_form)}\b"
                if re.search(pattern, norm_query):
                    matched_phrase = norm_form
                    break

            if matched_phrase:
                new_variants = set()
                for v in variants:
                    v_norm = normalize_key(v)
                    pattern = rf"\b{re.escape(matched_phrase)}\b"
                    
                    # Probar reemplazar con canonical
                    rep_canonical = re.sub(pattern, normalize_key(entity.canonical_name), v_norm)
                    new_variants.add(rep_canonical)
                    
                    # Probar reemplazar con los alias top
                    for alias in entity.aliases[:3]:
                        rep_alias = re.sub(pattern, normalize_key(alias), v_norm)
                        new_variants.add(rep_alias)

                variants.update(new_variants)

        # Construir mejor canónico
        canonical_built = normalize_key(clean_query)
        for entity in detected_entities:
            all_forms = [entity.canonical_name] + entity.aliases
            for form in all_forms:
                norm_form = normalize_key(form)
                pattern = rf"\b{re.escape(norm_form)}\b"
                if re.search(pattern, f" {canonical_built} "):
                    canonical_built = re.sub(pattern, normalize_key(entity.canonical_name), canonical_built)
                    break
        best_canonical = canonical_built.strip()

        # Filtrar y ordenar variantes: poner la original y la canónica al inicio
        ordered_variants = []
        if clean_query not in ordered_variants:
            ordered_variants.append(clean_query)
        if best_canonical and best_canonical != normalize_key(clean_query) and best_canonical not in ordered_variants:
            ordered_variants.append(best_canonical)

        for v in variants:
            v_clean = v.strip()
            if v_clean and v_clean not in ordered_variants:
                ordered_variants.append(v_clean)

        return QueryExpansionResult(
            original_query=clean_query,
            detected_entities=detected_entities,
            expanded_queries=ordered_variants[:max_expansions],
            best_canonical_query=best_canonical or clean_query
        )

    def search_entities(self, query: str, limit: int = 20) -> List[ComicEntity]:
        """Busca entidades que coincidan con un término en canónico, alias o descripción."""
        norm = normalize_key(query)
        if not norm:
            return self.entities[:limit]

        results = []
        for entity in self.entities:
            score = 0
            norm_canonical = normalize_key(entity.canonical_name)
            if norm == norm_canonical:
                score += 100
            elif norm in norm_canonical:
                score += 80

            for alias in entity.aliases:
                norm_a = normalize_key(alias)
                if norm == norm_a:
                    score += 90
                elif norm in norm_a:
                    score += 60

            if norm in normalize_key(entity.description or ""):
                score += 20

            if score > 0:
                results.append((score, entity))

        results.sort(key=lambda x: x[0], reverse=True)
        return [r[1] for r in results[:limit]]

    def get_all_entities(self, entity_type: Optional[str] = None) -> List[ComicEntity]:
        """Devuelve todas las entidades registradas, opcionalmente filtradas por tipo."""
        if not entity_type:
            return self.entities
        return [e for e in self.entities if e.entity_type == entity_type]

    def add_custom_alias(
        self,
        canonical_name: str,
        alias: str,
        entity_type: str = "character",
        publisher: str = "Marvel",
        description: str = ""
    ) -> bool:
        """Agrega o actualiza un alias personalizado y lo persiste en disco."""
        c_clean = canonical_name.strip()
        a_clean = alias.strip()
        if not c_clean or not a_clean:
            return False

        # Cargar archivo existente de custom
        custom_list = []
        if self.custom_file.exists():
            try:
                with open(self.custom_file, "r", encoding="utf-8") as f:
                    custom_list = json.load(f)
            except Exception:
                custom_list = []

        # Buscar si ya existe la entidad canónica en custom
        found = False
        for item in custom_list:
            if normalize_key(item.get("canonical_name", "")) == normalize_key(c_clean):
                if a_clean not in item.get("aliases", []):
                    item.setdefault("aliases", []).append(a_clean)
                found = True
                break

        if not found:
            custom_list.append({
                "canonical_name": c_clean,
                "aliases": [a_clean],
                "entity_type": entity_type,
                "publisher": publisher,
                "description": description or f"Alias personalizado para {c_clean}",
                "source": "custom"
            })

        # Guardar en disco
        settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        with open(self.custom_file, "w", encoding="utf-8") as f:
            json.dump(custom_list, f, indent=2, ensure_ascii=False)

        # Recargar
        self.load_dictionary()
        logger.info(f"Alias personalizado agregado: '{a_clean}' -> '{c_clean}'")
        return True

    def remove_custom_alias(self, canonical_name: str, alias: str) -> bool:
        """Elimina un alias personalizado guardado."""
        if not self.custom_file.exists():
            return False

        try:
            with open(self.custom_file, "r", encoding="utf-8") as f:
                custom_list = json.load(f)

            c_norm = normalize_key(canonical_name)
            a_norm = normalize_key(alias)

            modified = False
            for item in custom_list:
                if normalize_key(item.get("canonical_name", "")) == c_norm:
                    orig_len = len(item.get("aliases", []))
                    item["aliases"] = [a for a in item.get("aliases", []) if normalize_key(a) != a_norm]
                    if len(item["aliases"]) < orig_len:
                        modified = True
                        break

            if modified:
                with open(self.custom_file, "w", encoding="utf-8") as f:
                    json.dump(custom_list, f, indent=2, ensure_ascii=False)
                self.load_dictionary()
                return True
        except Exception as e:
            logger.error(f"Error eliminando alias personalizado: {e}")
        return False

# Instancia singleton del Banco de Búsqueda
search_bank = SearchBank()

from typing import List, Dict, Set, Optional, Any
from pydantic import BaseModel, Field
from modules.emule.models import ED2KLink
from utils.logger import logger

class ComparisonResult(BaseModel):
    comic_title: str
    origin_source: str = "Discord / Local"
    origin_count: int = 0
    crg_count: int = 0
    diff_count: int = 0
    is_up_to_date: bool = True
    badge_text: str = "Al día"
    badge_type: str = "success"  # success, warning, update_available
    new_links: List[ED2KLink] = Field(default_factory=list)
    existing_links: List[ED2KLink] = Field(default_factory=list)
    all_crg_links: List[ED2KLink] = Field(default_factory=list)

class ComicComparator:
    """
    Compara el estado de un cómic entre la fuente de origen (Discord / Biblioteca local)
    y los enlaces frescos extraídos de La Mansión del CRG.
    """
    @staticmethod
    def compare(
        comic_title: str,
        crg_raw_links: List[str],
        origin_raw_links: Optional[List[str]] = None,
        origin_count_override: Optional[int] = None,
        origin_source: str = "Discord"
    ) -> ComparisonResult:
        # Parsear todos los enlaces de CRG
        crg_links: List[ED2KLink] = [ED2KLink.parse(l) for l in crg_raw_links if l.strip()]

        # Filtrar duplicados por hash o nombre
        unique_crg: List[ED2KLink] = []
        seen_hashes: Set[str] = set()
        for link in crg_links:
            key = link.file_hash or link.filename
            if key and key not in seen_hashes:
                seen_hashes.add(key)
                unique_crg.append(link)

        crg_count = len(unique_crg)

        # Determinar conteo y enlaces de origen (Discord / Local)
        origin_links_raw = origin_raw_links or []
        origin_hashes = {ED2KLink.parse(l).file_hash for l in origin_links_raw if l.strip()}

        # Si se pasa un origin_count_override (por ejemplo, si Discord reporta 12 números)
        if origin_count_override is not None:
            origin_count = origin_count_override
        else:
            origin_count = len(origin_links_raw)

        # Si origin_count es menor que crg_count, los nuevos son los sobrantes
        new_links: List[ED2KLink] = []
        existing_links: List[ED2KLink] = []

        if origin_hashes:
            for item in unique_crg:
                if item.file_hash and item.file_hash in origin_hashes:
                    existing_links.append(item)
                else:
                    new_links.append(item)
        else:
            # Si no hay lista explícita de hashes de origen, pero sabemos que en origen hay N tomos:
            if origin_count < crg_count:
                existing_links = unique_crg[:origin_count]
                new_links = unique_crg[origin_count:]
            else:
                existing_links = unique_crg
                new_links = []

        diff_count = max(0, crg_count - origin_count)
        is_up_to_date = diff_count == 0

        if diff_count > 0:
            badge_text = f"{origin_count} ➔ {crg_count} (+{diff_count} nuevos)"
            badge_type = "update_available"
        else:
            badge_text = f"{crg_count} / {crg_count} (Al día)"
            badge_type = "success"

        return ComparisonResult(
            comic_title=comic_title,
            origin_source=origin_source,
            origin_count=origin_count,
            crg_count=crg_count,
            diff_count=diff_count,
            is_up_to_date=is_up_to_date,
            badge_text=badge_text,
            badge_type=badge_type,
            new_links=new_links,
            existing_links=existing_links,
            all_crg_links=unique_crg
        )

comparator = ComicComparator()

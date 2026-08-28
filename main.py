import sys
from typing import List, Optional
from modules.crg.scraper import CRGScraper
from modules.crg.models import CRGSearchResult, ComicPostDetails
from utils.logger import logger

def search_comic(query: str, limit: int = 10) -> List[CRGSearchResult]:
    """
    Función de alto nivel para buscar cómics en CRG de forma programática.
    """
    with CRGScraper() as scraper:
        return scraper.search(query, max_results=limit)

def get_comic_link(query: str) -> Optional[str]:
    """
    Devuelve directamente el link del post/tema en CRG para una búsqueda dada.
    """
    with CRGScraper() as scraper:
        return scraper.get_best_match_link(query)

def get_comic_details(topic_url: str) -> Optional[ComicPostDetails]:
    """
    Obtiene los detalles y enlaces (elinks, imágenes) de un post de CRG.
    """
    with CRGScraper() as scraper:
        return scraper.get_post_details(topic_url)

if __name__ == "__main__":
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "absolute wonder woman"
    logger.info(f"Buscando enlace para: {query}")
    link = get_comic_link(query)
    if link:
        print(f"\n[ENLACE ENCONTRADO]: {link}")
    else:
        print("\nNo se encontró enlace.")

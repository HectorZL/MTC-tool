from typing import List, Optional, Dict
from playwright.sync_api import Page
from config.settings import settings
from core.browser import BrowserManager
from core.session import SessionManager
from modules.crg.models import CRGSearchResult, ComicPostDetails
from modules.crg.parser import CRGParser
from utils.logger import logger
from utils.text_matcher import calculate_similarity

class CRGScraper:
    """
    Scraper y buscador silencioso para La Mansión del CRG utilizando Microsoft Edge.
    """
    def __init__(self, browser_mgr: Optional[BrowserManager] = None):
        self._external_browser = browser_mgr is not None
        self.browser_mgr = browser_mgr or BrowserManager()

    def __enter__(self):
        if not self._external_browser:
            self.browser_mgr.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if not self._external_browser:
            self.browser_mgr.close()

    def _execute_forum_search(self, page: Page, term: str) -> List[CRGSearchResult]:
        """Ejecuta una búsqueda directa en el formulario sForm del foro."""
        try:
            page.goto(settings.SEARCH_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)

            # Auto-click en avisos legales o popups si aparecen
            BrowserManager.handle_disclaimers_and_popups(page)

            # Verificar si se requiere re-autenticar
            if not SessionManager.is_authenticated(page):
                logger.warning("Sesión inválida al buscar. Reintentando login...")
                if SessionManager.login(self.browser_mgr):
                    page.goto(settings.SEARCH_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                    BrowserManager.handle_disclaimers_and_popups(page)
                else:
                    return []

            search_input = page.locator("form[name='sForm'] input#keywords, input#keywords").first
            if search_input.count() == 0:
                return []

            search_input.fill(term)

            submit_btn = page.locator(
                "form[name='sForm'] input[type='submit'], input[type='submit'][value*='Buscar'], input[type='submit'][value*='Search']"
            ).first

            with page.expect_navigation(wait_until="domcontentloaded", timeout=settings.TIMEOUT):
                if submit_btn.count() > 0:
                    submit_btn.click()
                else:
                    search_input.press("Enter")

            # Manejar cualquier aviso intermedio
            BrowserManager.handle_disclaimers_and_popups(page)
            page.wait_for_timeout(300)
            html_content = page.content()
            return CRGParser.parse_search_results(html_content, term)
        except Exception as e:
            logger.debug(f"Error buscando término '{term}': {e}")
            return []

    def search(self, query: str, max_results: int = 10) -> List[CRGSearchResult]:
        """
        Realiza una búsqueda silenciosa en el foro de CRG.
        Si la búsqueda exacta no produce resultados (por ejemplo debido a typos),
        aplica descomposición de términos y fuzzy matching para encontrar los cómics correctos.
        """
        clean_query = query.strip()
        logger.info(f"Buscando cómics en CRG para: [bold yellow]'{clean_query}'[/bold yellow]...")

        # 1. Asegurar autenticación
        if not SessionManager.ensure_authenticated(self.browser_mgr):
            logger.error("No se pudo establecer la sesión autenticada en CRG.")
            return []

        page = self.browser_mgr.new_page(use_saved_session=True)
        try:
            # Manejar cualquier aviso inicial si estamos en la portada
            BrowserManager.handle_disclaimers_and_popups(page)

            # 2. Intento 1: Búsqueda directa del término completo
            results = self._execute_forum_search(page, clean_query)

            # 3. Intento 2 (Fallback inteligente para typos):
            if not results:
                words = [w for w in clean_query.split() if len(w) >= 3]
                if len(words) > 1:
                    logger.info(f"Aplicando búsqueda por coincidencia difusa y palabras clave...")
                    sub_queries = []

                    # Pares de palabras consecutivas (ej: 'wonder woman')
                    for i in range(len(words) - 1):
                        sub_queries.append(f"{words[i]} {words[i+1]}")

                    # Palabras individuales relevantes (de mayor a menor longitud)
                    for w in sorted(words, key=len, reverse=True):
                        if w not in sub_queries:
                            sub_queries.append(w)

                    all_candidates: Dict[str, CRGSearchResult] = {}

                    for sub_term in sub_queries:
                        sub_results = self._execute_forum_search(page, sub_term)
                        for res in sub_results:
                            res.match_score = calculate_similarity(clean_query, res.title)
                            if res.topic_url not in all_candidates or res.match_score > all_candidates[res.topic_url].match_score:
                                all_candidates[res.topic_url] = res

                        # Si ya encontramos una coincidencia excelente (>=85%), no seguir buscando
                        if any(c.match_score >= 85.0 for c in all_candidates.values()):
                            break

                    results = sorted(all_candidates.values(), key=lambda r: r.match_score, reverse=True)

            logger.info(f"Se encontraron [green]{len(results)}[/green] resultados para '{clean_query}'.")
            return results[:max_results]

        except Exception as e:
            logger.error(f"Error durante la búsqueda: {e}")
            return []

    def get_best_match_link(self, query: str) -> Optional[str]:
        """
        Devuelve directamente el link del post/tema con mayor coincidencia para la búsqueda.
        """
        results = self.search(query, max_results=1)
        if results:
            best = results[0]
            logger.info(f"Mejor coincidencia: [bold green]{best.title}[/bold green] (Score: {best.match_score}%)")
            return best.topic_url
        logger.warning(f"No se encontró ningún enlace para '{query}'.")
        return None

    def get_post_details(self, topic_url: str) -> Optional[ComicPostDetails]:
        """
        Navega a un tema específico y extrae sus detalles completos (elinks, imágenes, texto),
        incluyendo todas las páginas de respuestas para capturar aportes frescos, tomos nuevos y resubidas.
        """
        logger.info(f"Extrayendo contenido y enlaces frescos de: {topic_url}")
        if not SessionManager.ensure_authenticated(self.browser_mgr):
            return None

        page = self.browser_mgr.new_page(use_saved_session=True)
        try:
            page.goto(topic_url, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
            BrowserManager.handle_disclaimers_and_popups(page)
            html_content = page.content()
            post_details = CRGParser.parse_post_details(html_content, topic_url)

            # Buscar si el hilo tiene más páginas (&st=20, &st=40, etc.)
            pagination_links = []
            page_elements = page.locator("a[href*='showtopic='][href*='st=']").all()
            for p_elem in page_elements:
                try:
                    href = p_elem.get_attribute("href")
                    if href and href not in pagination_links and href != topic_url:
                        pagination_links.append(href)
                except Exception:
                    pass

            # Si hay páginas secundarias con aportes recientes, raspar las páginas adicionales (hasta 4 páginas extra)
            if pagination_links and post_details:
                logger.info(f"Hilo multi-página detectado ({len(pagination_links)} páginas adicionales). Escaneando aportes recientes...")
                for extra_page_url in pagination_links[:4]:
                    try:
                        clean_extra_url = CRGParser.clean_topic_url(extra_page_url)
                        page.goto(clean_extra_url, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                        extra_html = page.content()
                        extra_details = CRGParser.parse_post_details(extra_html, clean_extra_url)
                        if extra_details:
                            # Añadir nuevos elinks no duplicados
                            for elink in extra_details.elinks:
                                if elink not in post_details.elinks:
                                    post_details.elinks.append(elink)
                            for ext in extra_details.external_links:
                                if ext not in post_details.external_links:
                                    post_details.external_links.append(ext)
                    except Exception as e:
                        logger.debug(f"Error escaneando página adicional {extra_page_url}: {e}")

            logger.info(f"Extracción finalizada: {len(post_details.elinks if post_details else [])} enlaces eD2K obtenidos.")
            return post_details
        except Exception as e:
            logger.error(f"Error extrayendo detalles del post: {e}")
            return None

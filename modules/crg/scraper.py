import re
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
        """Ejecuta una búsqueda directa en el formulario sForm del foro con soporte para flood control."""
        try:
            page.goto(settings.SEARCH_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
            BrowserManager.handle_disclaimers_and_popups(page)

            # Detectar si la página inicial de búsqueda muestra flood control
            initial_content = page.content().lower()
            if any(fl in initial_content for fl in ["flood control", "segundos antes de realizar", "esperes"]):
                logger.info("Detectado flood control en CRG. Esperando 10 segundos antes de buscar...")
                page.wait_for_timeout(10000)
                page.goto(settings.SEARCH_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                BrowserManager.handle_disclaimers_and_popups(page)

            search_input = page.locator("form[name='sForm'] input#keywords, input#keywords").first
            
            # Solo si no se encuentra el formulario de búsqueda verificar si se necesita re-login
            if search_input.count() == 0:
                if "act=Login" in page.url or "no tienes permiso" in page.content().lower():
                    logger.warning("Sesión expirada detectada. Reautenticando en CRG...")
                    if SessionManager.login(self.browser_mgr):
                        page.goto(settings.SEARCH_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                        BrowserManager.handle_disclaimers_and_popups(page)
                        search_input = page.locator("form[name='sForm'] input#keywords, input#keywords").first
                    else:
                        return []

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

            # Verificar si la página de resultados fue bloqueada por flood control
            if any(fl in html_content.lower() for fl in ["flood control", "segundos antes de realizar", "esperes"]):
                logger.info("Aviso de espera por flood control recibido. Reintentando tras 10 segundos...")
                page.wait_for_timeout(10000)
                page.goto(settings.SEARCH_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                BrowserManager.handle_disclaimers_and_popups(page)
                search_input = page.locator("form[name='sForm'] input#keywords, input#keywords").first
                if search_input.count() > 0:
                    search_input.fill(term)
                    submit_btn = page.locator("form[name='sForm'] input[type='submit'], input[type='submit'][value*='Buscar']").first
                    with page.expect_navigation(wait_until="domcontentloaded", timeout=settings.TIMEOUT):
                        if submit_btn.count() > 0:
                            submit_btn.click()
                        else:
                            search_input.press("Enter")
                    page.wait_for_timeout(300)
                    html_content = page.content()

            return CRGParser.parse_search_results(html_content, term)
        except Exception as e:
            logger.debug(f"Error buscando término '{term}': {e}")
            return []

    def search(self, query: str, max_results: int = 10) -> List[CRGSearchResult]:
        """
        Realiza una búsqueda silenciosa en el foro de CRG.
        Si la búsqueda exacta no produce resultados (por ejemplo debido a typos o alias como Lobezno/Wolverine),
        aplica expansión con Banco de Búsqueda y fuzzy matching.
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

            # 2. Intento 1: Búsqueda directa del término exacto del usuario
            results = self._execute_forum_search(page, clean_query)

            # 3. Intento 2 (Fallback inteligente con Banco de Búsqueda / Alias solo si no hay resultados):
            if not results:
                try:
                    from modules.search_bank.alias_bank import search_bank
                    expansion = search_bank.expand_query(clean_query)
                    alt_queries = [q for q in expansion.expanded_queries if q.lower() != clean_query.lower()]
                    if alt_queries:
                        logger.info(f"Probando variantes del Banco de Búsqueda: {alt_queries[:2]}...")
                        all_candidates: Dict[str, CRGSearchResult] = {}
                        for alt_query in alt_queries[:2]:
                            page.wait_for_timeout(1000)
                            alt_results = self._execute_forum_search(page, alt_query)
                            for res in alt_results:
                                res.match_score = calculate_similarity(clean_query, res.title)
                                if res.topic_url not in all_candidates or res.match_score > all_candidates[res.topic_url].match_score:
                                    all_candidates[res.topic_url] = res
                            if any(c.match_score >= 85.0 for c in all_candidates.values()):
                                break
                        results = sorted(all_candidates.values(), key=lambda r: r.match_score, reverse=True)
                except Exception as ex:
                    logger.debug(f"Error en expansión de alias CRG: {ex}")

            # 4. Intento 3 (Fallback para typos y descomposición de palabras solo si sigue sin resultados):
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

                    for sub_term in sub_queries[:3]:
                        page.wait_for_timeout(1000)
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
        incluyendo todas las páginas de respuestas del mismo hilo para capturar aportes frescos.
        """
        logger.info(f"Extrayendo contenido y enlaces frescos de: {topic_url}")
        if not SessionManager.ensure_authenticated(self.browser_mgr):
            return None

        topic_match = re.search(r"showtopic=(\d+)", topic_url)
        current_topic_id = topic_match.group(1) if topic_match else None

        page = self.browser_mgr.new_page(use_saved_session=True)
        try:
            page.goto(topic_url, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
            BrowserManager.handle_disclaimers_and_popups(page)
            html_content = page.content()
            post_details = CRGParser.parse_post_details(html_content, topic_url)

            # Buscar si el hilo tiene más páginas del MISMO topic_id (&st=30, &st=60, etc.)
            pagination_st_offsets = set()
            if current_topic_id:
                # Buscar enlaces en la barra de paginación del foro (.pagelink, .pagelinklast, .pagelinks)
                page_elements = page.locator(".pagelink a, .pagelinklast a, .pagelinks a, div.pagination a, a[href*='showtopic=" + current_topic_id + "&']").all()
                for p_elem in page_elements:
                    try:
                        href = p_elem.get_attribute("href") or ""
                        st_match = re.search(rf"showtopic={current_topic_id}&(?:amp;)?st=(\d+)", href)
                        if st_match:
                            st_val = int(st_match.group(1))
                            if st_val > 0:
                                pagination_st_offsets.add(st_val)
                    except Exception:
                        pass

            # Si hay páginas secundarias del mismo hilo, rasparlas en orden
            if pagination_st_offsets and post_details and current_topic_id:
                sorted_offsets = sorted(pagination_st_offsets)[:6]
                logger.info(f"Hilo multi-página detectado ({len(sorted_offsets)} páginas adicionales del tema {current_topic_id}). Escaneando aportes...")
                
                # Conjunto de hashes existentes para no duplicar
                seen_hashes = set()
                for elink in post_details.elinks:
                    h_m = re.search(r"ed2k://\|file\|[^|]+\|\d+\|([a-fA-F0-9]{32})", elink)
                    if h_m:
                        seen_hashes.add(h_m.group(1).upper())

                for st_val in sorted_offsets:
                    try:
                        extra_page_url = f"http://lamansion-crg.net/forum/index.php?showtopic={current_topic_id}&st={st_val}"
                        page.goto(extra_page_url, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                        extra_html = page.content()
                        extra_details = CRGParser.parse_post_details(extra_html, extra_page_url)
                        if extra_details:
                            for elink in extra_details.elinks:
                                h_m = re.search(r"ed2k://\|file\|[^|]+\|\d+\|([a-fA-F0-9]{32})", elink)
                                if h_m:
                                    fhash = h_m.group(1).upper()
                                    if fhash not in seen_hashes:
                                        seen_hashes.add(fhash)
                                        post_details.elinks.append(elink)
                                else:
                                    if elink not in post_details.elinks:
                                        post_details.elinks.append(elink)

                            for ext in extra_details.external_links:
                                if ext not in post_details.external_links:
                                    post_details.external_links.append(ext)
                    except Exception as e:
                        logger.debug(f"Error escaneando página st={st_val} del tema {current_topic_id}: {e}")

            logger.info(f"Extracción finalizada: {len(post_details.elinks if post_details else [])} enlaces eD2K obtenidos.")
            return post_details
        except Exception as e:
            logger.error(f"Error extrayendo detalles del post: {e}")
            return None

from typing import List, Optional, Dict, Any
from playwright.sync_api import Page
from config.settings import settings
from core.browser import BrowserManager
from modules.discord.models import DiscordMessageResult, DiscordSearchResult, ComicIssueExtraction
from modules.discord.parser import discord_parser
from modules.discord.session import DiscordSessionManager
from utils.logger import logger
from utils.text_matcher import calculate_similarity

class DiscordScraper:
    """
    Scraper y buscador silencioso para el servidor de Discord 'Marvel Todo Comics'
    utilizando Microsoft Edge y Playwright.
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

    def _select_server(self, page: Page, server_name: str) -> bool:
        """
        Localiza y hace clic en el servidor de cómics o navega directamente por su ID.
        """
        try:
            # 1. Si hay un ID de servidor configurado (ej: 977358920702119997), navegar directo
            server_id = settings.DISCORD_SERVER_ID or "977358920702119997"
            if server_id:
                server_url = f"https://discord.com/channels/{server_id}"
                logger.debug(f"Navegando directamente al servidor de Discord: {server_url}")
                page.goto(server_url, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                page.wait_for_timeout(1500)
                return True

            # 2. Buscar por texto o aria-label en la barra de gremios
            guild_buttons = page.locator("div[data-list-id='guildsnav'] [role='treeitem'], a[data-list-item-id*='guildsnav']").all()
            for btn in guild_buttons:
                try:
                    aria = btn.get_attribute("aria-label") or ""
                    txt = btn.inner_text() or ""
                    if server_name.lower() in aria.lower() or server_name.lower() in txt.lower() or "todo comics" in txt.lower():
                        btn.click()
                        page.wait_for_timeout(1000)
                        return True
                except Exception:
                    pass

            logger.warning(f"No se encontró el servidor '{server_name}' en la barra de Discord.")
            return False
        except Exception as e:
            logger.debug(f"Error seleccionando servidor: {e}")
            return False

    def search_comic_in_server(
        self,
        query: str,
        server_name: Optional[str] = None
    ) -> DiscordSearchResult:
        """
        Realiza una búsqueda global dentro del servidor de Discord de cómics
        y extrae el post más relevante con el desglose de tomos/issues.
        """
        clean_query = query.strip()
        target_server = server_name or settings.DISCORD_SERVER_NAME
        logger.info(f"Buscando en Discord ({target_server}) para: [bold cyan]'{clean_query}'[/bold cyan]...")

        # 1. Asegurar sesión activa
        if not DiscordSessionManager.ensure_authenticated(self.browser_mgr):
            logger.error("No se pudo iniciar sesión en Discord.")
            return DiscordSearchResult(
                query=clean_query,
                server_name=target_server,
                found=False,
                issue_info=ComicIssueExtraction(notes="No autenticado en Discord")
            )

        page = self.browser_mgr.new_page(use_saved_session=True)
        try:
            # 2. Navegar directamente al servidor de cómics
            server_id = settings.DISCORD_SERVER_ID or "977358920702119997"
            server_url = f"https://discord.com/channels/{server_id}"
            logger.info(f"Conectando a {target_server} ({server_url})...")
            page.goto(server_url, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
            page.wait_for_timeout(3000)

            # Si no cargó directo, intentar selección por interfaz
            if server_id not in page.url:
                self._select_server(page, target_server)

            # 3. Abrir la barra de búsqueda del servidor
            search_box = page.locator("div[class*='searchBar'] input, input[aria-label*='Buscar'], input[aria-label*='Search'], div[class*='searchBar']").first
            if search_box.count() > 0 and search_box.is_visible():
                search_box.click()
                page.wait_for_timeout(300)
            else:
                page.keyboard.press("Control+f")
                page.wait_for_timeout(500)

            page.keyboard.type(clean_query)
            page.keyboard.press("Enter")

            # Esperar panel de resultados de búsqueda
            page.wait_for_timeout(4000)

            # 4. Extraer mensajes coincidentes
            matched_messages: List[DiscordMessageResult] = []
            
            # Buscar elementos de resultados
            result_items = page.locator(
                "li[class*='searchResult'], div[class*='searchResult'], div[id*='chat-messages']"
            ).all()

            for item in result_items[:30]:
                try:
                    text_content = item.inner_text().strip()
                    if not text_content:
                        continue

                    # Ignorar mensajes de bienvenida del servidor
                    if "Welcome to" in text_content and "beginning of this server" in text_content:
                        continue

                    # Extraer canal y autor si están presentes
                    channel_elem = item.locator("span[class*='channelName'], div[class*='channelName']").first
                    channel_name = channel_elem.inner_text() if channel_elem.count() > 0 else ""

                    author_elem = item.locator("span[class*='username'], div[class*='username']").first
                    author_name = author_elem.inner_text() if author_elem.count() > 0 else ""

                    # Si el autor no se extrajo por selector, buscarlo en el texto
                    if not author_name and "the one above all" in text_content.lower():
                        author_name = "The One Above All"

                    # Calcular score base de coincidencia de título
                    base_score = calculate_similarity(clean_query, text_content)
                    
                    # Analizar tomos en este mensaje
                    extracted = discord_parser.extract_issue_info(text_content)

                    # Bonificaciones de Relevancia:
                    # 1. Mensaje de Bot Oficial 'The One Above All'
                    if "the one above all" in text_content.lower() or "the one above all" in author_name.lower():
                        base_score += 200.0

                    # 2. Mensaje tipo 'POST ACTUALIZADO' o 'Se ha actualizado el post'
                    if "post actualizado" in text_content.lower() or "actualizado el post" in text_content.lower():
                        base_score += 250.0

                    # 3. Canal de actualizaciones o cómics
                    if any(k in channel_name.lower() for k in ["update", "comic", "dc", "marvel"]):
                        base_score += 50.0

                    # 4. Bonificación si contiene números de cómic detectados
                    if extracted.total_count > 0:
                        base_score += 50.0

                    final_score = base_score

                    msg_res = DiscordMessageResult(
                        content=text_content,
                        channel_name=channel_name or "Comics Update",
                        author=author_name or "Desconocido",
                        match_score=final_score
                    )
                    matched_messages.append(msg_res)
                except Exception as ex:
                    logger.debug(f"Error procesando resultado de mensaje: {ex}")

            # Ordenar por relevancia (posts oficiales de The One Above All y POST ACTUALIZADO tendrán la máxima prioridad)
            matched_messages.sort(key=lambda m: m.match_score, reverse=True)

            if matched_messages:
                best_msg = matched_messages[0]
                # Extraer tomos del mejor mensaje
                issue_info = discord_parser.extract_issue_info(best_msg.content)
                logger.info(
                    f"Mejor post encontrado en Discord: [green]{issue_info.total_count} tomos detectados[/green] "
                    f"(Score: {best_msg.match_score:.1f}%)"
                )
                return DiscordSearchResult(
                    query=clean_query,
                    server_name=target_server,
                    best_message=best_msg,
                    all_matches=matched_messages,
                    issue_info=issue_info,
                    found=True
                )
            else:
                logger.warning(f"No se encontraron mensajes para '{clean_query}' en el servidor '{target_server}'.")
                return DiscordSearchResult(
                    query=clean_query,
                    server_name=target_server,
                    found=False,
                    issue_info=ComicIssueExtraction(notes="Sin resultados en Discord")
                )

        except Exception as e:
            logger.error(f"Error durante la búsqueda en Discord: {e}")
            return DiscordSearchResult(
                query=clean_query,
                server_name=target_server,
                found=False,
                issue_info=ComicIssueExtraction(notes=f"Error: {e}")
            )
        finally:
            page.close()

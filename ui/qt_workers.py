import time
import urllib.request
from typing import Dict, Any, List, Optional
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QPixmap, QImage

from modules.crg.scraper import CRGScraper
from modules.discord.scraper import DiscordScraper
from modules.discord.session import DiscordSessionManager
from modules.comparator.comparator import comparator
from modules.emule.manager import emule_manager
from config.settings import settings
from utils.logger import logger

class CRGSearchWorker(QThread):
    """Hilo secundario para buscar cómics y extraer tomos sin congelar la interfaz."""
    search_finished = pyqtSignal(dict)
    search_error = pyqtSignal(str)
    status_message = pyqtSignal(str)

    def __init__(self, query: str, origin_count: Optional[int] = None, use_discord: bool = True):
        super().__init__()
        self.query = query.strip()
        self.origin_count = origin_count
        self.use_discord = use_discord

    def run(self):
        try:
            origin_count = self.origin_count
            discord_result = None

            # Si se solicita consultar Discord o no hay conteo previo
            if self.use_discord and (origin_count is None or origin_count == 0):
                if DiscordSessionManager.is_session_saved() or settings.DISCORD_EMAIL:
                    self.status_message.emit(f"Consultando post en Discord ({settings.DISCORD_SERVER_NAME})...")
                    try:
                        with DiscordScraper() as d_scraper:
                            discord_result = d_scraper.search_comic_in_server(self.query)
                            if discord_result.found and discord_result.issue_info.total_count > 0:
                                origin_count = discord_result.issue_info.total_count
                    except Exception as ex:
                        logger.debug(f"Nota en consulta Discord Qt: {ex}")
                else:
                    logger.info("Consulta a Discord omitida: no hay sesión activa guardada.")

            self.status_message.emit(f"Buscando '{self.query}' en La Mansión del CRG...")
            with CRGScraper() as scraper:
                search_results = scraper.search(self.query, max_results=5)
                
                if not search_results:
                    self.search_error.emit(f"No se encontraron resultados para '{self.query}'.")
                    return

                best_match = search_results[0]
                self.status_message.emit(f"Extrayendo tomos de '{best_match.title}'...")
                
                post = scraper.get_post_details(best_match.topic_url)
                if not post:
                    self.search_error.emit("No se pudieron extraer los detalles del post.")
                    return

                self.status_message.emit("Cotejando tomos...")
                if discord_result and discord_result.found:
                    comparison = comparator.compare_with_discord(
                        comic_title=post.title,
                        crg_raw_links=post.elinks,
                        discord_search_result=discord_result
                    )
                else:
                    comparison = comparator.compare(
                        comic_title=post.title,
                        crg_raw_links=post.elinks,
                        origin_count_override=origin_count if origin_count is not None else 0,
                        origin_source=f"Discord ({settings.DISCORD_SERVER_NAME})"
                    )

                result_data = {
                    "success": True,
                    "post": post.model_dump(),
                    "comparison": comparison.model_dump(),
                    "all_results": [r.model_dump() for r in search_results],
                    "discord_found": discord_result.found if discord_result else False
                }
                self.search_finished.emit(result_data)
        except Exception as e:
            logger.error(f"Error en búsqueda Qt: {e}")
            self.search_error.emit(str(e))

class ImageLoaderWorker(QThread):
    """Hilo secundario para descargar y procesar la portada del cómic."""
    image_loaded = pyqtSignal(QPixmap)

    def __init__(self, image_url: str):
        super().__init__()
        self.image_url = image_url

    def run(self):
        if not self.image_url:
            return
        try:
            req = urllib.request.Request(
                self.image_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            )
            with urllib.request.urlopen(req, timeout=8) as response:
                data = response.read()
                image = QImage()
                if image.loadFromData(data):
                    pixmap = QPixmap.fromImage(image)
                    self.image_loaded.emit(pixmap)
        except Exception as e:
            logger.error(f"Error cargando imagen Qt: {e}")

class DownloadMonitorWorker(QThread):
    """Hilo secundario que monitoriza las descargas activas y completadas de eMule."""
    status_updated = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self._running = True

    def run(self):
        while self._running:
            try:
                status_data = emule_manager.get_downloads_status()
                self.status_updated.emit(status_data)
            except Exception as e:
                logger.error(f"Error en monitor Qt: {e}")
            time.sleep(2.0)

    def stop(self):
        self._running = False
        self.wait()

import os
from typing import Optional
from playwright.sync_api import sync_playwright, BrowserContext, Page, Playwright
from config.settings import settings
from utils.logger import logger

class BrowserManager:
    """
    Gestor del ciclo de vida del navegador Microsoft Edge en modo silencioso (Headless),
    utilizando perfil persistente con huella de hardware del sistema y manejador automático
    de avisos legales, cookies y pantallas de bienvenida.
    """
    def __init__(self, headless: Optional[bool] = None, channel: Optional[str] = None):
        self.headless: bool = settings.HEADLESS if headless is None else headless
        self.channel: str = channel or settings.BROWSER_CHANNEL
        self._playwright: Optional[Playwright] = None
        self._context: Optional[BrowserContext] = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def start(self) -> "BrowserManager":
        """Inicia Playwright y crea el contexto persistente de Microsoft Edge."""
        if not self._playwright:
            self._playwright = sync_playwright().start()

        if not self._context:
            profile_dir = str(settings.EDGE_PROFILE_DIR)
            args = [
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--disable-infobars",
            ]

            # Intentar lanzar con canal de Microsoft Edge instalado en el sistema
            try:
                self._context = self._playwright.chromium.launch_persistent_context(
                    user_data_dir=profile_dir,
                    channel=self.channel if self.channel else None,
                    headless=self.headless,
                    user_agent=settings.USER_AGENT,
                    viewport={"width": 1366, "height": 768},
                    locale="es-ES",
                    timezone_id="Europe/Madrid",
                    args=args,
                )
                logger.debug(f"Navegador {self.channel or 'Chromium'} iniciado con perfil persistente en {profile_dir}")
            except Exception as e:
                logger.warning(f"No se pudo iniciar con channel='{self.channel}': {e}. Usando Chromium por defecto...")
                self._context = self._playwright.chromium.launch_persistent_context(
                    user_data_dir=profile_dir,
                    headless=self.headless,
                    user_agent=settings.USER_AGENT,
                    viewport={"width": 1366, "height": 768},
                    locale="es-ES",
                    timezone_id="Europe/Madrid",
                    args=args,
                )

            self._context.set_default_timeout(settings.TIMEOUT)

            # Cargar cookies adicionales de session.json si existen
            if settings.SESSION_FILE.exists():
                try:
                    import json
                    with open(settings.SESSION_FILE, "r", encoding="utf-8") as f:
                        session_data = json.load(f)
                        if "cookies" in session_data:
                            self._context.add_cookies(session_data["cookies"])
                except Exception as ex:
                    logger.debug(f"Nota cargando cookies de session.json: {ex}")

        return self

    def new_page(self, use_saved_session: bool = True) -> Page:
        """Obtiene una página lista para navegar con evasión de detección inyectada."""
        if not self._context:
            self.start()

        # En contextos persistentes suele haber ya una pestaña inicial creada
        if self._context.pages:
            page = self._context.pages[0]
        else:
            page = self._context.new_page()

        # Evasión de detección y camuflaje de Edge
        page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.chrome = { runtime: {} };
        """)
        return page

    def save_storage_state(self, path: Optional[str] = None):
        """Guarda el estado de sesión actual en el archivo session.json."""
        if self._context:
            target_path = path or str(settings.SESSION_FILE)
            self._context.storage_state(path=target_path)
            logger.debug(f"Estado de almacenamiento guardado en: {target_path}")

    @staticmethod
    def handle_disclaimers_and_popups(page: Page) -> bool:
        """
        Detecta y hace clic automáticamente en avisos legales, pantallas de entrada,
        banners de cookies o botones de confirmación ('Acepto, quiero entrar', 'Aceptar', etc.).
        """
        try:
            # 1. Pantalla de Aviso Legal / Entrada de La Mansión del CRG ('Acepto, quiero entrar')
            entry_button = page.locator(
                "a:has-text('Acepto'), a:has-text('quiero entrar'), "
                "button:has-text('Acepto'), input[value*='Acepto'], "
                "a[href*='forum'] font:has-text('Acepto')"
            ).first

            if entry_button.count() > 0 and entry_button.is_visible():
                logger.info("Detectado aviso legal / botón 'Acepto, quiero entrar'. Haciendo clic automático...")
                with page.expect_navigation(timeout=10000):
                    entry_button.click()
                page.wait_for_load_state("domcontentloaded")
                return True

            # 2. Banners de Cookies o botones genéricos de consentimiento
            cookie_btn = page.locator(
                "button:has-text('Aceptar'), a:has-text('Aceptar cookies'), "
                "button:has-text('Accept All'), button:has-text('I agree')"
            ).first

            if cookie_btn.count() > 0 and cookie_btn.is_visible():
                logger.debug("Detectado banner de cookies. Haciendo clic...")
                cookie_btn.click()
                return True

        except Exception as e:
            logger.debug(f"handle_disclaimers_and_popups: {e}")

        return False

    def close(self):
        """Cierra el contexto y detiene Playwright."""
        try:
            if self._context:
                self._context.close()
                self._context = None
            if self._playwright:
                self._playwright.stop()
                self._playwright = None
        except Exception as e:
            logger.debug(f"Error al cerrar navegador: {e}")

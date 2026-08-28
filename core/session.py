from typing import Optional
from playwright.sync_api import Page
from config.settings import settings
from core.browser import BrowserManager
from utils.logger import logger

class SessionManager:
    """
    Gestor de autenticación y sesiones para La Mansión del CRG.
    """
    @staticmethod
    def is_authenticated(page: Page) -> bool:
        """
        Verifica si la sesión actual en el foro está autenticada.
        """
        try:
            content = page.content().lower()
            # En IPB en español de CRG: 'Identificado como: Usuario ( Salir )' o 'act=UserCP' o 'act=Login&CODE=03'
            if (
                "identificado como:" in content or
                "salir )" in content or
                "act=login&code=03" in content or
                "act=usercp" in content or
                "desconectarse" in content or
                "cerrar sesi" in content
            ):
                return True
            
            # Verificar si existe el formulario de login visible con inputs de UserName y PassWord
            login_form = page.locator("form[action*='act=Login']")
            if login_form.count() > 0:
                has_user_input = page.locator("input[name='UserName']").count() > 0
                has_pass_input = page.locator("input[name='PassWord']").count() > 0
                if has_user_input and has_pass_input:
                    user_links = page.locator("a[href*='showuser=']").count()
                    return user_links > 0
            
            # Si no hay formulario de login y podemos acceder a act=Search sin error de permiso
            return "no tienes permiso para utilizar esta caracter" not in content
        except Exception as e:
            logger.debug(f"Error verificando autenticación: {e}")
            return False

    @staticmethod
    def login(
        browser_mgr: BrowserManager,
        username: Optional[str] = None,
        password: Optional[str] = None
    ) -> bool:
        """
        Realiza el inicio de sesión silencioso en el foro y persiste el storage_state.
        """
        user = username or settings.CRG_USERNAME
        pwd = password or settings.CRG_PASSWORD

        if not user or not pwd:
            logger.error(
                "[bold red]Credenciales no configuradas.[/bold red] "
                "Define CRG_USERNAME y CRG_PASSWORD en tu archivo .env o proporciónalas en el comando."
            )
            return False

        logger.info(f"Iniciando sesión silenciosa en CRG como [cyan]{user}[/cyan]...")
        page = browser_mgr.new_page(use_saved_session=True)

        try:
            # Navegar a la página principal del foro
            page.goto(settings.FORUM_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
            BrowserManager.handle_disclaimers_and_popups(page)

            # Comprobar si ya existe una sesión activa y válida
            if SessionManager.is_authenticated(page):
                logger.info("[bold green][OK] Sesión en La Mansión del CRG verificada y activa.[/bold green]")
                browser_mgr.save_storage_state()
                return True
            
            # Localizar formulario de login en portada o página de login
            user_input = page.locator("input[name='UserName']").first
            pass_input = page.locator("input[name='PassWord']").first
            
            if user_input.count() == 0 or pass_input.count() == 0:
                # Navegar a la página de login directa
                page.goto(settings.LOGIN_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                BrowserManager.handle_disclaimers_and_popups(page)
                user_input = page.locator("input[name='UserName']").first
                pass_input = page.locator("input[name='PassWord']").first

            if user_input.count() > 0 and pass_input.count() > 0:
                user_input.fill(user)
                pass_input.fill(pwd)
                
                # Marcar cookie permanente si existe la casilla
                cookie_box = page.locator("input[name='CookieDate']")
                if cookie_box.count() > 0 and cookie_box.get_attribute("type") == "checkbox":
                    cookie_box.check()

                # Enviar formulario de login
                login_btn = page.locator("form[action*='act=Login'] input[type='image'], form[action*='act=Login'] input[type='submit']").first
                if login_btn.count() > 0:
                    with page.expect_navigation(timeout=settings.TIMEOUT):
                        login_btn.click()
                else:
                    with page.expect_navigation(timeout=settings.TIMEOUT):
                        pass_input.press("Enter")

                page.wait_for_load_state("domcontentloaded")
                BrowserManager.handle_disclaimers_and_popups(page)

                # Comprobar si hubo error de contraseña o usuario
                content = page.content()
                if "nombre de usuario o contrasea incorrecta" in content.lower() or ("contrase" in content.lower() and "incorrect" in content.lower()):
                    logger.error("[bold red]Fallo de autenticación:[/bold red] Usuario o contraseña incorrectos.")
                    return False

                # Guardar sesión en disco
                browser_mgr.save_storage_state()
                logger.info("[bold green][OK] Sesión iniciada con éxito y guardada en disco.[/bold green]")
                return True
            else:
                # Comprobación final si ya quedó autenticado tras navegar
                if SessionManager.is_authenticated(page):
                    browser_mgr.save_storage_state()
                    logger.info("[bold green][OK] Sesión activa detectada en CRG.[/bold green]")
                    return True

                logger.error("No se pudo localizar el formulario de inicio de sesión en el foro.")
                return False

        except Exception as e:
            logger.error(f"Error durante el inicio de sesión: {e}")
            return False
        finally:
            page.close()

    @staticmethod
    def ensure_authenticated(browser_mgr: BrowserManager) -> bool:
        """
        Garantiza que exista una sesión válida. Si no, intenta loguearse.
        """
        # Si existe archivo de sesión, verificamos navegando a act=Search
        if settings.SESSION_FILE.exists():
            page = browser_mgr.new_page(use_saved_session=True)
            try:
                page.goto(settings.SEARCH_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                if SessionManager.is_authenticated(page):
                    logger.debug("Sesión existente válida.")
                    return True
                else:
                    logger.warning("La sesión previa ha expirado o no es válida. Reautenticando...")
            except Exception as e:
                logger.debug(f"Error comprobando sesión previa: {e}")
            finally:
                page.close()

        # Si no hay sesión o expiró, intentamos hacer login
        return SessionManager.login(browser_mgr)

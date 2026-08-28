import json
from typing import Optional
from playwright.sync_api import Page
from config.settings import settings
from core.browser import BrowserManager
from utils.logger import logger

class DiscordSessionManager:
    """
    Gestor de autenticación y sesiones para Discord Web (Marvel Todo Comics).
    """

    @staticmethod
    def is_authenticated(page: Page) -> bool:
        """
        Verifica si la sesión actual en Discord Web está activa y autenticada.
        """
        try:
            url = page.url
            if "/channels/" in url or "/app" in url or "/guild-discovery" in url:
                # Verificar presencia de la barra lateral de servidores o perfil de usuario
                if page.locator("nav[aria-label*='Servidores'], nav[aria-label*='Servers'], div[data-list-id='guildsnav']").count() > 0:
                    return True
                if page.locator("button[aria-label*='Ajustes de usuario'], button[aria-label*='User Settings']").count() > 0:
                    return True

            # Si estamos en la pantalla de login (/login), no está autenticado
            if "/login" in url:
                return False

            # Verificación alternativa por selector
            return page.locator("div[class*='guilds-']").count() > 0 or page.locator("nav[class*='guilds-']").count() > 0
        except Exception as e:
            logger.debug(f"Error verificando sesión de Discord: {e}")
            return False

    @staticmethod
    def login(
        browser_mgr: BrowserManager,
        email: Optional[str] = None,
        password: Optional[str] = None
    ) -> bool:
        """
        Inicia sesión en Discord Web y guarda la sesión en storage/discord_session.json.
        """
        user_email = email or settings.DISCORD_EMAIL
        user_pwd = password or settings.DISCORD_PASSWORD

        if not user_email or not user_pwd:
            logger.error(
                "[bold red]Credenciales de Discord no configuradas.[/bold red] "
                "Define DISCORD_EMAIL y DISCORD_PASSWORD en .env o pásalas como argumento."
            )
            return False

        logger.info(f"Abriendo Discord Web para [cyan]{user_email}[/cyan]...")
        page = browser_mgr.new_page(use_saved_session=False)

        try:
            page.goto(settings.DISCORD_LOGIN_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
            
            logger.info("Esperando que cargue la interfaz de Discord...")
            # Esperar a que React renderice los inputs o detecte sesión activa
            try:
                page.wait_for_selector(
                    "input[name='email'], input[name='login'], input[type='email'], div[data-list-id='guildsnav']",
                    timeout=25000
                )
            except Exception as ex:
                logger.debug(f"Nota en espera de selector inicial: {ex}")

            # Si ya estaba logueado
            if DiscordSessionManager.is_authenticated(page):
                logger.info("[bold green][OK] Sesión de Discord ya activa en el navegador.[/bold green]")
                browser_mgr.save_storage_state(str(settings.DISCORD_SESSION_FILE))
                return True

            # Detectar campos de email y password
            email_input = page.locator("input[name='email'], input[name='login'], input[type='email'], input[autocomplete='username']").first
            pass_input = page.locator("input[name='password'], input[type='password']").first

            if email_input.count() > 0 and pass_input.count() > 0:
                logger.info("Completando credenciales...")
                email_input.fill(user_email)
                page.wait_for_timeout(300)
                pass_input.fill(user_pwd)
                page.wait_for_timeout(300)

                login_btn = page.locator("button[type='submit'], button:has-text('Iniciar sesión'), button:has-text('Log In')").first
                if login_btn.count() > 0:
                    login_btn.click()
                else:
                    pass_input.press("Enter")

                logger.info("Procesando inicio de sesión (esperando verificación o canales)...")

                # Esperar navegación al app de canales, pantalla de 2FA o Captcha
                try:
                    page.wait_for_url("**/channels/**", timeout=8000)
                except Exception:
                    page.wait_for_timeout(3000)

                # Comprobar si Discord solicita 2FA (Código de 6 dígitos o confirmación móvil) o Captcha
                if not DiscordSessionManager.is_authenticated(page):
                    content = page.content().lower()
                    two_factor_input = page.locator(
                        "input[placeholder*='6'], input[autocomplete='one-time-code'], "
                        "input[name='code'], input[maxlength='6'], input[maxlength='7']"
                    ).first

                    is_2fa = (two_factor_input.count() > 0 and two_factor_input.is_visible()) or ("autenticaci" in content and "pasos" in content)
                    is_mobile_prompt = "comprueba tu tel" in content or "check your phone" in content or "dispositivo" in content
                    is_captcha = "captcha" in content or "hcaptcha" in content or "cloudflare" in content

                    if is_2fa or is_mobile_prompt or is_captcha:
                        if is_2fa:
                            logger.info("[bold yellow]🔐 Solicitud de 2FA detectada.[/bold yellow]")
                            logger.info("[bold yellow]👉 Por favor, escribe tu código 2FA de 6 dígitos en la ventana abierta de Discord.[/bold yellow]")
                        elif is_mobile_prompt:
                            logger.info("[bold cyan]📱 Discord envió una solicitud a tu móvil. Por favor, acéptala en tu app de Discord...[/bold cyan]")
                        elif is_captcha:
                            logger.warning("[bold yellow]🛡️ Verificación / Captcha detectado. Por favor, resuélvelo en la ventana abierta...[/bold yellow]")

                        logger.info("[cyan]Esperando a que se complete el inicio de sesión en la ventana (hasta 90 segundos)...[/cyan]")
                        try:
                            page.wait_for_url("**/channels/**", timeout=90000)
                        except Exception:
                            page.wait_for_timeout(3000)

                if DiscordSessionManager.is_authenticated(page):
                    # Guardar sesión en disco permanentemente
                    browser_mgr.save_storage_state(str(settings.DISCORD_SESSION_FILE))
                    logger.info("[bold green][OK] ¡Inicio de sesión exitoso! Sesión de Discord guardada permanentemente en disco.[/bold green]")
                    return True
                else:
                    # Comprobar si hay mensaje de error
                    content = page.content().lower()
                    if "el correo electrónico o la contraseña no son correctos" in content or "login or password" in content:
                        logger.error("[bold red]Fallo de login en Discord:[/bold red] Correo o contraseña incorrectos.")
                    elif "código de autenticación no válido" in content or "invalid two-factor" in content or "incorrect" in content:
                        logger.error("[bold red]Código 2FA incorrecto.[/bold red]")
                    else:
                        logger.error("No se pudo confirmar el inicio de sesión en Discord. Revisa la ventana del navegador.")
                    return False
            else:
                # Si no aparecieron inputs, verificar si ya está dentro
                if DiscordSessionManager.is_authenticated(page):
                    browser_mgr.save_storage_state(str(settings.DISCORD_SESSION_FILE))
                    logger.info("[bold green][OK] Sesión de Discord activa.[/bold green]")
                    return True

                logger.error("No se pudo cargar el formulario de inicio de sesión de Discord a tiempo. Verifica tu conexión.")
                return False

        except Exception as e:
            logger.error(f"Error durante el login de Discord: {e}")
            return False
        finally:
            page.close()

    @staticmethod
    def is_session_saved() -> bool:
        """Verifica si existe un archivo de sesión guardado."""
        return settings.DISCORD_SESSION_FILE.exists() and settings.DISCORD_SESSION_FILE.stat().st_size > 10

    @staticmethod
    def ensure_authenticated(browser_mgr: BrowserManager) -> bool:
        """
        Garantiza que exista una sesión válida de Discord.
        """
        if DiscordSessionManager.is_session_saved():
            page = browser_mgr.new_page(use_saved_session=True)
            try:
                # Inyectar cookies guardadas si están disponibles
                try:
                    with open(settings.DISCORD_SESSION_FILE, "r", encoding="utf-8") as f:
                        session_data = json.load(f)
                        if "cookies" in session_data and browser_mgr._context:
                            browser_mgr._context.add_cookies(session_data["cookies"])
                except Exception:
                    pass

                page.goto(settings.DISCORD_APP_URL, wait_until="domcontentloaded", timeout=settings.TIMEOUT)
                page.wait_for_timeout(1500)
                if DiscordSessionManager.is_authenticated(page):
                    logger.debug("Sesión previa de Discord válida.")
                    return True
                else:
                    logger.warning("La sesión previa de Discord expiró. Reautenticando...")
            except Exception as e:
                logger.debug(f"Error comprobando sesión de Discord: {e}")
            finally:
                page.close()

        return DiscordSessionManager.login(browser_mgr)


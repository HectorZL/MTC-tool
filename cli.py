import sys
import json
import argparse
import getpass
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint
from utils.logger import console, logger
from config.settings import settings
from core.browser import BrowserManager
from core.session import SessionManager
from modules.crg.scraper import CRGScraper
from modules.discord.session import DiscordSessionManager
from modules.discord.scraper import DiscordScraper
from modules.comparator.comparator import comparator
from modules.emule.manager import emule_manager
from modules.emule.installer import emule_installer

def handle_login(args):
    """Maneja el inicio de sesión y guardado de sesión."""
    username = args.user or input("Usuario de CRG: ").strip()
    password = args.password or getpass.getpass("Contraseña de CRG: ").strip()

    if not username or not password:
        console.print("[bold red]El usuario y la contraseña no pueden estar vacíos.[/bold red]")
        return

    with BrowserManager(headless=settings.HEADLESS) as browser_mgr:
        success = SessionManager.login(browser_mgr, username=username, password=password)
        if success:
            console.print("[bold green]¡Inicio de sesión exitoso y sesión guardada![/bold green]")
        else:
            console.print("[bold red]No se pudo iniciar sesión. Verifica tus credenciales.[/bold red]")

def handle_discord_login(args):
    """Maneja el inicio de sesión en Discord Web y guarda la sesión persistente."""
    # 1. Si ya existe archivo de sesión guardado, comprobar validez primero
    if DiscordSessionManager.is_session_saved():
        console.print("[bold cyan]Comprobando sesión previa de Discord...[/bold cyan]")
        with BrowserManager(headless=True) as browser_mgr:
            if DiscordSessionManager.ensure_authenticated(browser_mgr):
                console.print("[bold green]¡Ya tienes una sesión activa y válida en Discord![/bold green]")
                return

    # 2. Obtener credenciales desde argumentos, .env o por terminal ANTES de abrir el navegador
    email = args.email or settings.DISCORD_EMAIL
    if not email:
        email = input("Correo de Discord: ").strip()

    password = args.password or settings.DISCORD_PASSWORD
    if not password:
        password = getpass.getpass("Contraseña de Discord: ").strip()

    if not email or not password:
        console.print("[bold red]El correo y la contraseña de Discord no pueden estar vacíos.[/bold red]")
        return

    # 3. Abrir navegador interactivo y navegar inmediatamente a Discord Login
    console.print(f"[bold cyan]Abriendo navegador para iniciar sesión como {email}...[/bold cyan]")
    with BrowserManager(headless=args.headless) as browser_mgr:
        success = DiscordSessionManager.login(browser_mgr, email=email, password=password)
        if success:
            console.print("[bold green]¡Inicio de sesión en Discord exitoso y guardado en disco![/bold green]")
        else:
            console.print("[bold red]No se pudo completar el login en Discord. Revisa la ventana del navegador.[/bold red]")


def handle_discord_search(args):
    """Busca un cómic directamente en el servidor de Discord Marvel Todo Comics."""
    query = " ".join(args.query).strip()
    if not query:
        console.print("[bold red]Debes ingresar un término de búsqueda.[/bold red]")
        return

    if not DiscordSessionManager.is_session_saved() and not settings.DISCORD_EMAIL:
        console.print(Panel(
            "[bold red]❌ Error de Sesión en Discord[/bold red]\n\n"
            "No tienes una sesión activa guardada de Discord.\n"
            "Ejecuta: [bold cyan]python cli.py discord-login[/bold cyan] para iniciar sesión con tu cuenta y 2FA.",
            title="Autenticación Requerida",
            border_style="red"
        ))
        return

    with DiscordScraper() as scraper:
        res = scraper.search_comic_in_server(query, server_name=args.server)
        if args.json:
            print(json.dumps(res.model_dump(), indent=2, ensure_ascii=False))
            return

        if not res.found or not res.best_message:
            console.print(Panel(f"No se encontraron mensajes para '[yellow]{query}[/yellow]' en '{res.server_name}'", title="Búsqueda Discord", style="red"))
            return

        console.print(Panel(
            f"[bold cyan]Servidor:[/bold cyan] {res.server_name}\n"
            f"[bold]Canal:[/bold] {res.best_message.channel_name or 'General'}\n"
            f"[bold]Autor:[/bold] {res.best_message.author or '-'}\n"
            f"[bold green]Tomos/Issues Detectados:[/bold green] [bold yellow]{res.issue_info.total_count}[/bold yellow] tomos\n"
            f"[bold]Números encontrados:[/bold] {res.issue_info.issues_found or '-'}\n"
            f"[bold]Relevancia:[/bold] {res.best_message.match_score:.1f}%\n\n"
            f"[bold]Snippet del Post:[/bold]\n{res.best_message.content[:300]}...",
            title="Post Encontrado en Discord (Marvel Todo Comics)",
            border_style="cyan"
        ))

def handle_search(args):
    """Maneja la búsqueda de cómics en CRG."""
    query = " ".join(args.query).strip()
    if not query:
        console.print("[bold red]Debes ingresar un término de búsqueda.[/bold red]")
        return

    if not settings.CRG_USERNAME or not settings.CRG_PASSWORD:
        console.print(Panel(
            "[bold red]❌ Error de Credenciales en CRG[/bold red]\n\n"
            "Debes configurar tu usuario y contraseña de La Mansión del CRG en el archivo .env:\n"
            "  CRG_USERNAME=tu_usuario\n"
            "  CRG_PASSWORD=tu_contraseña\n\n"
            "O configúralas en la interfaz gráfica ejecutando [bold cyan]python cli.py ui[/bold cyan].",
            title="Autenticación Requerida",
            border_style="red"
        ))
        return

    with CRGScraper() as scraper:
        if args.link_only:
            link = scraper.get_best_match_link(query)
            if link:
                print(link)
            else:
                sys.exit(1)
            return

        results = scraper.search(query, max_results=args.limit)

        if args.json:
            output = [r.model_dump() for r in results]
            print(json.dumps(output, indent=2, ensure_ascii=False))
            return

        if not results:
            console.print(Panel(f"No se encontraron resultados para '[yellow]{query}[/yellow]'", title="Búsqueda", style="red"))
            return

        table = Table(title=f"Resultados de Búsqueda: '{query}'", show_header=True, header_style="bold magenta")
        table.add_column("#", style="dim", width=4)
        table.add_column("Título del Cómic / Post", style="cyan", min_width=30)
        table.add_column("Categoría / Subforo", style="green")
        table.add_column("Autor", style="yellow")
        table.add_column("Score", justify="right", style="bold")
        table.add_column("Enlace del Post", style="blue")

        for idx, res in enumerate(results, start=1):
            score_color = "green" if res.match_score > 80 else ("yellow" if res.match_score > 50 else "red")
            table.add_row(
                str(idx),
                res.title,
                res.forum_name or "-",
                res.author or "-",
                f"[{score_color}]{res.match_score}%[/{score_color}]",
                res.topic_url
            )

        console.print(table)
        
        best = results[0]
        console.print(Panel(
            f"[bold green]Enlace recomendado:[/bold green]\n[underline blue]{best.topic_url}[/underline blue]\n\n"
            f"[bold]Título:[/bold] {best.title}\n[bold]Relevancia:[/bold] {best.match_score}%",
            title="Mejor Coincidencia",
            border_style="green"
        ))

def handle_details(args):
    """Maneja la extracción de detalles de un tema."""
    url = args.url.strip()
    with CRGScraper() as scraper:
        details = scraper.get_post_details(url)
        if not details:
            console.print("[bold red]No se pudieron obtener los detalles del tema.[/bold red]")
            return

        if args.json:
            print(json.dumps(details.model_dump(), indent=2, ensure_ascii=False))
            return

        console.print(Panel(
            f"[bold cyan]{details.title}[/bold cyan]\n"
            f"[bold]URL:[/bold] {details.topic_url}\n"
            f"[bold]eLinks encontrados:[/bold] {len(details.elinks)}\n"
            f"[bold]Enlaces externos:[/bold] {len(details.external_links)}",
            title="Detalles del Cómic"
        ))

        if details.elinks:
            console.print("\n[bold yellow]Enlaces eMule (ed2k):[/bold yellow]")
            for elink in details.elinks:
                console.print(f"  • [blue]{elink}[/blue]")

def handle_compare(args):
    """Compara el estado de un cómic entre origen (Discord Marvel Todo Comics) y CRG."""
    query = " ".join(args.query).strip()
    origin_count = args.origin_count
    discord_result = None

    if not settings.CRG_USERNAME or not settings.CRG_PASSWORD:
        console.print(Panel(
            "[bold red]❌ Error de Credenciales en CRG[/bold red]\n\n"
            "Debes configurar tus credenciales de La Mansión del CRG en el archivo .env:\n"
            "  CRG_USERNAME=tu_usuario\n"
            "  CRG_PASSWORD=tu_contraseña",
            title="Autenticación Requerida",
            border_style="red"
        ))
        return

    # Si se pide consultar Discord o no se especificó un conteo manual
    if args.use_discord or (origin_count is None and (settings.DISCORD_EMAIL or DiscordSessionManager.is_session_saved())):
        console.print(f"[bold cyan]Consultando post en Discord ({settings.DISCORD_SERVER_NAME})...[/bold cyan]")
        try:
            with DiscordScraper() as d_scraper:
                discord_result = d_scraper.search_comic_in_server(query)
                if discord_result.found and discord_result.issue_info.total_count > 0:
                    origin_count = discord_result.issue_info.total_count
                    console.print(f"[green]Discord reporta {origin_count} tomos para '{query}'.[/green]")
        except Exception as e:
            logger.debug(f"Nota consultando Discord: {e}")

    with CRGScraper() as scraper:
        link = scraper.get_best_match_link(query)
        if not link:
            console.print(f"[bold red]No se encontró el cómic '{query}' en CRG.[/bold red]")
            return

        details = scraper.get_post_details(link)
        if not details:
            console.print(f"[bold red]No se pudieron obtener los detalles de {link}[/bold red]")
            return

        if discord_result and discord_result.found:
            res = comparator.compare_with_discord(
                comic_title=details.title,
                crg_raw_links=details.elinks,
                discord_search_result=discord_result
            )
        else:
            res = comparator.compare(
                comic_title=details.title,
                crg_raw_links=details.elinks,
                origin_count_override=origin_count if origin_count is not None else 0,
                origin_source=args.source
            )

        discord_extra = ""
        if res.discord_post_info:
            discord_extra = f"\n[bold]Post Discord:[/bold] {res.discord_post_info.get('snippet', '')[:100]}..."

        console.print(Panel(
            f"[bold cyan]{res.comic_title}[/bold cyan]\n"
            f"[bold]Origen ({res.origin_source}):[/bold] {res.origin_count} tomos\n"
            f"[bold]CRG Total Fresco:[/bold] {res.crg_count} tomos\n"
            f"[bold]Tomos nuevos disponibles:[/bold] [bold green]+{res.diff_count}[/bold green]\n"
            f"[bold]Estado Comparador:[/bold] [bold yellow]{res.badge_text}[/bold yellow]{discord_extra}",
            title="Comparador MTC-P (Discord vs CRG)",
            border_style="yellow"
        ))

        if res.new_links and args.auto_download:
            console.print(f"\n[bold green]Enviando {len(res.new_links)} enlaces automáticamente a eMule...[/bold green]")
            emule_manager.send_links([l.raw_link for l in res.new_links])
            console.print("[bold green]¡Descargas inyectadas con éxito![/bold green]")

def handle_emule_setup(args):
    """Descarga y aprovisiona eMule Portable y KAD autónomamente."""
    console.print("[bold yellow]Iniciando aprovisionamiento del motor eMule Portable...[/bold yellow]")
    success = emule_installer.install(force=args.force)
    if success:
        console.print(Panel(
            f"[bold green]¡Motor eMule Portable aprovisionado y listo![/bold green]\n"
            f"[bold]Ruta:[/bold] {emule_installer.exe_path}\n"
            f"[bold]Descargas:[/bold] {emule_installer.incoming_dir}\n"
            f"[bold]KAD / Servidores:[/bold] Configurados y actualizados",
            title="eMule Portable Engine",
            border_style="green"
        ))
    else:
        console.print("[bold red]Hubo un error al instalar el motor de eMule.[/bold red]")

def handle_emule_daemon(args):
    """Inicia el daemon silencioso de eMule."""
    console.print("[bold cyan]Iniciando daemon silencioso de eMule...[/bold cyan]")
    proc = emule_installer.start_daemon()
    if proc:
        console.print("[bold green]Daemon de eMule ejecutándose en segundo plano (PID: {proc.pid}).[/bold green]")
    else:
        console.print("[bold red]No se pudo iniciar el daemon.[/bold red]")

def handle_bank(args):
    """Maneja las consultas y herramientas del Banco de Búsqueda y Diccionario de Cómics."""
    from modules.search_bank.alias_bank import search_bank
    from modules.search_bank.web_lookup import web_lookup

    action = getattr(args, "bank_action", "search")
    if action == "search":
        query = " ".join(args.query) if getattr(args, "query", None) else ""
        entities = search_bank.search_entities(query, limit=args.limit) if query else search_bank.get_all_entities()[:args.limit]
        
        table = Table(title=f"Banco de Búsqueda de Cómics ({len(entities)} resultados)")
        table.add_column("Nombre Canónico", style="bold cyan")
        table.add_column("Tipo", style="yellow")
        table.add_column("Editorial", style="green")
        table.add_column("Alias Registrados", style="magenta")

        for ent in entities:
            table.add_row(
                ent.canonical_name,
                ent.entity_type,
                ent.publisher or "Marvel",
                ", ".join(ent.aliases[:5])
            )
        console.print(table)

    elif action == "expand":
        query = " ".join(args.query)
        res = search_bank.expand_query(query)
        console.print(Panel(
            f"[bold]Consulta Original:[/bold] [yellow]{res.original_query}[/yellow]\n"
            f"[bold]Mejor Canónico:[/bold] [green]{res.best_canonical_query}[/green]\n\n"
            f"[bold]Variantes para CRG / Discord:[/bold]\n" +
            "\n".join(f"  • {v}" for v in res.expanded_queries),
            title="⚡ Expansión Inteligente de Búsqueda",
            border_style="cyan"
        ))

    elif action == "web":
        query = " ".join(args.query)
        console.print(f"[bold cyan]Consultando Wikipedia y bases web para: '{query}'...[/bold cyan]")
        res = web_lookup.search_online(query)
        if res.found:
            console.print(Panel(
                f"[bold green]¡Entidad encontrada en la Web![/bold green]\n\n"
                f"[bold]Canónico:[/bold] {res.canonical_name}\n"
                f"[bold]Editorial:[/bold] {res.publisher}\n"
                f"[bold]Alias:[/bold] {', '.join(res.aliases)}\n\n"
                f"[bold]Resumen:[/bold] {res.summary or 'N/A'}\n"
                f"[bold]Enlace:[/bold] {res.source_url or 'N/A'}",
                title="🌐 Búsqueda Web de Alias",
                border_style="green"
            ))
        else:
            console.print(f"[bold red]No se encontraron resultados web para '{query}'.[/bold red]")

    elif action == "add":
        success = search_bank.add_custom_alias(args.canonical, args.alias)
        if success:
            console.print(f"[bold green]¡Alias '{args.alias}' agregado exitosamente a '{args.canonical}'![/bold green]")
        else:
            console.print("[bold red]No se pudo agregar el alias.[/bold red]")

def handle_ui(args):
    """Inicia la interfaz gráfica de usuario nativa PyQt6 o Web."""
    if hasattr(args, "web") and args.web:
        from ui.app import main as run_web
        run_web()
    else:
        from ui.qt_main_window import launch_qt_app
        launch_qt_app()

def main():
    parser = argparse.ArgumentParser(
        description="MTC-P | Gestor Automático de Cómics, Comparador Discord vs CRG & eMule Engine"
    )
    subparsers = parser.add_subparsers(dest="command", help="Comandos disponibles")

    # Comando: bank (Banco de Búsqueda y Diccionario)
    bank_parser = subparsers.add_parser("bank", help="Banco de búsqueda, diccionario de personajes y resolución de alias")
    bank_sub = bank_parser.add_subparsers(dest="bank_action", help="Acción del banco")

    b_search = bank_sub.add_parser("search", help="Buscar personajes o sagas en el diccionario local")
    b_search.add_argument("query", nargs="*", help="Término a buscar (ej: lobezno, patrulla x)")
    b_search.add_argument("-l", "--limit", type=int, default=20, help="Límite de resultados")

    b_expand = bank_sub.add_parser("expand", help="Expandir y generar variantes para una consulta compuesta")
    b_expand.add_argument("query", nargs="+", help="Consulta compuesta (ej: 'lobezno arma x')")

    b_web = bank_sub.add_parser("web", help="Buscar alias desconocidos en la web online")
    b_web.add_argument("query", nargs="+", help="Nombre del personaje o evento")

    b_add = bank_sub.add_parser("add", help="Agregar un alias personalizado")
    b_add.add_argument("canonical", help="Nombre canónico (ej: Wolverine)")
    b_add.add_argument("alias", help="Alias o traducción (ej: Lobezno)")

    # Comando: search (CRG)
    search_parser = subparsers.add_parser("search", help="Buscar un cómic en el foro de CRG")
    search_parser.add_argument("query", nargs="+", help="Nombre o título del cómic a buscar")
    search_parser.add_argument("-l", "--limit", type=int, default=10, help="Límite de resultados (default: 10)")
    search_parser.add_argument("--link-only", action="store_true", help="Devolver únicamente el enlace del post principal")
    search_parser.add_argument("--json", action="store_true", help="Salida en formato JSON estructurado")

    # Comando: discord-search
    dsearch_parser = subparsers.add_parser("discord-search", help="Buscar post de cómic en servidor de Discord")
    dsearch_parser.add_argument("query", nargs="+", help="Nombre del cómic a buscar en Discord")
    dsearch_parser.add_argument("-s", "--server", default=settings.DISCORD_SERVER_NAME, help="Nombre del servidor de Discord")
    dsearch_parser.add_argument("--json", action="store_true", help="Salida en formato JSON estructurado")

    # Comando: discord-login
    dlogin_parser = subparsers.add_parser("discord-login", help="Iniciar sesión y guardar la sesión persistente de Discord")
    dlogin_parser.add_argument("-e", "--email", help="Correo de Discord")
    dlogin_parser.add_argument("-p", "--password", help="Contraseña de Discord")
    dlogin_parser.add_argument("--headless", action="store_true", help="Ejecutar en modo headless")

    # Comando: compare
    compare_parser = subparsers.add_parser("compare", help="Comparar estado de tomos (Discord vs CRG)")
    compare_parser.add_argument("query", nargs="+", help="Nombre del cómic a comparar")
    compare_parser.add_argument("-o", "--origin-count", type=int, default=None, help="Conteo manual en origen")
    compare_parser.add_argument("-s", "--source", default="Discord", help="Nombre de la fuente de origen")
    compare_parser.add_argument("--use-discord", action="store_true", help="Consultar automáticamente el post en Discord")
    compare_parser.add_argument("--auto-download", action="store_true", help="Descargar automáticamente los tomos nuevos a eMule")

    # Comando: emule-setup
    emule_setup_parser = subparsers.add_parser("emule-setup", help="Aprovisionar motor eMule Portable autocontenido")
    emule_setup_parser.add_argument("--force", action="store_true", help="Forzar re-descarga e instalación")

    # Comando: emule-daemon
    subparsers.add_parser("emule-daemon", help="Iniciar daemon de eMule en segundo plano")

    # Comando: login (CRG)
    login_parser = subparsers.add_parser("login", help="Iniciar sesión y guardar la sesión persistente de CRG")
    login_parser.add_argument("-u", "--user", help="Usuario de CRG")
    login_parser.add_argument("-p", "--password", help="Contraseña de CRG")

    # Comando: details
    details_parser = subparsers.add_parser("details", help="Extraer elinks y contenido de un tema por URL")
    details_parser.add_argument("url", help="URL del tema de CRG")
    details_parser.add_argument("--json", action="store_true", help="Salida en formato JSON estructurado")

    # Comando: ui
    ui_parser = subparsers.add_parser("ui", help="Lanzar la interfaz gráfica de usuario de escritorio")
    ui_parser.add_argument("--browser", action="store_true", help="Abrir directamente en el navegador")
    ui_parser.add_argument("--web", action="store_true", help="Lanzar servidor web FastAPI")

    args = parser.parse_args()

    if args.command == "bank":
        handle_bank(args)
    elif args.command == "search":
        handle_search(args)
    elif args.command == "discord-search":
        handle_discord_search(args)
    elif args.command == "discord-login":
        handle_discord_login(args)
    elif args.command == "compare":
        handle_compare(args)
    elif args.command == "emule-setup":
        handle_emule_setup(args)
    elif args.command == "emule-daemon":
        handle_emule_daemon(args)
    elif args.command == "login":
        handle_login(args)
    elif args.command == "details":
        handle_details(args)
    elif args.command == "ui":
        handle_ui(args)
    else:
        handle_ui(args)

if __name__ == "__main__":
    main()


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

def handle_search(args):
    """Maneja la búsqueda de cómics."""
    query = " ".join(args.query).strip()
    if not query:
        console.print("[bold red]Debes ingresar un término de búsqueda.[/bold red]")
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
    """Compara el estado de un cómic entre origen (ej. Discord) y CRG."""
    query = " ".join(args.query).strip()
    origin_count = args.origin_count

    with CRGScraper() as scraper:
        link = scraper.get_best_match_link(query)
        if not link:
            console.print(f"[bold red]No se encontró el cómic '{query}' en CRG.[/bold red]")
            return

        details = scraper.get_post_details(link)
        if not details:
            console.print(f"[bold red]No se pudieron obtener los detalles de {link}[/bold red]")
            return

        res = comparator.compare(
            comic_title=details.title,
            crg_raw_links=details.elinks,
            origin_count_override=origin_count,
            origin_source=args.source
        )

        console.print(Panel(
            f"[bold cyan]{res.comic_title}[/bold cyan]\n"
            f"[bold]Origen ({res.origin_source}):[/bold] {res.origin_count} tomos\n"
            f"[bold]CRG Total:[/bold] {res.crg_count} tomos\n"
            f"[bold]Tomos nuevos disponibles:[/bold] [bold green]+{res.diff_count}[/bold green]\n"
            f"[bold]Estado:[/bold] {res.badge_text}",
            title="Comparador de Cómics (Boceto MTC-P)",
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

def handle_ui(args):
    """Inicia la interfaz gráfica de usuario nativa PyQt6."""
    if hasattr(args, "web") and args.web:
        from ui.app import main as run_web
        run_web()
    else:
        from ui.qt_main_window import launch_qt_app
        launch_qt_app()

def main():
    parser = argparse.ArgumentParser(
        description="MTC-P | Automatización y Scraper Silencioso para Comic Release Group (CRG)"
    )
    subparsers = parser.add_subparsers(dest="command", help="Comandos disponibles")

    # Comando: search
    search_parser = subparsers.add_parser("search", help="Buscar un cómic en el foro de CRG")
    search_parser.add_argument("query", nargs="+", help="Nombre o título del cómic a buscar")
    search_parser.add_argument("-l", "--limit", type=int, default=10, help="Límite de resultados (default: 10)")
    search_parser.add_argument("--link-only", action="store_true", help="Devolver únicamente el enlace del post principal")
    search_parser.add_argument("--json", action="store_true", help="Salida en formato JSON estructurado")

    # Comando: compare
    compare_parser = subparsers.add_parser("compare", help="Comparar estado de tomos (Discord vs CRG)")
    compare_parser.add_argument("query", nargs="+", help="Nombre del cómic a comparar")
    compare_parser.add_argument("-o", "--origin-count", type=int, default=12, help="Conteo en origen (default: 12)")
    compare_parser.add_argument("-s", "--source", default="Discord", help="Nombre de la fuente de origen")
    compare_parser.add_argument("--auto-download", action="store_true", help="Descargar automáticamente los tomos nuevos a eMule")

    # Comando: emule-setup
    emule_setup_parser = subparsers.add_parser("emule-setup", help="Aprovisionar motor eMule Portable autocontenido")
    emule_setup_parser.add_argument("--force", action="store_true", help="Forzar re-descarga e instalación")

    # Comando: emule-daemon
    subparsers.add_parser("emule-daemon", help="Iniciar daemon de eMule en segundo plano")

    # Comando: login
    login_parser = subparsers.add_parser("login", help="Iniciar sesión y guardar la sesión persistente")
    login_parser.add_argument("-u", "--user", help="Usuario de CRG")
    login_parser.add_argument("-p", "--password", help="Contraseña de CRG")

    # Comando: details
    details_parser = subparsers.add_parser("details", help="Extraer elinks y contenido de un tema por URL")
    details_parser.add_argument("url", help="URL del tema de CRG")
    details_parser.add_argument("--json", action="store_true", help="Salida en formato JSON estructurado")

    # Comando: ui
    ui_parser = subparsers.add_parser("ui", help="Lanzar la interfaz gráfica de usuario de escritorio")
    ui_parser.add_argument("--browser", action="store_true", help="Abrir directamente en el navegador")

    args = parser.parse_args()

    if args.command == "search":
        handle_search(args)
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

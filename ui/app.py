import sys
import os
import time
import socket
import threading
import webbrowser
import uvicorn
from utils.logger import logger

def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

def find_free_port(start_port: int = 8000) -> int:
    port = start_port
    while is_port_in_use(port) and port < 8090:
        port += 1
    return port

def run_fastapi_server(host: str, port: int):
    from ui.server import app as fastapi_app
    config = uvicorn.Config(
        fastapi_app,
        host=host,
        port=port,
        log_level="warning",
        access_log=False
    )
    server = uvicorn.Server(config)
    server.run()

def main():
    host = "127.0.0.1"
    port = find_free_port(8000)
    url = f"http://{host}:{port}"

    logger.info(f"Iniciando MTC-P Hub Server en {url}...")

    # Iniciar servidor FastAPI en hilo secundario
    server_thread = threading.Thread(target=run_fastapi_server, args=(host, port), daemon=True)
    server_thread.start()

    # Esperar brevemente a que el servidor responda
    time.sleep(1.2)

    use_browser = "--browser" in sys.argv or os.getenv("MTC_OPEN_BROWSER", "false").lower() == "true"

    if not use_browser:
        try:
            import webview
            logger.info("Abriendo ventana nativa de escritorio con PyWebView...")
            webview.create_window(
                title="MTC-P | Gestor Automático de Cómics & eMule",
                url=url,
                width=1320,
                height=860,
                resizable=True,
                background_color="#090d16"
            )
            webview.start()
            return
        except Exception as e:
            logger.warning(f"No se pudo iniciar ventana PyWebView ({e}). Abriendo en navegador...")

    # Fallback a navegador
    logger.info(f"Abriendo aplicación en tu navegador predeterminado: {url}")
    webbrowser.open(url)
    
    # Mantener el proceso vivo en modo servidor
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Cerrando MTC-P...")

if __name__ == "__main__":
    main()

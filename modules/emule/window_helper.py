import os
import subprocess
from pathlib import Path
from utils.logger import logger


def open_emule_window(exe_path: str = "") -> bool:
    """
    Abre eMule usando 'cmd /c start' que funciona desde cualquier contexto
    en Windows, incluyendo worker threads de servidores web.
    """
    if os.name != "nt":
        return False

    if not exe_path or not os.path.exists(exe_path):
        return False

    try:
        abs_path = str(Path(exe_path).resolve())
        subprocess.run(f'start "" "{abs_path}"', shell=True)
        logger.info(f"eMule abierto vía cmd start: {abs_path}")
        return True
    except Exception as e:
        logger.error(f"Error abriendo eMule: {e}")
        return False


def open_folder_in_explorer(folder_path: str) -> bool:
    """
    Abre una carpeta en el Explorador de Windows usando 'cmd /c start'.
    """
    if os.name != "nt":
        return False

    folder = Path(folder_path)
    folder.mkdir(parents=True, exist_ok=True)
    abs_path = str(folder.resolve())

    try:
        subprocess.run(f'start "" "{abs_path}"', shell=True)
        logger.info(f"Carpeta abierta: {abs_path}")
        return True
    except Exception as e:
        logger.error(f"Error abriendo carpeta: {e}")
        return False

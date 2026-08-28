import os
import sys
import shutil
import zipfile
import io
import urllib.request
import subprocess
from pathlib import Path
from typing import Dict, Optional, Any
from config.settings import settings
from utils.logger import logger

DEFAULT_ZIP_URL = "https://github.com/irwir/eMule/releases/download/eMule_v0.72a-community/eMule0.72a_x64.zip"
SERVER_MET_URL = "http://upd.emule-security.org/server.met"
NODES_DAT_URL = "http://upd.emule-security.org/nodes.dat"

class EMuleInstaller:
    """
    Instalador y aprovisionador automático de eMule Portable
    con registro nativo del protocolo ed2k:// en Windows y red KAD.
    """
    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = base_dir or (settings.STORAGE_DIR / "bin" / "emule")
        self.config_dir = self.base_dir / "config"
        self.exe_path = self.base_dir / "emule.exe"
        self.incoming_dir = settings.STORAGE_DIR / "downloads" / "incoming"
        self.temp_dir = settings.STORAGE_DIR / "downloads" / "temp"

    def is_installed(self) -> bool:
        """Verifica si el binario de eMule está presente."""
        self._find_or_flatten_exe()
        return self.exe_path.exists()

    def _find_or_flatten_exe(self) -> None:
        """Si se extrajo en una subcarpeta como eMule0.72a, mover archivos al raíz."""
        if self.exe_path.exists():
            return

        # Buscar en subcarpetas
        if self.base_dir.exists():
            for root, dirs, files in os.walk(str(self.base_dir)):
                if "emule.exe" in files and Path(root) != self.base_dir:
                    source_dir = Path(root)
                    logger.info(f"Moviendo archivos de eMule desde {source_dir} hacia {self.base_dir}...")
                    for item in source_dir.iterdir():
                        dest = self.base_dir / item.name
                        if not dest.exists():
                            shutil.move(str(item), str(dest))
                    try:
                        shutil.rmtree(str(source_dir), ignore_errors=True)
                    except Exception:
                        pass
                    break

    def install(self, force: bool = False) -> bool:
        """
        Descarga e instala eMule Portable de forma autónoma.
        """
        self._find_or_flatten_exe()
        if self.exe_path.exists() and not force:
            logger.info("eMule Portable ya se encuentra instalado.")
            self.configure()
            self.register_windows_protocol()
            return True

        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

        logger.info("Iniciando descarga de eMule Portable 64-bit...")
        try:
            req = urllib.request.Request(DEFAULT_ZIP_URL, headers={"User-Agent": "MTC-P/1.0"})
            with urllib.request.urlopen(req, timeout=30) as response:
                zip_data = response.read()
                logger.info(f"Descarga completada ({len(zip_data) // 1024} KB). Extrayendo archivos...")
                with zipfile.ZipFile(io.BytesIO(zip_data)) as z:
                    z.extractall(self.base_dir)

            self._find_or_flatten_exe()
            logger.info("Extracción finalizada.")
            self.configure()
            self.register_windows_protocol()
            return True
        except Exception as e:
            logger.error(f"Error durante la instalación de eMule: {e}")
            return False

    def register_windows_protocol(self) -> bool:
        """
        Registra el protocolo ed2k:// y la extensión .emulecollection
        en el Registro de Windows (HKCU) apuntando a nuestro emule.exe portátil.
        """
        if os.name != "nt" or not self.exe_path.exists():
            return False

        try:
            import winreg
            exe_str = str(self.exe_path.resolve())

            # 1. Protocolo ed2k://
            key_path = r"Software\Classes\ed2k"
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "URL:ed2k Protocol")
                winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{key_path}\DefaultIcon") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'"{exe_str}",0')

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{key_path}\shell\open\command") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'"{exe_str}" "%1"')

            # 2. Extensión .emulecollection
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\.emulecollection") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "eMuleCollectionFile")

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\eMuleCollectionFile\shell\open\command") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'"{exe_str}" "%1"')

            logger.info(f"Protocolo ed2k:// y .emulecollection registrados exitosamente en HKCU -> {exe_str}")
            return True
        except Exception as e:
            logger.warning(f"No se pudo registrar en Windows HKCU: {e}")
            return False

    def configure(self) -> None:
        """
        Genera preferences.ini y descarga server.met / nodes.dat frescos.
        """
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

        pref_file = self.config_dir / "preferences.ini"
        ini_content = f"""[eMule]
AppVersion=0.72a
Nick=MTC-P_AutoDownloader
IncomingFiles={str(self.incoming_dir)}
TemporaryFiles={str(self.temp_dir)}
Port=4662
UDPPort=4672
AutoConnect=1
NetworkKademlia=1
NetworkED2K=1
StartMinimized=1
ShowSysTrayNotification=0
WSIsEnabled=1
WSPort=4711
WSPassword=admin
WSIsLowUserEnabled=0
"""
        with open(pref_file, "w", encoding="utf-8") as f:
            f.write(ini_content)

        server_met = self.config_dir / "server.met"
        if not server_met.exists() or server_met.stat().st_size == 0:
            try:
                logger.info("Descargando lista fresca de servidores eD2K (server.met)...")
                req = urllib.request.Request(SERVER_MET_URL, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    with open(server_met, "wb") as f:
                        f.write(r.read())
            except Exception as e:
                logger.warning(f"No se pudo descargar server.met desde {SERVER_MET_URL}: {e}")

        pref_dat = self.config_dir / "preferences.dat"
        if not pref_dat.exists() or pref_dat.stat().st_size == 0:
            import secrets
            userhash = bytearray(secrets.token_bytes(16))
            userhash[5] = 14
            userhash[14] = 111
            data = bytes([0x0E]) + bytes(userhash)
            with open(pref_dat, "wb") as f:
                f.write(data)

        nodes_dat = self.config_dir / "nodes.dat"
        if not nodes_dat.exists() or nodes_dat.stat().st_size == 0:
            try:
                logger.info("Descargando nodos KAD iniciales (nodes.dat)...")
                req = urllib.request.Request(NODES_DAT_URL, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    with open(nodes_dat, "wb") as f:
                        f.write(r.read())
            except Exception as e:
                logger.warning(f"No se pudo descargar nodes.dat desde {NODES_DAT_URL}: {e}")

        logger.info("Configuración de eMule Portable lista.")

    def start_daemon(self) -> Optional[subprocess.Popen]:
        """
        Ejecuta eMule en segundo plano. Usa DETACHED_PROCESS para que
        eMule cree su ventana GUI (minimizada gracias a StartMinimized=1
        en preferences.ini) pero desacoplada de nuestra consola.
        """
        if not self.is_installed():
            logger.warning("eMule no está instalado. Ejecutando instalación automática...")
            if not self.install():
                return None

        self.register_windows_protocol()
        logger.info(f"Lanzando eMule Portable desde {self.exe_path}...")
        try:
            # DETACHED_PROCESS (0x00000008): el proceso hijo se desacopla de
            # nuestra consola pero SÍ puede crear su propia ventana GUI.
            # CREATE_NO_WINDOW (0x08000000) impedía que eMule creara su ventana.
            flags = subprocess.DETACHED_PROCESS if os.name == "nt" else 0
            proc = subprocess.Popen(
                [str(self.exe_path)],
                cwd=str(self.base_dir),
                creationflags=flags
            )
            return proc
        except Exception as e:
            logger.error(f"Error iniciando eMule daemon: {e}")
            return None

emule_installer = EMuleInstaller()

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
    Instalador y aprovisionador automático y 100% portable de eMule.
    Calcula rutas dinámicamente según la máquina donde se ejecute,
    registra el protocolo ed2k:// en HKCU y asegura auto-conexión a eD2K/KAD.
    """
    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = (base_dir or (settings.STORAGE_DIR / "bin" / "emule")).resolve()
        self.config_dir = (self.base_dir / "config").resolve()
        self.exe_path = (self.base_dir / "emule.exe").resolve()
        self.incoming_dir = (self.base_dir / "Incoming").resolve()
        self.temp_dir = (self.base_dir / "Temp").resolve()

    def update_dynamic_paths(self) -> None:
        """Recalcula las rutas dinámicas en base al directorio actual de ejecución."""
        self.base_dir = self.base_dir.resolve()
        self.config_dir = (self.base_dir / "config").resolve()
        self.exe_path = (self.base_dir / "emule.exe").resolve()
        self.incoming_dir = (self.base_dir / "Incoming").resolve()
        self.temp_dir = (self.base_dir / "Temp").resolve()

        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def is_installed(self) -> bool:
        """Verifica si el binario de eMule está presente."""
        self.update_dynamic_paths()
        self._find_or_flatten_exe()
        return self.exe_path.exists()

    def _find_or_flatten_exe(self) -> None:
        """Si se extrajo en una subcarpeta como eMule0.72a, mover archivos al raíz."""
        if self.exe_path.exists():
            return

        if self.base_dir.exists():
            for root, dirs, files in os.walk(str(self.base_dir)):
                if "emule.exe" in files and Path(root).resolve() != self.base_dir:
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
        """Descarga e instala eMule Portable de forma autónoma."""
        self.update_dynamic_paths()
        self._find_or_flatten_exe()
        if self.exe_path.exists() and not force:
            logger.info("eMule Portable ya se encuentra instalado.")
            self.configure()
            self.register_windows_protocol()
            return True

        self.update_dynamic_paths()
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
        en el Registro de Windows (HKCU) apuntando a nuestro emule.exe portátil actual.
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

            logger.info(f"Protocolo ed2k:// registrado dinámicamente en HKCU -> {exe_str}")
            return True
        except Exception as e:
            logger.warning(f"No se pudo registrar en Windows HKCU: {e}")
            return False

    def configure(self) -> None:
        """
        Genera y sincroniza preferences.ini con rutas dinámicas de la máquina actual
        y auto-conexión garantizada a eD2K y red KAD.
        """
        self.update_dynamic_paths()

        inc_str = str(self.incoming_dir)
        temp_str = str(self.temp_dir)
        cfg_str = str(self.config_dir)

        pref_file = self.config_dir / "preferences.ini"

        # Leer archivo existente o generar uno nuevo
        existing_lines = []
        if pref_file.exists():
            try:
                with open(pref_file, "r", encoding="latin1", errors="ignore") as f:
                    existing_lines = f.readlines()
            except Exception:
                pass

        # Diccionario de claves prioritarias
        overrides = {
            "AppVersion": "0.72a x64",
            "Nick": "MTC-P_AutoDownloader",
            "UsePublicUserDirectories": "0",
            "IncomingFiles": inc_str,
            "TemporaryFiles": temp_str,
            "IncomingDir": inc_str + "\\",
            "TempDir": temp_str + "\\",
            "NotifierConfiguration": str(self.config_dir / "Notifier.ini"),
            "Port": "4662",
            "UDPPort": "4672",
            "AutoConnect": "1",
            "Autoconnect": "1",
            "AutoConnectStaticOnly": "0",
            "Reconnect": "1",
            "NetworkKademlia": "1",
            "NetworkED2K": "1",
            "StartMinimized": "1",
            "StartupMinimized": "1",
            "MinToTray": "1",
            "MinToTray_Aero": "1",
            "Splashscreen": "0",
            "BringToFront": "0",
            "ShowSysTrayNotification": "0",
            "MaxSourcesPerFile": "2000",
            "MaxConnections": "2000",
            "MaxHalfConnections": "100",
            "MaxConnectionsPerFiveSeconds": "100",
            "DownloadCapacity": "10000",
            "AutoTakeED2KLinks": "1",
            "WatchClipboard4ED2kFilelinks": "0",
            "WatchClipboard": "0",
            "AutoServerlist": "1",
            "Serverlist": "1",
            "AddServersFromServer": "1",
            "AddServersFromClient": "1",
            "SafeServerConnect": "1",
            "SmartIdCheck": "1",
            "DeadServerRetry": "1",
            "FilterBadIPs": "1",
            "WSPort": "4711"
        }

        # Actualizar líneas existentes o escribir nuevas
        new_lines = []
        seen_keys = set()
        in_emule_section = False

        for line in existing_lines:
            raw = line.strip()
            if raw.startswith("[eMule]"):
                in_emule_section = True
                new_lines.append(line)
                continue
            elif raw.startswith("[") and raw.endswith("]"):
                in_emule_section = False

            if in_emule_section and "=" in raw:
                k, v = raw.split("=", 1)
                k_clean = k.strip()
                if k_clean in overrides:
                    new_lines.append(f"{k_clean}={overrides[k_clean]}\n")
                    seen_keys.add(k_clean)
                    continue
            new_lines.append(line)

        # Si no existía la sección [eMule] o faltaban claves
        if not new_lines:
            new_lines.append("[eMule]\n")
            for k, v in overrides.items():
                new_lines.append(f"{k}={v}\n")
            new_lines.append("\n[WebServer]\nEnabled=1\nPassword=admin\nPort=4711\nUseGzip=0\nPageRefreshTime=120\nUseLowRightsUser=0\nAllowAdminHiLevelFunc=1\n")
        else:
            for k, v in overrides.items():
                if k not in seen_keys:
                    new_lines.insert(1, f"{k}={v}\n")

        with open(pref_file, "w", encoding="latin1") as f:
            f.writelines(new_lines)

        # Descargar server.met si es necesario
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

        # Generar hash de usuario si no existe
        pref_dat = self.config_dir / "preferences.dat"
        if not pref_dat.exists() or pref_dat.stat().st_size == 0:
            import secrets
            userhash = bytearray(secrets.token_bytes(16))
            userhash[5] = 14
            userhash[14] = 111
            data = bytes([0x0E]) + bytes(userhash)
            with open(pref_dat, "wb") as f:
                f.write(data)

        # Descargar nodes.dat si es necesario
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

        logger.info("Configuración de eMule Portable lista con rutas dinámicas.")

emule_installer = EMuleInstaller()

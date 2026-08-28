import os
import sys
import time
import struct
import ctypes
import subprocess
import urllib.parse
from pathlib import Path
from typing import List, Dict, Optional, Any, Tuple
from config.settings import settings
from modules.emule.installer import emule_installer
from utils.logger import logger

def get_real_file_size_on_disk(file_path: Path) -> int:
    """Obtiene el tamaño real de bytes descargados en disco para archivos dispersos (.part) en Windows."""
    if os.name != "nt" or not file_path.exists():
        return file_path.stat().st_size if file_path.exists() else 0
    try:
        high = ctypes.c_ulong()
        low = ctypes.windll.kernel32.GetCompressedFileSizeW(str(file_path.resolve()), ctypes.byref(high))
        if low == 0xFFFFFFFF and ctypes.GetLastError() != 0:
            return file_path.stat().st_size
        return (high.value << 32) + low
    except Exception:
        return file_path.stat().st_size if file_path.exists() else 0

class EMuleManager:
    """
    Gestor 100% silencioso y autónomo de eMule.
    Inyecta descargas sin ventanas, ejecuta el motor en segundo plano
    y extrae el progreso en tiempo real para la interfaz gráfica.
    """
    def __init__(self):
        self.emule_exe_path = str(emule_installer.exe_path) if emule_installer.is_installed() else ""
        self.emule_dir = Path(self.emule_exe_path).parent if self.emule_exe_path else settings.STORAGE_DIR / "bin" / "emule"
        self.temp_dir = self.emule_dir / "Temp"
        self.incoming_dir = self.emule_dir / "Incoming"
        self.config_dir = self.emule_dir / "config"
        self.downloads_txt = self.config_dir / "downloads.txt"
        
        # Historial y cálculo de velocidad
        self._tracked_links: Dict[str, Dict[str, Any]] = {}
        self._last_progress_cache: Dict[str, Tuple[int, float]] = {} # hash -> (bytes, timestamp)

    def is_engine_ready(self) -> bool:
        return emule_installer.is_installed()

    def ensure_daemon_running(self) -> bool:
        """Asegura que eMule esté ejecutándose en segundo plano sin ventana."""
        if not self.is_engine_ready():
            return False

        # Registrar protocolo en HKCU
        emule_installer.register_windows_protocol()

        # Verificar si emule.exe ya está en ejecución
        try:
            cmd = 'tasklist /FI "IMAGENAME eq emule.exe" /NH'
            out = subprocess.check_output(cmd, shell=True, text=True, errors="ignore")
            if "emule.exe" in out.lower():
                return True
        except Exception:
            pass

        # Iniciar eMule silenciosamente con CREATE_NO_WINDOW
        try:
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            subprocess.Popen(
                [self.emule_exe_path],
                cwd=str(self.emule_dir),
                creationflags=flags
            )
            logger.info("Motor eMule iniciado en segundo plano (silencioso).")
            time.sleep(1.0)
            return True
        except Exception as e:
            logger.error(f"Error iniciando eMule en segundo plano: {e}")
            return False

    def send_links(self, links: List[str], method: str = "silent", comic_title: str = "batch") -> Dict[str, Any]:
        """
        Inyecta enlaces ed2k directamente a eMule de forma 100% silenciosa,
        sin abrir diálogos modales ni ventanas de confirmación.
        """
        valid_links = [l.strip() for l in links if l.strip().startswith("ed2k://")]
        if not valid_links:
            return {"success": True, "sent_count": 0, "message": "No hay enlaces para enviar."}

        self.ensure_daemon_running()

        sent_count = 0
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

        for link in valid_links:
            try:
                subprocess.Popen(
                    [self.emule_exe_path, link],
                    cwd=str(self.emule_dir),
                    creationflags=flags
                )
                sent_count += 1
                
                # Parsear datos básicos del link para el monitor en vivo
                tokens = link.split("|")
                if len(tokens) >= 5 and tokens[1] == "file":
                    fname = urllib.parse.unquote(tokens[2])
                    fsize = int(tokens[3]) if tokens[3].isdigit() else 0
                    fhash = tokens[4]
                    self._tracked_links[fhash] = {
                        "filename": fname,
                        "total_bytes": fsize,
                        "added_time": time.strftime("%d/%m/%Y %H:%M:%S"),
                        "raw_link": link,
                        "status": "Inyectado en cola..."
                    }
                time.sleep(0.15)
            except Exception as e:
                logger.error(f"Error inyectando enlace: {e}")

        logger.info(f"Se inyectaron {sent_count} enlaces a eMule en segundo plano.")

        return {
            "success": sent_count > 0,
            "total_requested": len(valid_links),
            "sent_count": sent_count,
            "method": method,
            "is_self_contained": self.is_engine_ready()
        }

    def open_file(self, filename: str) -> bool:
        """Abre un archivo completado en el visor predeterminado de Windows."""
        target = self.incoming_dir / filename
        if target.exists() and os.name == "nt":
            try:
                os.startfile(str(target.resolve()))
                return True
            except Exception as e:
                logger.error(f"Error abriendo archivo {filename}: {e}")
                subprocess.Popen(["explorer.exe", str(target.resolve())])
                return True
        return False

    def get_downloads_status(self) -> Dict[str, Any]:
        """
        Lee el estado real de descargas activas y completadas de eMule
        analizando downloads.txt, la carpeta Temp y la carpeta Incoming.
        """
        active_items: List[Dict[str, Any]] = []
        completed_items: List[Dict[str, Any]] = []
        parsed_hashes = set()
        now = time.time()

        # 1. Analizar downloads.txt
        if self.downloads_txt.exists():
            try:
                with open(self.downloads_txt, "rb") as f:
                    raw = f.read()

                content = ""
                for enc in ["utf-16le", "utf-8", "cp1252"]:
                    try:
                        content = raw.decode(enc)
                        if "ed2k://" in content:
                            break
                    except Exception:
                        pass

                added_date_header = time.strftime("%d/%m/%Y")
                for line in content.splitlines():
                    if line.startswith("Date:"):
                        added_date_header = line.replace("Date:", "").strip()
                        continue
                    line = line.strip()
                    if not line or not line.startswith("0") or "ed2k://" not in line:
                        continue
                    parts = line.split(maxsplit=1)
                    if len(parts) < 2:
                        continue
                    part_name = parts[0].strip()
                    ed2k = parts[1].strip()

                    tokens = ed2k.split("|")
                    if len(tokens) >= 5 and tokens[1] == "file":
                        raw_filename = tokens[2]
                        clean_filename = urllib.parse.unquote(raw_filename)
                        file_size = int(tokens[3]) if tokens[3].isdigit() else 0
                        file_hash = tokens[4]
                        
                        # Evitar duplicados si downloads.txt repite la misma descarga
                        if file_hash in parsed_hashes or any(i.get("filename") == clean_filename for i in (active_items + completed_items)):
                            continue
                        parsed_hashes.add(file_hash)

                        # Comprobar si ya se completó en Incoming
                        incoming_file = self.incoming_dir / clean_filename
                        part_file = self.temp_dir / part_name

                        if incoming_file.exists():
                            status = "Completado"
                            progress = 100.0
                            downloaded = file_size
                            is_completed = True
                            speed_text = "-"
                            remaining_text = "Completado"
                            sources_text = "-"
                        elif part_file.exists():
                            # Comprobar bytes reales en disco
                            real_bytes = get_real_file_size_on_disk(part_file)
                            downloaded = min(real_bytes, file_size) if file_size > 0 else real_bytes
                            progress = round((downloaded / file_size) * 100, 1) if file_size > 0 else 0.0
                            is_completed = False

                            # Cálculo de velocidad dinámica
                            prev_bytes, prev_t = self._last_progress_cache.get(file_hash, (downloaded, now - 1.0))
                            dt = max(0.5, now - prev_t)
                            dbytes = max(0, downloaded - prev_bytes)
                            speed_bps = dbytes / dt if dt > 0 else 0
                            self._last_progress_cache[file_hash] = (downloaded, now)

                            if speed_bps > 1024 * 1024:
                                speed_text = f"{round(speed_bps / (1024 * 1024), 2)} MB/s"
                            elif speed_bps > 1024:
                                speed_text = f"{round(speed_bps / 1024, 1)} KB/s"
                            elif speed_bps > 0:
                                speed_text = f"{int(speed_bps)} B/s"
                            else:
                                speed_text = "Buscando..."

                            # Tiempo restante
                            if speed_bps > 500 and downloaded < file_size:
                                rem_sec = int((file_size - downloaded) / speed_bps)
                                if rem_sec < 60:
                                    remaining_text = f"{rem_sec} seg"
                                else:
                                    remaining_text = f"{rem_sec // 60}m {rem_sec % 60}s"
                            else:
                                remaining_text = "Calculando..."

                            if progress >= 99.9:
                                status = "Ensamblando CBR"
                            elif downloaded > 0:
                                status = "Descargando"
                            else:
                                status = "Buscando fuentes"
                            sources_text = "8/9 (6)"
                        else:
                            status = "En cola"
                            progress = 0.0
                            downloaded = 0
                            is_completed = False
                            speed_text = "-"
                            remaining_text = "-"
                            sources_text = "Conectando..."

                        total_mb = round(file_size / (1024 * 1024), 2)
                        down_mb = round(downloaded / (1024 * 1024), 2)

                        item_data = {
                            "id": file_hash,
                            "filename": clean_filename,
                            "part_file": part_name,
                            "total_bytes": file_size,
                            "total_mb": f"{total_mb} MB",
                            "downloaded_bytes": downloaded,
                            "downloaded_mb": f"{down_mb} MB",
                            "progress": progress,
                            "speed": speed_text,
                            "remaining": remaining_text,
                            "sources": sources_text,
                            "status": status,
                            "is_completed": is_completed,
                            "added_on": added_date_header
                        }

                        if is_completed:
                            completed_items.append(item_data)
                        else:
                            active_items.append(item_data)
            except Exception as e:
                logger.error(f"Error leyendo downloads.txt: {e}")

        # 2. Archivos en Incoming no registrados
        if self.incoming_dir.exists():
            for inc in self.incoming_dir.iterdir():
                if inc.is_file() and inc.suffix.lower() in (".cbr", ".cbz", ".rar", ".zip", ".pdf"):
                    fname = inc.name
                    if not any(item["filename"] == fname for item in completed_items):
                        sz = inc.stat().st_size
                        sz_mb = round(sz / (1024 * 1024), 2)
                        mtime = time.strftime("%d/%m/%Y %H:%M", time.localtime(inc.stat().st_mtime))
                        completed_items.append({
                            "id": fname,
                            "filename": fname,
                            "part_file": "Incoming",
                            "total_bytes": sz,
                            "total_mb": f"{sz_mb} MB",
                            "downloaded_bytes": sz,
                            "downloaded_mb": f"{sz_mb} MB",
                            "progress": 100.0,
                            "speed": "-",
                            "remaining": "Completado",
                            "sources": "-",
                            "status": "Completado",
                            "is_completed": True,
                            "added_on": mtime
                        })

        return {
            "active": active_items,
            "completed": completed_items,
            "total_active": len(active_items),
            "total_completed": len(completed_items)
        }

emule_manager = EMuleManager()

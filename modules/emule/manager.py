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

def parse_part_met_exact(met_path: Path) -> Optional[Dict[str, Any]]:
    """
    Parsea la estructura binaria oficial de eMule (.part.met) para obtener
    con 100% de precisión matemática:
    - Bytes completados reales (Tamaño Total - Suma de Gaps)
    - Tamaño total del archivo
    - Progreso exacto
    - Nombre del archivo
    - Fuentes conectadas
    """
    if not met_path.exists():
        return None

    try:
        with open(met_path, "rb") as f:
            data = f.read()

        if len(data) < 25:
            return None

        offset = 0
        header = data[offset]
        offset += 1

        if header not in (0xE0, 0x0E, 0x0F):
            return None

        # Timestamp + Hash
        offset += 4 # uint32 timestamp
        file_hash = data[offset:offset+16].hex().upper()
        offset += 16

        # Part count + Hashes
        part_count = struct.unpack("<H", data[offset:offset+2])[0]
        offset += 2 + part_count * 16

        # Tag count
        tag_count = struct.unpack("<I", data[offset:offset+4])[0]
        offset += 4

        file_name = ""
        file_size = 0
        sources_count = 0
        gaps = []

        for _ in range(tag_count):
            if offset >= len(data):
                break
            tag_type = data[offset]
            offset += 1

            name_len = struct.unpack("<H", data[offset:offset+2])[0]
            offset += 2
            tag_name = data[offset:offset+name_len]
            offset += name_len

            val = None
            if tag_type == 0x02: # String
                slen = struct.unpack("<H", data[offset:offset+2])[0]
                offset += 2
                raw_str = data[offset:offset+slen]
                try:
                    val = raw_str.decode("utf-8")
                except Exception:
                    val = raw_str.decode("latin1", errors="ignore")
                offset += slen
            elif tag_type in (0x03, 0x01, 0x04):
                if tag_type == 0x03:
                    val = struct.unpack("<I", data[offset:offset+4])[0]
                elif tag_type == 0x04:
                    val = struct.unpack("<f", data[offset:offset+4])[0]
                offset += 4
            elif tag_type == 0x08: # uint64
                val = struct.unpack("<Q", data[offset:offset+8])[0]
                offset += 8
            elif tag_type == 0x09: # uint8
                val = data[offset]
                offset += 1
            elif tag_type == 0x0A: # uint16
                val = struct.unpack("<H", data[offset:offset+2])[0]
                offset += 2

            if name_len == 1:
                t_id = tag_name[0]
                if t_id == 0x01: # FT_FILENAME
                    file_name = str(val) if val else ""
                elif t_id == 0x02: # FT_FILESIZE
                    file_size = int(val) if val else 0
                elif t_id in (0x15, 0x18, 0x19): # Sources
                    if val and int(val) > sources_count:
                        sources_count = int(val)
            elif name_len >= 2:
                if tag_name[0] == 9: # GAPSTART (\t<idx>)
                    idx = tag_name[1:].decode("latin1", errors="ignore")
                    gaps.append(("start", idx, val))
                elif tag_name[0] == 10: # GAPEND (\n<idx>)
                    idx = tag_name[1:].decode("latin1", errors="ignore")
                    gaps.append(("end", idx, val))

        # Calcular bytes descargados reales
        gap_starts = {idx: v for (t, idx, v) in gaps if t == "start" and v is not None}
        gap_ends = {idx: v for (t, idx, v) in gaps if t == "end" and v is not None}
        
        total_missing = 0
        for idx, start_val in gap_starts.items():
            if idx in gap_ends:
                end_val = gap_ends[idx]
                if end_val >= start_val:
                    total_missing += (end_val - start_val)

        completed_bytes = max(0, file_size - total_missing) if file_size > 0 else 0
        progress_pct = round((completed_bytes / file_size) * 100, 1) if file_size > 0 else 0.0

        return {
            "file_hash": file_hash,
            "filename": file_name,
            "total_bytes": file_size,
            "completed_bytes": completed_bytes,
            "progress": progress_pct,
            "sources": sources_count
        }
    except Exception as e:
        logger.error(f"Error analizando {met_path.name}: {e}")
        return None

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

    def update_dynamic_paths(self):
        emule_installer.update_dynamic_paths()
        self.emule_exe_path = str(emule_installer.exe_path.resolve())
        self.emule_dir = Path(self.emule_exe_path).parent.resolve()
        self.temp_dir = (self.emule_dir / "Temp").resolve()
        self.incoming_dir = (self.emule_dir / "Incoming").resolve()
        self.config_dir = (self.emule_dir / "config").resolve()
        self.downloads_txt = (self.config_dir / "downloads.txt").resolve()

    def is_engine_ready(self) -> bool:
        return emule_installer.is_installed()

    def ensure_daemon_running(self) -> bool:
        """Asegura que eMule esté configurado con rutas dinámicas y ejecutándose conectado en segundo plano."""
        if not self.is_engine_ready():
            return False

        self.update_dynamic_paths()

        # Configurar preferencias con rutas dinámicas de esta máquina y auto-conexión
        emule_installer.configure()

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

        # Iniciar eMule conectado en segundo plano (preferences.ini ya tiene StartMinimized=1 y MinToTray=1)
        try:
            subprocess.Popen(
                [self.emule_exe_path],
                cwd=str(self.emule_dir)
            )
            logger.info("Motor eMule iniciado conectado y disponible en la bandeja del sistema (System Tray).")
            time.sleep(1.0)
            return True
        except Exception as e:
            logger.error(f"Error iniciando eMule: {e}")
            return False

    def open_emule_gui(self) -> bool:
        """Abre o restaura la ventana gráfica clásica de eMule en primer plano."""
        if not self.is_engine_ready():
            return False
        
        self.update_dynamic_paths()
        try:
            subprocess.Popen(
                [self.emule_exe_path],
                cwd=str(self.emule_dir)
            )
            logger.info("Ventana de eMule Portable abierta.")
            return True
        except Exception as e:
            logger.error(f"Error abriendo ventana de eMule: {e}")
            return False

    def send_links(self, links: List[str], method: str = "silent", comic_title: str = "batch") -> Dict[str, Any]:
        """
        Inyecta enlaces ed2k directamente a eMule de forma 100% silenciosa y confiable,
        normalizando los enlaces y utilizando portapapeles, ShellExecute y argumentos de proceso.
        """
        valid_links = []
        for l in links:
            raw = l.strip()
            if not raw.startswith("ed2k://"):
                continue
            # Normalizar al formato canónico: ed2k://|file|nombre|tamaño|hash|/
            tokens = raw.split("|")
            if len(tokens) >= 5 and tokens[1] == "file":
                fname_quoted = tokens[2]
                fsize = tokens[3]
                fhash = tokens[4]
                clean_link = f"ed2k://|file|{fname_quoted}|{fsize}|{fhash}|/"
                valid_links.append((clean_link, fname_quoted, fsize, fhash))
            else:
                valid_links.append((raw, "comic", "0", ""))

        if not valid_links:
            return {"success": True, "sent_count": 0, "message": "No hay enlaces válidos para enviar."}

        self.ensure_daemon_running()

        sent_count = 0
        raw_clean_links = [vl[0] for vl in valid_links]

        # 1. Copiar al Portapapeles de Windows (eMule tiene WatchClipboard4ED2kFilelinks=1)
        try:
            from PyQt6.QtWidgets import QApplication
            from PyQt6.QtGui import QClipboard
            clipboard = QApplication.clipboard()
            if clipboard:
                clipboard.setText("\r\n".join(raw_clean_links))
        except Exception:
            pass

        # 2. Inyección mediante Windows Shell / Subprocess
        for clean_link, raw_name, fsize, fhash in valid_links:
            try:
                # Registrar en tracking de inmediato para que aparezca en la interfaz
                clean_fname = urllib.parse.unquote(raw_name)
                sz_int = int(fsize) if fsize.isdigit() else 0
                item_hash = fhash or clean_fname
                self._tracked_links[item_hash] = {
                    "filename": clean_fname,
                    "total_bytes": sz_int,
                    "added_time": time.strftime("%d/%m/%Y %H:%M"),
                    "raw_link": clean_link,
                    "status": "Inyectado (Buscando fuentes)"
                }

                if os.name == "nt":
                    try:
                        os.startfile(clean_link)
                    except Exception:
                        subprocess.Popen(
                            [self.emule_exe_path, clean_link],
                            cwd=str(self.emule_dir)
                        )
                else:
                    subprocess.Popen(
                        [self.emule_exe_path, clean_link],
                        cwd=str(self.emule_dir)
                    )
                
                sent_count += 1
                time.sleep(0.1)
            except Exception as e:
                logger.error(f"Error inyectando enlace '{clean_link}': {e}")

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
        analizando los archivos binarios .part.met, downloads.txt y la carpeta Incoming.
        """
        active_items: List[Dict[str, Any]] = []
        completed_items: List[Dict[str, Any]] = []
        parsed_hashes = set()
        seen_filenames = set()
        now = time.time()

        # 1. Comprobar archivos en Temp/*.part.met (Máxima precisión real)
        if self.temp_dir.exists():
            for met_file in self.temp_dir.glob("*.part.met"):
                try:
                    met_info = parse_part_met_exact(met_file)
                    if not met_info:
                        continue

                    fhash = met_info["file_hash"]
                    clean_filename = met_info["filename"] or met_file.stem
                    file_size = met_info["total_bytes"]
                    downloaded = met_info["completed_bytes"]
                    progress = met_info["progress"]
                    sources = met_info["sources"]

                    # Deduplicación
                    if fhash in parsed_hashes or clean_filename in seen_filenames:
                        continue
                    parsed_hashes.add(fhash)
                    seen_filenames.add(clean_filename)

                    # Comprobar si ya existe en Incoming
                    incoming_file = self.incoming_dir / clean_filename
                    if incoming_file.exists():
                        completed_items.append({
                            "id": fhash,
                            "filename": clean_filename,
                            "total_bytes": file_size or incoming_file.stat().st_size,
                            "total_mb": f"{round((file_size or incoming_file.stat().st_size)/(1024*1024), 2)} MB",
                            "downloaded_bytes": file_size,
                            "downloaded_mb": f"{round(file_size/(1024*1024), 2)} MB",
                            "progress": 100.0,
                            "speed": "-",
                            "remaining": "Completado",
                            "sources": "-",
                            "status": "Completado",
                            "is_completed": True,
                            "added_on": time.strftime("%d/%m/%Y %H:%M", time.localtime(incoming_file.stat().st_mtime))
                        })
                        continue

                    # Cálculo dinámico de velocidad en tiempo real
                    prev_bytes, prev_t = self._last_progress_cache.get(fhash, (downloaded, now - 1.0))
                    dt = max(0.5, now - prev_t)
                    dbytes = max(0, downloaded - prev_bytes)
                    speed_bps = dbytes / dt if dt > 0 else 0
                    self._last_progress_cache[fhash] = (downloaded, now)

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
                        status = "Ensamblando"
                    elif speed_bps > 100:
                        status = f"Descargando ({round(progress, 1)}%)"
                    elif downloaded > 0 and sources > 0:
                        status = f"En espera de turno ({sources} ftes)"
                    elif sources > 0:
                        status = f"En cola ({sources} ftes)"
                    else:
                        status = "Buscando fuentes"

                    sources_text = f"{sources} fuentes" if sources > 0 else "Conectando..."

                    total_mb = round(file_size / (1024 * 1024), 2)
                    down_mb = round(downloaded / (1024 * 1024), 2)

                    active_items.append({
                        "id": fhash,
                        "filename": clean_filename,
                        "part_file": met_file.stem,
                        "total_bytes": file_size,
                        "total_mb": f"{total_mb} MB",
                        "downloaded_bytes": downloaded,
                        "downloaded_mb": f"{down_mb} MB",
                        "progress": progress,
                        "speed": speed_text,
                        "remaining": remaining_text,
                        "sources": sources_text,
                        "status": status,
                        "is_completed": False,
                        "added_on": time.strftime("%d/%m/%Y %H:%M")
                    })
                except Exception as e:
                    logger.error(f"Error procesando {met_file}: {e}")

        # 2. Comprobar descargas completadas en Incoming
        if self.incoming_dir.exists():
            for inc in self.incoming_dir.iterdir():
                if inc.is_file() and inc.suffix.lower() in (".cbr", ".cbz", ".rar", ".zip", ".pdf", ".avi", ".mkv", ".mp4"):
                    fname = inc.name
                    if fname not in seen_filenames:
                        seen_filenames.add(fname)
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

        # 3. Añadir descargas recién inyectadas que eMule aún está inicializando en disco
        for fhash, tr_info in self._tracked_links.items():
            fname = tr_info.get("filename", "")
            if fhash not in parsed_hashes and fname not in seen_filenames:
                seen_filenames.add(fname)
                fsize = tr_info.get("total_bytes", 0)
                tot_mb = f"{round(fsize / (1024 * 1024), 2)} MB" if fsize > 0 else "Calculando..."
                active_items.append({
                    "id": fhash,
                    "filename": fname,
                    "part_file": "En cola",
                    "total_bytes": fsize,
                    "total_mb": tot_mb,
                    "downloaded_bytes": 0,
                    "downloaded_mb": "0 MB",
                    "progress": 0.0,
                    "speed": "Conectando...",
                    "remaining": "Calculando...",
                    "sources": "Conectando a KAD...",
                    "status": "Inyectado (Buscando fuentes)",
                    "is_completed": False,
                    "added_on": tr_info.get("added_time", time.strftime("%d/%m/%Y %H:%M"))
                })

        return {
            "active": active_items,
            "completed": completed_items,
            "total_active": len(active_items),
            "total_completed": len(completed_items)
        }

    def create_collection_file(self, links: List[str], collection_name: str = "descarga") -> Path:
        """
        Crea un archivo .emulecollection con los enlaces proporcionados.
        """
        clean_name = "".join(c for c in collection_name if c.isalnum() or c in (" ", "_", "-")).strip() or "descarga"
        file_path = settings.STORAGE_DIR / f"{clean_name}.emulecollection"
        with open(file_path, "w", encoding="utf-8") as f:
            for l in links:
                if l.strip():
                    f.write(f"{l.strip()}\n")
        return file_path

emule_manager = EMuleManager()

import sys
import os
import logging
from rich.console import Console
from rich.logging import RichHandler

# Redireccionar stdout/stderr nulos en modo GUI de Windows (console=False)
if sys.platform == "win32":
    if sys.stdout is None:
        try:
            sys.stdout = open(os.devnull, "w", encoding="utf-8", errors="replace")
        except Exception:
            pass
    else:
        try:
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    if sys.stderr is None:
        try:
            sys.stderr = open(os.devnull, "w", encoding="utf-8", errors="replace")
        except Exception:
            pass
    else:
        try:
            if hasattr(sys.stderr, "reconfigure"):
                sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

console = Console(file=sys.stdout, force_terminal=True, legacy_windows=False)

import collections

_log_history = collections.deque(maxlen=1000)
_memory_handler = None

class MemoryLogHandler(logging.Handler):
    """Handler en memoria para retransmitir logs a la UI y WebSocket."""
    def __init__(self):
        super().__init__()
        self.callbacks = []

    def add_callback(self, cb):
        if cb not in self.callbacks:
            self.callbacks.append(cb)

    def remove_callback(self, cb):
        if cb in self.callbacks:
            self.callbacks.remove(cb)

    def emit(self, record):
        try:
            msg = self.format(record)
            entry = {
                "timestamp": record.created,
                "level": record.levelname,
                "name": record.name,
                "message": msg
            }
            _log_history.append(entry)
            for cb in list(self.callbacks):
                try:
                    cb(entry)
                except Exception:
                    pass
        except Exception:
            pass

def get_recent_logs(limit: int = 300) -> list:
    """Devuelve los logs más recientes almacenados en memoria."""
    return list(_log_history)[-limit:]

def add_log_listener(callback):
    """Registra una función callback para recibir logs en tiempo real."""
    if _memory_handler:
        _memory_handler.add_callback(callback)

def remove_log_listener(callback):
    """Elimina una función callback registrada."""
    if _memory_handler:
        _memory_handler.remove_callback(callback)

def setup_logger(name: str = "CRG-Scraper", level: int = logging.INFO) -> logging.Logger:
    """Configura un logger enriquecido con Rich y handler de memoria."""
    global _memory_handler
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(level)
        handler = RichHandler(
            console=console,
            show_time=True,
            show_path=False,
            rich_tracebacks=True,
            markup=True
        )
        formatter = logging.Formatter("%(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)

        if _memory_handler is None:
            _memory_handler = MemoryLogHandler()
            _memory_handler.setFormatter(logging.Formatter("%(message)s"))
            _memory_handler.setLevel(logging.DEBUG)
        
        logger.addHandler(_memory_handler)
    return logger

logger = setup_logger()

import sys
import logging
from rich.console import Console
from rich.logging import RichHandler

# Asegurar codificación utf-8 en Windows stdout/stderr
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

console = Console(force_terminal=True, legacy_windows=False)

def setup_logger(name: str = "CRG-Scraper", level: int = logging.INFO) -> logging.Logger:
    """Configura un logger enriquecido con Rich."""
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
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    return logger

logger = setup_logger()

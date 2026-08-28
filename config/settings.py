import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
if getattr(sys, 'frozen', False):
    BUNDLE_DIR = Path(sys._MEIPASS)
    BASE_DIR = Path(sys.executable).parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent.parent
    BASE_DIR = BUNDLE_DIR

load_dotenv(BASE_DIR / ".env")

class Settings:
    # Rutas base
    BASE_DIR: Path = BASE_DIR
    BUNDLE_DIR: Path = BUNDLE_DIR
    STORAGE_DIR: Path = BASE_DIR / "storage"
    SESSION_FILE: Path = STORAGE_DIR / "session.json"
    EDGE_PROFILE_DIR: Path = STORAGE_DIR / "edge_profile"
    
    # Credenciales CRG
    CRG_USERNAME: str = os.getenv("CRG_USERNAME", "").strip()
    CRG_PASSWORD: str = os.getenv("CRG_PASSWORD", "").strip()
    
    # URLs de La Mansión del CRG
    BASE_URL: str = "http://lamansion-crg.net"
    FORUM_URL: str = "http://lamansion-crg.net/forum"
    LOGIN_URL: str = "http://lamansion-crg.net/forum/index.php?act=Login&CODE=01"
    SEARCH_URL: str = "http://lamansion-crg.net/forum/index.php?act=Search"
    QUICK_SEARCH_URL: str = "http://lamansion-crg.net/forum/index.php?act=Search&CODE=br"
    
    # Playwright Settings
    HEADLESS: bool = os.getenv("HEADLESS", "true").lower() in ("true", "1", "yes")
    BROWSER_CHANNEL: str = os.getenv("BROWSER_CHANNEL", "msedge").strip()
    TIMEOUT: int = int(os.getenv("TIMEOUT", "30000"))
    
    # User-Agent auténtico de Microsoft Edge en Windows 10/11
    USER_AGENT: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36 Edg/133.0.0.0"
    )

settings = Settings()
settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
settings.EDGE_PROFILE_DIR.mkdir(parents=True, exist_ok=True)

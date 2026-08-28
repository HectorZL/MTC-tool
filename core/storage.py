import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field
from datetime import datetime
from config.settings import settings
from utils.logger import logger

class TrackedComic(BaseModel):
    id: str
    title: str
    query: str
    crg_url: Optional[str] = None
    crg_count: int = 0
    crg_links: List[str] = Field(default_factory=list)
    origin_source: str = "Discord / Local"
    origin_count: int = 0
    origin_links: List[str] = Field(default_factory=list)
    downloaded_links: List[str] = Field(default_factory=list)
    auto_download: bool = True
    last_sync: str = Field(default_factory=lambda: datetime.now().isoformat())
    status: str = "idle"  # idle, searching, downloading, up_to_date, new_issues_available

class StorageManager:
    """
    Gestor de base de datos local JSON para seguimiento de cómics,
    enlaces ed2k y sincronizaciones.
    """
    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path or (settings.STORAGE_DIR / "library.json")
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.storage_path.exists():
            self._save_raw({"comics": {}, "settings": {"auto_download": True, "emule_method": "protocol"}})

    def _load_raw(self) -> Dict[str, Any]:
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error al leer storage: {e}")
            return {"comics": {}, "settings": {}}

    def _save_raw(self, data: Dict[str, Any]) -> None:
        try:
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Error al guardar storage: {e}")

    def get_all_comics(self) -> List[TrackedComic]:
        data = self._load_raw()
        comics_dict = data.get("comics", {})
        result = []
        for cid, cdata in comics_dict.items():
            try:
                result.append(TrackedComic(**cdata))
            except Exception as e:
                logger.warning(f"Error parseando comic {cid}: {e}")
        return result

    def get_comic(self, comic_id: str) -> Optional[TrackedComic]:
        data = self._load_raw()
        cdata = data.get("comics", {}).get(comic_id)
        if cdata:
            return TrackedComic(**cdata)
        return None

    def save_comic(self, comic: TrackedComic) -> None:
        data = self._load_raw()
        if "comics" not in data:
            data["comics"] = {}
        comic.last_sync = datetime.now().isoformat()
        data["comics"][comic.id] = comic.model_dump()
        self._save_raw(data)

    def delete_comic(self, comic_id: str) -> bool:
        data = self._load_raw()
        if comic_id in data.get("comics", {}):
            del data["comics"][comic_id]
            self._save_raw(data)
            return True
        return False

    def get_global_settings(self) -> Dict[str, Any]:
        data = self._load_raw()
        return data.get("settings", {"auto_download": True, "emule_method": "protocol"})

    def update_global_settings(self, new_settings: Dict[str, Any]) -> None:
        data = self._load_raw()
        settings_dict = data.get("settings", {})
        settings_dict.update(new_settings)
        data["settings"] = settings_dict
        self._save_raw(data)

storage_manager = StorageManager()

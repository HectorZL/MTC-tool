import urllib.parse
import re
from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime

class ED2KLink(BaseModel):
    raw_link: str
    filename: str
    size_bytes: int = 0
    size_mb: float = 0.0
    file_hash: str = ""
    aich_hash: Optional[str] = None
    issue_number: Optional[int] = None

    @classmethod
    def parse(cls, link: str) -> "ED2KLink":
        """
        Parsea un enlace estándar de eMule ed2k://|file|nombre|tamaño|hash|...|/
        """
        link = link.strip()
        parts = link.split("|")
        
        filename = "Desconocido"
        size_bytes = 0
        file_hash = ""
        aich_hash = None

        if len(parts) >= 5 and parts[1] == "file":
            filename = urllib.parse.unquote(parts[2])
            try:
                size_bytes = int(parts[3])
            except ValueError:
                size_bytes = 0
            file_hash = parts[4]

            # Buscar parámetros opcionales como h=AICH_HASH
            for p in parts[5:]:
                if p.startswith("h="):
                    aich_hash = p[2:]

        # Intentar extraer número de cómic / issue
        issue_match = re.search(r'(?:#|vol\.?|n[úu]m\.?|issue|\b0*)(\d{1,4})\b', filename, re.IGNORECASE)
        issue_num = int(issue_match.group(1)) if issue_match else None

        size_mb = round(size_bytes / (1024 * 1024), 2)

        return cls(
            raw_link=link,
            filename=filename,
            size_bytes=size_bytes,
            size_mb=size_mb,
            file_hash=file_hash,
            aich_hash=aich_hash,
            issue_number=issue_num
        )

class DownloadStatus(BaseModel):
    total_links: int = 0
    downloaded_links: int = 0
    pending_links: int = 0
    in_flight_links: int = 0
    last_sent_at: Optional[str] = None
    method_used: str = "protocol"

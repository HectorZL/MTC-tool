from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class ComicIssueExtraction(BaseModel):
    """
    Información extraída sobre los tomos/números de un cómic en un post de Discord.
    """
    total_count: int = 0
    highest_issue: int = 0
    issues_found: List[int] = Field(default_factory=list)
    raw_matches: List[str] = Field(default_factory=list)
    confidence: float = 0.0
    notes: Optional[str] = None

class DiscordMessageResult(BaseModel):
    """
    Representa un mensaje o publicación encontrado en el servidor de Discord.
    """
    message_id: str = ""
    channel_id: Optional[str] = None
    channel_name: Optional[str] = None
    author: Optional[str] = None
    timestamp: Optional[str] = None
    content: str = ""
    embeds_text: List[str] = Field(default_factory=list)
    attachment_urls: List[str] = Field(default_factory=list)
    message_url: Optional[str] = None
    match_score: float = 0.0

class DiscordSearchResult(BaseModel):
    """
    Resultado global de la búsqueda en Discord para un cómic específico.
    """
    query: str
    server_name: str = "Marvel Todo Comics"
    best_message: Optional[DiscordMessageResult] = None
    all_matches: List[DiscordMessageResult] = Field(default_factory=list)
    issue_info: ComicIssueExtraction = Field(default_factory=ComicIssueExtraction)
    found: bool = False

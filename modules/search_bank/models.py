from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class EntityType(str, Enum):
    CHARACTER = "character"
    EVENT = "event"
    TEAM = "team"
    IMPRINT = "imprint"
    CREATOR = "creator"
    OTHER = "other"

class ComicEntity(BaseModel):
    canonical_name: str
    aliases: List[str] = Field(default_factory=list)
    entity_type: EntityType = EntityType.CHARACTER
    publisher: Optional[str] = "Marvel"  # Marvel, DC, Image, Dark Horse, Vertigo, etc.
    description: Optional[str] = ""
    source: str = "dictionary"  # dictionary, web, custom

class QueryExpansionResult(BaseModel):
    original_query: str
    detected_entities: List[ComicEntity] = Field(default_factory=list)
    expanded_queries: List[str] = Field(default_factory=list)
    best_canonical_query: Optional[str] = None

class WebLookupResult(BaseModel):
    query: str
    found: bool = False
    canonical_name: Optional[str] = None
    aliases: List[str] = Field(default_factory=list)
    summary: Optional[str] = None
    source_url: Optional[str] = None
    publisher: Optional[str] = None

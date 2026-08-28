from typing import Optional, List
from pydantic import BaseModel, Field

class CRGSearchResult(BaseModel):
    """Modelo de datos para un resultado de búsqueda en el foro de CRG."""
    title: str = Field(description="Título del tema o cómic")
    topic_url: str = Field(description="Enlace directo al tema en el foro")
    post_url: Optional[str] = Field(default=None, description="Enlace al post inicial o específico")
    topic_id: Optional[str] = Field(default=None, description="ID numérico del tema")
    author: Optional[str] = Field(default=None, description="Usuario autor del post/aporte")
    forum_name: Optional[str] = Field(default=None, description="Subforo o categoría donde está publicado")
    replies_count: Optional[int] = Field(default=0, description="Número de respuestas")
    views_count: Optional[int] = Field(default=0, description="Número de visitas")
    match_score: float = Field(default=0.0, description="Puntuación de coincidencia difusa (0-100)")
    description: Optional[str] = Field(default=None, description="Descripción corta o extracto")

class ComicPostDetails(BaseModel):
    """Detalles extraídos del contenido del post/cómic."""
    title: str
    topic_url: str
    author: Optional[str] = None
    elinks: List[str] = Field(default_factory=list, description="Enlaces eMule (ed2k://) encontrados en el post")
    external_links: List[str] = Field(default_factory=list, description="Otros enlaces de descarga o visualización")
    cover_image_url: Optional[str] = Field(default=None, description="URL de la portada del cómic si está disponible")
    content_text: Optional[str] = Field(default=None, description="Texto explicativo del post")

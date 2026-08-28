import re
import unicodedata
from rapidfuzz import fuzz

def normalize_text(text: str) -> str:
    """Normaliza texto eliminando acentos, caracteres especiales y dobles espacios."""
    if not text:
        return ""
    # Descomponer caracteres con tildes/acentos
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    # Convertir a minúsculas y limpiar caracteres no alfanuméricos básicos
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    # Limpiar espacios repetidos
    text = re.sub(r"\s+", " ", text).strip()
    return text

def calculate_similarity(query: str, target: str) -> float:
    """
    Calcula un score ponderado de similitud entre 0.0 y 100.0.
    Combina token_set_ratio y ratio directo para tolerar reordenamientos y typos.
    """
    q_norm = normalize_text(query)
    t_norm = normalize_text(target)
    
    if not q_norm or not t_norm:
        return 0.0
        
    # Si la consulta normalizada está contenida exactamente dentro del objetivo
    if q_norm in t_norm:
        base_score = 95.0
    else:
        base_score = 0.0
        
    # Métricas de RapidFuzz
    ratio = fuzz.ratio(q_norm, t_norm)
    token_set = fuzz.token_set_ratio(q_norm, t_norm)
    partial = fuzz.partial_ratio(q_norm, t_norm)
    
    # Combinación equilibrada
    score = max(base_score, (token_set * 0.5) + (ratio * 0.3) + (partial * 0.2))
    return round(score, 2)

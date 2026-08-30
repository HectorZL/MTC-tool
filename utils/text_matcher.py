import re
import unicodedata
from typing import Optional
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

def _raw_similarity(q_norm: str, t_norm: str) -> float:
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

def calculate_similarity(query: str, target: str, use_alias_expansion: bool = True) -> float:
    """
    Calcula un score ponderado de similitud entre 0.0 y 100.0.
    Tolerante a reordenamientos, typos y alias alternativos (ej: Lobezno <-> Wolverine).
    """
    q_norm = normalize_text(query)
    t_norm = normalize_text(target)
    
    direct_score = _raw_similarity(q_norm, t_norm)
    if not use_alias_expansion or direct_score >= 95.0:
        return direct_score

    # Intentar enriquecimiento con Banco de Búsqueda
    try:
        from modules.search_bank.alias_bank import search_bank
        q_exp = search_bank.expand_query(query)
        best_score = direct_score

        for exp_q in q_exp.expanded_queries:
            exp_norm = normalize_text(exp_q)
            score = _raw_similarity(exp_norm, t_norm)
            if score > best_score:
                best_score = score
                if best_score >= 95.0:
                    break

        return round(best_score, 2)
    except Exception:
        return direct_score

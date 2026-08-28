import re
from typing import List, Set, Tuple
from modules.discord.models import ComicIssueExtraction

class DiscordComicParser:
    """
    Parser inteligente para extraer el número de tomos o issues publicados
    en los posts y mensajes del servidor de Discord de cómics.
    """

    # 1. Patrones de Rango (ej: '#01 al #04', 'Tomo 06 al Tomo 13', '#1 - #12', '01-05', 'Números 1 al 6')
    RANGE_PATTERNS = [
        re.compile(r'(?:números?|tomos?|caps?|capítulos?|issues?)?\s*#?\s*(\d{1,4})\s*(?:al|a|-|–|—|hasta)\s*(?:el\s*)?(?:número|tomo|cap|capítulo|issue)?\s*#?\s*(\d{1,4})', re.IGNORECASE),
        re.compile(r'#(\d{1,4})\s*(?:-|–|—|/)\s*#?(\d{1,4})', re.IGNORECASE),
    ]

    # 2. Patrones de Conteo Total Explícito (ej: '12 tomos', 'Total: 5 números', '4/12', '6 1ros números')
    TOTAL_PATTERNS = [
        re.compile(r'(?:total|disponibles?|publicados?|subidos?):\s*(\d{1,4})\s*(?:tomos?|números?|issues?|caps?|capítulos?)?', re.IGNORECASE),
        re.compile(r'(\d{1,4})\s*(?:1ros|primeros|primeras)?\s*(?:tomos?|números?|issues?|grapas?|cómics?|comics?|capítulos?)\s*(?:disponibles|subidos|en total|publicados)?', re.IGNORECASE),
        re.compile(r'(\d{1,4})\s*/\s*(\d{1,4})', re.IGNORECASE), # ej 4/12 -> 4 publicados de 12
    ]

    # 3. Patrones de Números Individuales / Listas (ej: '#01', '#2', 'Tomo 3', 'Nº 4', 'Cap 5', 'Cómic 6')
    ISSUE_PATTERNS = [
        re.compile(r'#(\d{1,4})\b'),
        re.compile(r'\b(?:tomo|número|num|nº|n°|issue|cap|capítulo|cómic|comic)\s*[:#.]?\s*(\d{1,4})\b', re.IGNORECASE),
    ]

    @classmethod
    def extract_issue_info(cls, text: str) -> ComicIssueExtraction:
        """
        Analiza el texto de un mensaje o hilo de Discord y determina la cantidad de tomos/issues publicados.
        """
        if not text or not text.strip():
            return ComicIssueExtraction(total_count=0, highest_issue=0, confidence=0.0)

        cleaned_text = text.strip()
        found_numbers: Set[int] = set()
        raw_matches: List[str] = []
        highest_from_range = 0
        explicit_total = 0

        # Paso 1: Comprobar Rangos (ej. '#01 al #05' o '#1 - #12')
        for pattern in cls.RANGE_PATTERNS:
            for match in pattern.finditer(cleaned_text):
                start_str, end_str = match.group(1), match.group(2)
                try:
                    start_num = int(start_str)
                    end_num = int(end_str)
                    # Filtrar años como 1985 o 2024 a menos que sean números coherentes de cómic (< 1500)
                    if 0 < start_num <= end_num and (end_num - start_num) < 500:
                        raw_matches.append(match.group(0))
                        highest_from_range = max(highest_from_range, end_num)
                        for n in range(start_num, end_num + 1):
                            found_numbers.add(n)
                except ValueError:
                    continue

        # Paso 2: Comprobar Totales Explícitos (ej. 'Total: 4 tomos', '4/12')
        for pattern in cls.TOTAL_PATTERNS:
            for match in pattern.finditer(cleaned_text):
                try:
                    num = int(match.group(1))
                    # Descartar números absurdos o años (ej. 2024)
                    if 0 < num < 1000:
                        raw_matches.append(match.group(0))
                        explicit_total = max(explicit_total, num)
                except (ValueError, IndexError):
                    continue

        # Paso 3: Extraer menciones individuales (#01, #02, Tomo 3, etc.)
        for pattern in cls.ISSUE_PATTERNS:
            for match in pattern.finditer(cleaned_text):
                try:
                    num = int(match.group(1))
                    if 0 < num < 1000:
                        raw_matches.append(match.group(0))
                        found_numbers.add(num)
                except ValueError:
                    continue

        # Paso 4: Determinar el conteo final y confianza
        sorted_issues = sorted(list(found_numbers))
        highest_issue = max(sorted_issues) if sorted_issues else 0

        if highest_from_range > 0:
            final_count = highest_from_range
            confidence = 0.95
        elif sorted_issues:
            # Si hay números secuenciales o una lista de tomos (ej. 1, 2, 3)
            final_count = max(highest_issue, len(sorted_issues))
            confidence = 0.90 if len(sorted_issues) > 1 else 0.75
        elif explicit_total > 0:
            final_count = explicit_total
            confidence = 0.85
        else:
            final_count = 0
            confidence = 0.0

        return ComicIssueExtraction(
            total_count=final_count,
            highest_issue=highest_issue,
            issues_found=sorted_issues,
            raw_matches=raw_matches,
            confidence=confidence,
            notes=f"Detectados {final_count} tomos con confianza {int(confidence * 100)}%"
        )

discord_parser = DiscordComicParser()

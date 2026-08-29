import re
from typing import List, Optional
from bs4 import BeautifulSoup
from modules.crg.models import CRGSearchResult, ComicPostDetails
from utils.text_matcher import calculate_similarity

class CRGParser:
    """
    Analizador de respuestas HTML y estructuras de La Mansión del CRG (IPB).
    """

    # IDs de temas fijos / normativas que no son aportes de cómics
    IGNORED_TOPIC_IDS = {"110414", "109282", "32666", "30202", "32667"}

    @staticmethod
    def clean_topic_url(raw_url: str, keep_st: bool = False) -> str:
        """Limpia parámetros de sesión, highlights o vistas secundarias de la URL."""
        if raw_url.startswith("/"):
            url = f"http://lamansion-crg.net{raw_url}"
        elif raw_url.startswith("index.php"):
            url = f"http://lamansion-crg.net/forum/{raw_url}"
        else:
            url = raw_url

        # Extraer ID principal de showtopic y opcionalmente st (paginación)
        match = re.search(r"showtopic=(\d+)", url)
        if match:
            topic_id = match.group(1)
            if keep_st:
                st_match = re.search(r"[?&](?:amp;)?st=(\d+)", url)
                if st_match:
                    return f"http://lamansion-crg.net/forum/index.php?showtopic={topic_id}&st={st_match.group(1)}"
            return f"http://lamansion-crg.net/forum/index.php?showtopic={topic_id}"
        return url

    @staticmethod
    def parse_search_results(html_content: str, query: str) -> List[CRGSearchResult]:
        """
        Extrae la lista de resultados de la página de búsqueda y los clasifica por relevancia.
        """
        soup = BeautifulSoup(html_content, "html.parser")
        results: List[CRGSearchResult] = []
        seen_topic_ids = set()

        # Buscar todas las filas 'tr' en las tablas de resultados
        for tr in soup.find_all("tr"):
            # Encontrar el enlace principal del tema
            # Debe contener 'showtopic=\d+' y no ser paginación, 'view=', ni javascript
            topic_link = None
            for a in tr.find_all("a", href=re.compile(r"showtopic=\d+")):
                href = a.get("href", "")
                text = a.get_text().strip()

                # Descartar enlaces de paginación, getlastpost, getnewpost
                if any(k in href for k in ["view=getlastpost", "view=getnewpost", "st=", "start="]):
                    continue
                if not text or text.isdigit() or text.startswith("»") or text.lower().startswith("último"):
                    continue

                topic_link = a
                break

            if not topic_link:
                continue

            raw_href = topic_link.get("href", "")
            title = topic_link.get_text().strip()

            # Extraer topic_id
            topic_id_match = re.search(r"showtopic=(\d+)", raw_href)
            if not topic_id_match:
                continue

            topic_id = topic_id_match.group(1)
            if topic_id in CRGParser.IGNORED_TOPIC_IDS or topic_id in seen_topic_ids:
                continue
            seen_topic_ids.add(topic_id)

            clean_url = CRGParser.clean_topic_url(raw_href)

            # Subforo / Categoría
            forum_name = None
            forum_link = tr.find("a", href=re.compile(r"showforum=\d+"))
            if forum_link:
                forum_name = forum_link.get_text().strip()

            # Autor del aporte
            author = None
            user_link = tr.find("a", href=re.compile(r"showuser=\d+"))
            if user_link:
                author = user_link.get_text().strip()

            # Descripción corta o subtítulo (ej: DC Panini SC...)
            description = None
            desc_elem = tr.find(class_=re.compile(r"desc|subtext"))
            if desc_elem:
                desc_text = desc_elem.get_text().strip()
                if desc_text and not desc_text.isdigit():
                    description = desc_text

            # Calcular score de coincidencia difusa con la consulta buscada
            score = calculate_similarity(query, title)

            results.append(
                CRGSearchResult(
                    title=title,
                    topic_url=clean_url,
                    post_url=clean_url,
                    topic_id=topic_id,
                    author=author,
                    forum_name=forum_name,
                    match_score=score,
                    description=description,
                )
            )

        # Ordenar por score de mayor a menor
        results.sort(key=lambda r: r.match_score, reverse=True)
        return results

    @staticmethod
    def parse_post_details(html_content: str, topic_url: str) -> ComicPostDetails:
        """
        Extrae los detalles específicos de un post (elinks de eMule, portada, texto),
        eliminando firmas de usuario para evitar enlaces no relacionados.
        """
        soup = BeautifulSoup(html_content, "html.parser")
        
        # Eliminar todas las firmas de los usuarios para evitar capturar enlaces ajenos
        for sig in soup.find_all(class_=re.compile(r"signature|sig", re.IGNORECASE)):
            sig.decompose()

        # Título
        title = ""
        title_tag = soup.find("title")
        if title_tag:
            title = title_tag.get_text().replace("La mansión del CRG", "").strip(" -|()")
            
        # Extraer enlaces ed2k://
        elinks = []
        seen_hashes = set()

        def add_elink(link_str: str):
            if not link_str or not link_str.strip():
                return
            clean_l = link_str.strip()
            # Extraer hash eD2K si está presente para deduplicar con precisión
            hash_match = re.search(r"ed2k://\|file\|[^|]+\|\d+\|([a-fA-F0-9]{32})", clean_l)
            if hash_match:
                h = hash_match.group(1).upper()
                if h not in seen_hashes:
                    seen_hashes.add(h)
                    elinks.append(clean_l)
            else:
                if clean_l not in elinks:
                    elinks.append(clean_l)

        for a in soup.find_all("a", href=re.compile(r"^ed2k://", re.IGNORECASE)):
            href = a.get("href")
            if href:
                add_elink(href)

        # Buscar elinks en texto plano o atributos onclick/copyToClipboard dentro de los cuerpos de mensajes
        clean_soup_html = str(soup)
        for text_match in re.findall(r"ed2k://\|file\|[^|\s\"'<>]+\|\d+\|[a-fA-F0-9]{32}\|/?", clean_soup_html):
            add_elink(text_match)

        # Enlaces externos (Mega, Drive, Mediafire, etc.)
        external_links = []
        ext_patterns = re.compile(
            r"https?://(?:mega\.nz|drive\.google\.com|mediafire\.com|1fichier\.com|pixeldrain\.com)/[^\s\"'<>]+",
            re.IGNORECASE
        )
        for link in ext_patterns.findall(clean_soup_html):
            if link not in external_links:
                external_links.append(link)

        # Portada (primera imagen relevante en el cuerpo del mensaje)
        cover_image = None
        post_body = soup.find(class_=re.compile(r"postcolor|entry-content|post-body"))
        if post_body:
            img = post_body.find("img")
            if img and img.get("src") and not any(icon in img.get("src", "") for icon in ["emoticons", "smiles", "iconos", "rotulos"]):
                cover_image = img.get("src")

        return ComicPostDetails(
            title=title or "Cómic CRG",
            topic_url=CRGParser.clean_topic_url(topic_url),
            elinks=elinks,
            external_links=external_links,
            cover_image_url=cover_image,
            content_text=post_body.get_text(separator="\n").strip() if post_body else None
        )

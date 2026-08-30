import os
import subprocess
import asyncio
from pathlib import Path
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from modules.crg.scraper import CRGScraper
from modules.discord.scraper import DiscordScraper
from modules.emule.manager import emule_manager
from modules.comparator.comparator import comparator, ComparisonResult
from core.storage import storage_manager, TrackedComic
from utils.logger import logger
from config.settings import settings

TEMPLATES_DIR = settings.BUNDLE_DIR / "ui" / "templates"
STATIC_DIR = settings.BUNDLE_DIR / "ui" / "static"

app = FastAPI(title="MTC-P - Comic Hub & eMule Manager", version="1.0.0")

# Montar archivos estáticos y plantillas
STATIC_DIR.mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "css").mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "js").mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "img").mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Modelos de Request
class SearchRequest(BaseModel):
    query: str
    limit: int = 10

class DiscordSearchRequest(BaseModel):
    query: str
    server_name: Optional[str] = None

class DetailsRequest(BaseModel):
    topic_url: str
    comic_title: Optional[str] = None
    origin_count: Optional[int] = None
    origin_source: Optional[str] = "Discord"
    fetch_discord: bool = False

class DownloadRequest(BaseModel):
    links: List[str]
    comic_id: Optional[str] = None
    comic_title: Optional[str] = "descarga"
    method: str = "collection"

class TrackRequest(BaseModel):
    id: str
    title: str
    query: str
    crg_url: str
    origin_count: int
    crg_count: int
    crg_links: List[str]

@app.get("/", response_class=HTMLResponse)
async def serve_index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.post("/api/discord/search")
def api_discord_search(req: DiscordSearchRequest):
    """Busca un cómic en el servidor de Discord Marvel Todo Comics y extrae el conteo de tomos."""
    query = req.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="La consulta no puede estar vacía.")

    if not DiscordSessionManager.is_session_saved() and not settings.DISCORD_EMAIL:
        return JSONResponse(status_code=401, content={
            "success": False,
            "error": "discord_auth_required",
            "message": "No hay sesión activa de Discord guardada. Por favor inicia sesión primero en Cuentas."
        })

    logger.info(f"UI Discord Search Request: '{query}'")
    try:
        with DiscordScraper() as scraper:
            result = scraper.search_comic_in_server(query, server_name=req.server_name)
        return {"success": True, "result": result.model_dump()}
    except Exception as e:
        logger.error(f"Error en búsqueda Discord: {e}")
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/search")
def api_search(req: SearchRequest):
    """Ejecuta una búsqueda en CRG con Playwright silencioso y fuzzy matching."""
    query = req.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="La consulta no puede estar vacía.")

    if not settings.CRG_USERNAME or not settings.CRG_PASSWORD:
        return JSONResponse(status_code=401, content={
            "success": False,
            "error": "crg_auth_required",
            "message": "Debes configurar tu usuario y contraseña de La Mansión del CRG en la sección de Cuentas para poder buscar."
        })

    logger.info(f"UI Search Request: '{query}'")
    try:
        with CRGScraper() as scraper:
            results = scraper.search(query, max_results=req.limit)
        return {"success": True, "results": [r.model_dump() for r in results]}
    except Exception as e:
        logger.error(f"Error en búsqueda: {e}")
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/details")
def api_details(req: DetailsRequest):
    """Extrae enlaces e información completa del post de CRG y compara con el origen."""
    topic_url = req.topic_url.strip()
    if not topic_url:
        raise HTTPException(status_code=400, detail="La URL del tema es requerida.")

    logger.info(f"UI Details Request: {topic_url}")
    try:
        with CRGScraper() as scraper:
            post_details = scraper.get_post_details(topic_url)

        if not post_details:
            return JSONResponse(status_code=404, content={"success": False, "error": "No se pudo extraer el post."})

        origin_count = req.origin_count
        discord_info = None

        # Si se solicita consultar Discord o no hay conteo
        if req.fetch_discord and origin_count is None:
            try:
                comic_title_search = req.comic_title or post_details.title
                with DiscordScraper() as d_scraper:
                    d_result = d_scraper.search_comic_in_server(comic_title_search)
                    if d_result.found and d_result.issue_info.total_count > 0:
                        origin_count = d_result.issue_info.total_count
                        best_msg = d_result.best_message
                        discord_info = {
                            "server_name": d_result.server_name,
                            "channel": best_msg.channel_name if best_msg else None,
                            "author": best_msg.author if best_msg else None,
                            "snippet": best_msg.content[:200] if best_msg else "",
                            "tomos_detectados": origin_count
                        }
            except Exception as ex:
                logger.debug(f"Nota extrayendo de Discord: {ex}")

        if origin_count is None:
            origin_count = 0

        # Realizar comparación
        comp_result = comparator.compare(
            comic_title=req.comic_title or post_details.title,
            crg_raw_links=post_details.elinks,
            origin_count_override=origin_count,
            origin_source=req.origin_source or "Discord",
            discord_info=discord_info
        )

        return {
            "success": True,
            "post": post_details.model_dump(),
            "comparison": comp_result.model_dump()
        }
    except Exception as e:
        logger.error(f"Error extrayendo detalles: {e}")
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

@app.post("/api/download")
async def api_download(req: DownloadRequest, background_tasks: BackgroundTasks):
    """Envía los enlaces ed2k automáticamente a eMule en segundo plano."""
    if not req.links:
        raise HTTPException(status_code=400, detail="No se enviaron enlaces para descargar.")

    logger.info(f"UI Download Request: {len(req.links)} enlaces con método {req.method}")
    
    result = emule_manager.send_links(
        req.links,
        method=req.method,
        comic_title=req.comic_title or "descarga"
    )

    # Actualizar estado en storage si se provee comic_id
    if req.comic_id:
        comic = storage_manager.get_comic(req.comic_id)
        if comic:
            for l in req.links:
                if l not in comic.downloaded_links:
                    comic.downloaded_links.append(l)
            comic.status = "downloading"
            storage_manager.save_comic(comic)

    return {
        "success": result["success"],
        "sent_count": result["sent_count"],
        "collection_file": result.get("collection_file"),
        "message": f"Se han enviado {result['sent_count']} enlaces a eMule silenciosamente."
    }

@app.get("/api/library")
async def api_get_library():
    """Obtiene la lista de cómics guardados y en seguimiento."""
    comics = storage_manager.get_all_comics()
    return {"success": True, "comics": [c.model_dump() for c in comics]}

@app.post("/api/library/save")
async def api_save_to_library(req: TrackRequest):
    """Guarda o actualiza un cómic en la biblioteca local."""
    comic = TrackedComic(
        id=req.id,
        title=req.title,
        query=req.query,
        crg_url=req.crg_url,
        origin_count=req.origin_count,
        crg_count=req.crg_count,
        crg_links=req.crg_links,
        status="up_to_date" if req.origin_count >= req.crg_count else "new_issues_available"
    )
    storage_manager.save_comic(comic)
    return {"success": True, "comic": comic.model_dump()}

@app.delete("/api/library/{comic_id}")
async def api_delete_from_library(comic_id: str):
    """Elimina un cómic del seguimiento."""
    success = storage_manager.delete_comic(comic_id)
    return {"success": success}

@app.get("/api/emule/engine")
async def api_emule_engine():
    """Obtiene el estado del motor eMule Portable autocontenido."""
    from modules.emule.installer import emule_installer
    return {
        "success": True,
        "is_installed": emule_installer.is_installed(),
        "exe_path": str(emule_installer.exe_path),
        "incoming_dir": str(emule_installer.incoming_dir),
        "temp_dir": str(emule_installer.temp_dir)
    }

@app.post("/api/emule/setup")
async def api_emule_setup():
    """Aprovisiona automáticamente el motor eMule Portable."""
    from modules.emule.installer import emule_installer
    loop = asyncio.get_event_loop()
    success = await loop.run_in_executor(None, emule_installer.install)
    return {"success": success, "is_installed": emule_installer.is_installed()}

@app.post("/api/emule/open")
def api_emule_open():
    """Devuelve la ruta del ejecutable de eMule y su estado."""
    from modules.emule.installer import emule_installer
    exe = str(emule_installer.exe_path.resolve()) if emule_installer.exe_path.exists() else ""
    is_running = False
    try:
        import psutil
        for p in psutil.process_iter(['name']):
            if p.info['name'] and 'emule' in p.info['name'].lower():
                is_running = True
                break
    except Exception:
        pass
    return {"success": True, "exe_path": exe, "is_running": is_running}

class OpenFileRequest(BaseModel):
    filename: str

@app.get("/api/downloads/status")
async def api_downloads_status():
    """Devuelve el estado de descargas activas y completadas de eMule en tiempo real."""
    status_data = emule_manager.get_downloads_status()
    return {
        "success": True,
        "active": status_data.get("active", []),
        "completed": status_data.get("completed", []),
        "total_active": status_data.get("total_active", 0),
        "total_completed": status_data.get("total_completed", 0)
    }

@app.post("/api/emule/open-file")
def api_emule_open_file(req: OpenFileRequest):
    """Abre un cómic descargado en el lector predeterminado de Windows."""
    success = emule_manager.open_file(req.filename)
    return {"success": success, "filename": req.filename}

@app.post("/api/emule/open-folder")
def api_emule_open_folder():
    """Abre la carpeta de descargas en el explorador de Windows."""
    from modules.emule.installer import emule_installer
    folder = emule_installer.incoming_dir
    folder.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        try:
            os.startfile(str(folder.resolve()))
        except Exception:
            subprocess.Popen(["explorer.exe", str(folder.resolve())])
    return {"success": True, "folder": str(folder.resolve())}

@app.get("/api/settings")
async def api_get_settings():
    return {"success": True, "settings": storage_manager.get_global_settings()}

@app.post("/api/settings")
async def api_update_settings(new_settings: Dict[str, Any]):
    storage_manager.update_global_settings(new_settings)
    return {"success": True, "settings": storage_manager.get_global_settings()}

# --- Logs y Autenticación ---
from utils.logger import get_recent_logs
from modules.discord.session import DiscordSessionManager

@app.get("/api/logs")
async def api_get_logs(limit: int = 200):
    """Devuelve los logs más recientes del sistema."""
    logs = get_recent_logs(limit)
    return {"success": True, "logs": logs}

class CRGAuthSaveRequest(BaseModel):
    username: str
    password: str

class DiscordAuthSaveRequest(BaseModel):
    email: str
    password: str
    server_name: Optional[str] = "TODO COMICS 🍃"
    server_id: Optional[str] = "977358920702119997"

@app.get("/api/auth/status")
async def api_get_auth_status():
    """Devuelve el estado de configuración y sesión de CRG y Discord."""
    return {
        "success": True,
        "crg": {
            "configured": bool(settings.CRG_USERNAME and settings.CRG_PASSWORD),
            "username": settings.CRG_USERNAME
        },
        "discord": {
            "configured": bool(settings.DISCORD_EMAIL),
            "email": settings.DISCORD_EMAIL,
            "session_active": DiscordSessionManager.is_session_saved(),
            "server_name": settings.DISCORD_SERVER_NAME,
            "server_id": settings.DISCORD_SERVER_ID
        }
    }

def _update_env_vars(new_vars: dict):
    env_path = Path(".env")
    lines = []
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

    keys_present = set()
    new_lines = []
    for line in lines:
        line_str = line.strip()
        if line_str and not line_str.startswith("#") and "=" in line_str:
            k, _ = line_str.split("=", 1)
            k = k.strip()
            if k in new_vars:
                new_lines.append(f"{k}={new_vars[k]}\n")
                keys_present.add(k)
                continue
        new_lines.append(line)

    for k, v in new_vars.items():
        if k not in keys_present:
            new_lines.append(f"{k}={v}\n")

    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

@app.post("/api/auth/crg/save")
async def api_save_crg_auth(req: CRGAuthSaveRequest):
    _update_env_vars({"CRG_USERNAME": req.username, "CRG_PASSWORD": req.password})
    settings.CRG_USERNAME = req.username
    settings.CRG_PASSWORD = req.password
    return {"success": True, "message": "Credenciales de CRG actualizadas"}

@app.post("/api/auth/discord/save")
async def api_save_discord_auth(req: DiscordAuthSaveRequest):
    _update_env_vars({
        "DISCORD_EMAIL": req.email,
        "DISCORD_PASSWORD": req.password,
        "DISCORD_SERVER_NAME": req.server_name or "TODO COMICS 🍃",
        "DISCORD_SERVER_ID": req.server_id or "977358920702119997"
    })
    settings.DISCORD_EMAIL = req.email
    settings.DISCORD_PASSWORD = req.password
    return {"success": True, "message": "Credenciales de Discord actualizadas"}

# --- Banco de Búsqueda & Diccionario de Cómics ---
from modules.search_bank.alias_bank import search_bank
from modules.search_bank.web_lookup import web_lookup
from modules.search_bank.models import ComicEntity

class SearchBankExpandRequest(BaseModel):
    query: str

class SearchBankWebLookupRequest(BaseModel):
    query: str

class CustomAliasRequest(BaseModel):
    canonical_name: str
    alias: str
    entity_type: Optional[str] = "character"
    publisher: Optional[str] = "Marvel"
    description: Optional[str] = ""

class CustomAliasDeleteRequest(BaseModel):
    canonical_name: str
    alias: str

@app.get("/api/search_bank/entities")
def api_get_search_bank_entities(query: Optional[str] = None, entity_type: Optional[str] = None, limit: int = 50):
    """Devuelve las entidades y alias registrados en el banco de búsqueda."""
    if query:
        entities = search_bank.search_entities(query, limit=limit)
    else:
        entities = search_bank.get_all_entities(entity_type=entity_type)[:limit]
    return {
        "success": True,
        "total": len(entities),
        "entities": [e.model_dump() for e in entities]
    }

@app.post("/api/search_bank/expand")
def api_expand_search_bank_query(req: SearchBankExpandRequest):
    """Expande una consulta con alias y traducciones en español e inglés."""
    q = req.query.strip()
    if not q:
        raise HTTPException(status_code=400, detail="La consulta no puede estar vacía.")
    res = search_bank.expand_query(q)
    return {
        "success": True,
        "result": res.model_dump()
    }

@app.post("/api/search_bank/web_lookup")
def api_web_lookup_alias(req: SearchBankWebLookupRequest):
    """Busca en la web (Wikipedia ES/EN) alias y traducciones de un personaje o evento."""
    q = req.query.strip()
    if not q:
        raise HTTPException(status_code=400, detail="El término de búsqueda no puede estar vacío.")
    res = web_lookup.search_online(q)
    return {
        "success": True,
        "result": res.model_dump()
    }

@app.post("/api/search_bank/custom")
def api_add_custom_alias(req: CustomAliasRequest):
    """Guarda un nuevo alias personalizado."""
    success = search_bank.add_custom_alias(
        canonical_name=req.canonical_name,
        alias=req.alias,
        entity_type=req.entity_type or "character",
        publisher=req.publisher or "Marvel",
        description=req.description or ""
    )
    return {"success": success, "message": f"Alias '{req.alias}' guardado para '{req.canonical_name}'"}

@app.post("/api/search_bank/custom/delete")
def api_delete_custom_alias(req: CustomAliasDeleteRequest):
    """Elimina un alias personalizado guardado."""
    success = search_bank.remove_custom_alias(req.canonical_name, req.alias)
    return {"success": success, "message": f"Alias '{req.alias}' eliminado"}


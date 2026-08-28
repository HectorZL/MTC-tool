# MTC-P | Gestor Automático de Cómics, Comparador & eMule Engine

Plataforma inteligente en Python con motor de automatización silencioso (**Playwright con Microsoft Edge nativo**), comparador de estados (**Discord/Local vs CRG**), gestor de descargas automáticas para **eMule** e interfaz gráfica moderna de escritorio (**FastAPI + Web UI / PyWebView**).

---

## 🚀 Características Principales

- **Interfaz Gráfica Moderna (UI Desktop / Web)**: 
  - Fiel al diseño de flujo de trabajo: Barra de búsqueda superior, ficha de origen/Discord (ej. 12 tomos) y módulo CRG en vivo (15 tomos) con badge comparador **`12 ➔ 15 (+3 nuevos)`**.
  - Modo oscuro, glassmorphism, micro-animaciones y soporte para ventana nativa de escritorio con `pywebview`.
- **Gestor Automático eMule en Segundo Plano**:
  - Inyección silenciosa y transparente de enlaces `ed2k://` a eMule mediante protocolo de Windows, CLI o API WebServer sin interrumpir al usuario.
  - Soporte para auto-descarga inmediata al detectar nuevos tomos.
- **Scraping Silencioso con Huella Nativa de Microsoft Edge**:
  - Utiliza el canal oficial de **Microsoft Edge** (`msedge`) en modo headless con perfil persistente en `storage/edge_profile/`.
  - Auto-bypass transparente de pantallas de bienvenida, avisos legales (*"Acepto, quiero entrar"*) y cookies.
- **Fuzzy Matching Inteligente**:
  - Descomposición de términos y tolerancia a errores de escritura (por ejemplo, `absoloute woonder woman` detecta con >94% de precisión `Absolute Wonder Woman`).
- **Persistencia y Biblioteca**:
  - Guarda el historial, cómics en seguimiento y estados de descarga en `storage/library.json`.

---

## 📁 Estructura del Proyecto

```
MTC-P/
├── config/
│   └── settings.py          # Configuración global, variables de entorno y URLs
├── core/
│   ├── browser.py           # Gestor de Microsoft Edge (stealth, persistencia y auto-bypass)
│   ├── session.py           # Gestión de autenticación en CRG
│   └── storage.py           # Base de datos local JSON para seguimiento de biblioteca
├── modules/
│   ├── crg/
│   │   ├── models.py        # Modelos Pydantic (CRGSearchResult, ComicPostDetails)
│   │   ├── parser.py        # Extracción y ranking difuso
│   │   └── scraper.py       # Scraper resiliente con búsqueda descompuesta
│   ├── emule/
│   │   ├── models.py        # Modelos ED2KLink y DownloadStatus
│   │   ├── installer.py     # Aprovisionador autónomo de eMule Portable + KAD
│   │   └── manager.py       # Gestor silencioso de descargas eMule
│   └── comparator/
│       └── comparator.py    # Comparador inteligente de versiones (Discord vs CRG)
├── ui/
│   ├── app.py               # Lanzador de la aplicación de escritorio
│   ├── server.py            # Backend FastAPI y API REST
│   ├── templates/
│   │   └── index.html       # Interfaz visual basada en el boceto
│   └── static/
│       ├── css/style.css    # Estilos modernos con tema oscuro y glassmorphism
│       └── js/app.js        # Lógica reactiva y triggers de descarga
├── storage/                 # Perfil persistente de Edge y sesiones
├── tests/                   # Suite completa de pruebas unitarias
├── cli.py                   # CLI interactivo con subcomandos
├── main.py                  # API de alto nivel en Python
└── requirements.txt         # Dependencias del proyecto
```

---

## ⚡ Instalación

```bash
pip install -r requirements.txt
playwright install chromium
```

---

## 🖥️ Cómo Ejecutar la Interfaz Gráfica (UI)

Puedes iniciar la interfaz como aplicación de escritorio nativa o abrirla en el navegador:

```bash
# Lanzar la aplicación gráfica de escritorio
python cli.py ui

# O directamente mediante el módulo de la app
python -m ui.app

# Para forzar la apertura en el navegador predeterminado
python cli.py ui --browser
```

---

## 💻 Uso desde la Consola (CLI)

### 1. Búsqueda con Corrección de Errores
```bash
python cli.py search "absoloute woonder woman"
```

### 2. Modo Solo Enlace Limpio
```bash
python cli.py search "absoloute woonder woman" --link-only
# Salida: http://lamansion-crg.net/forum/index.php?showtopic=110657
```

### 3. Comparador Discord vs CRG (Boceto MTC-P)
```bash
python cli.py compare "absoloute woonder woman" --origin-count 12
```

### 4. Comparar y Descargar Automáticamente a eMule
```bash
python cli.py compare "absoloute woonder woman" --origin-count 12 --auto-download
```

### 5. Extraer Detalles y Todos los Enlaces eMule
```bash
python cli.py details "http://lamansion-crg.net/forum/index.php?showtopic=110657"
```

### 6. Aprovisionar / Actualizar Motor eMule Portable y Nodos KAD
```bash
python cli.py emule-setup
```

---

## 🧪 Ejecución de Pruebas Unitarias

```bash
python -m unittest discover -s tests
```
*(12 pruebas pasando satisfactoriamente: Scraper, Parser, Fuzzy Matcher, eMule Manager, Storage, Comparator y API Server).*

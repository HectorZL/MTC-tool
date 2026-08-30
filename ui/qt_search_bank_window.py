import os
from typing import List, Optional
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame, QMessageBox, QProgressBar, QTextEdit,
    QComboBox, QTabWidget, QSplitter
)

from modules.search_bank.alias_bank import search_bank
from modules.search_bank.web_lookup import web_lookup
from modules.search_bank.models import ComicEntity, EntityType, WebLookupResult
from utils.logger import logger

class WebLookupWorker(QThread):
    finished = pyqtSignal(object) # WebLookupResult
    error = pyqtSignal(str)

    def __init__(self, query: str):
        super().__init__()
        self.query = query

    def run(self):
        try:
            res = web_lookup.search_online(self.query)
            self.finished.emit(res)
        except Exception as e:
            self.error.emit(str(e))

class MTCSearchBankWindow(QMainWindow):
    """
    Ventana dedicada para explorar el Banco de Búsqueda, Diccionario de Personajes y Eventos,
    y realizar búsquedas de alias en la web.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📚 Banco de Búsqueda & Diccionario de Cómics | MTC-P")
        self.resize(950, 680)
        self.setMinimumSize(800, 550)

        self.web_worker: Optional[WebLookupWorker] = None
        self._init_ui()
        self._load_entities_table()

    def _init_ui(self):
        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header
        header = QFrame()
        header.setStyleSheet("""
            QFrame {
                background: rgba(15, 23, 42, 0.85);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 10px 14px;
            }
        """)
        h_layout = QHBoxLayout(header)
        lbl_icon = QLabel("📚")
        lbl_icon.setStyleSheet("font-size: 24px;")
        h_layout.addWidget(lbl_icon)

        h_vbox = QVBoxLayout()
        lbl_title = QLabel("Banco de Búsqueda & Diccionario de Cómics")
        lbl_title.setStyleSheet("font-size: 16px; font-weight: 800; color: #ffffff;")
        lbl_sub = QLabel("Mapeo bidireccional de alias (Lobezno ⟷ Wolverine), eventos, equipos y resolución web online")
        lbl_sub.setStyleSheet("font-size: 11px; color: #94a3b8;")
        h_vbox.addWidget(lbl_title)
        h_vbox.addWidget(lbl_sub)
        h_layout.addLayout(h_vbox)
        layout.addWidget(header)

        # Tabs Principales
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # Tab 1: Diccionario y Explorador
        tab_dict = QWidget()
        dict_layout = QVBoxLayout(tab_dict)
        dict_layout.setContentsMargins(10, 10, 10, 10)
        dict_layout.setSpacing(10)

        # Barra de Filtrado
        filter_bar = QHBoxLayout()
        self.input_search = QLineEdit()
        self.input_search.setPlaceholderText("🔍 Filtrar por nombre, alias o término (ej: Lobezno, Guerra Civil, Spiderman)...")
        self.input_search.textChanged.connect(self._on_search_text_changed)
        filter_bar.addWidget(self.input_search)

        self.cb_filter_type = QComboBox()
        self.cb_filter_type.addItems(["Todos los tipos", "Personajes", "Eventos", "Equipos", "Líneas / Imprints"])
        self.cb_filter_type.currentIndexChanged.connect(self._on_search_text_changed)
        filter_bar.addWidget(self.cb_filter_type)

        btn_reload = QPushButton("🔄 Recargar")
        btn_reload.clicked.connect(self._reload_data)
        filter_bar.addWidget(btn_reload)
        dict_layout.addLayout(filter_bar)

        # Splitter Tabla / Detalles
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Tabla de Entidades
        self.table_entities = QTableWidget()
        self.table_entities.setColumnCount(4)
        self.table_entities.setHorizontalHeaderLabels(["Nombre Canónico", "Tipo", "Editorial", "Alias Registrados"])
        self.table_entities.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.table_entities.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_entities.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_entities.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table_entities.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table_entities.itemSelectionChanged.connect(self._on_entity_selected)
        splitter.addWidget(self.table_entities)

        # Panel Lateral de Detalles
        detail_panel = QFrame()
        detail_panel.setStyleSheet("""
            QFrame {
                background: rgba(30, 41, 59, 0.7);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 12px;
            }
        """)
        d_layout = QVBoxLayout(detail_panel)
        d_layout.setSpacing(8)

        self.lbl_detail_name = QLabel("Selecciona un personaje o evento")
        self.lbl_detail_name.setStyleSheet("font-size: 15px; font-weight: 800; color: #38bdf8;")
        d_layout.addWidget(self.lbl_detail_name)

        self.lbl_detail_pub = QLabel("")
        self.lbl_detail_pub.setStyleSheet("color: #a5b4fc; font-weight: 600;")
        d_layout.addWidget(self.lbl_detail_pub)

        lbl_alias_title = QLabel("Todos los alias e identidades:")
        lbl_alias_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #e2e8f0; margin-top: 6px;")
        d_layout.addWidget(lbl_alias_title)

        self.txt_detail_aliases = QTextEdit()
        self.txt_detail_aliases.setReadOnly(True)
        self.txt_detail_aliases.setStyleSheet("background: rgba(15, 23, 42, 0.6); color: #f8fafc;")
        d_layout.addWidget(self.txt_detail_aliases)

        lbl_desc_title = QLabel("Descripción / Contexto:")
        lbl_desc_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #e2e8f0; margin-top: 6px;")
        d_layout.addWidget(lbl_desc_title)

        self.txt_detail_desc = QTextEdit()
        self.txt_detail_desc.setReadOnly(True)
        self.txt_detail_desc.setStyleSheet("background: rgba(15, 23, 42, 0.6); color: #94a3b8;")
        d_layout.addWidget(self.txt_detail_desc)

        splitter.addWidget(detail_panel)
        splitter.setSizes([550, 350])
        dict_layout.addWidget(splitter)

        self.tabs.addTab(tab_dict, "📖 Diccionario de Cómics")

        # Tab 2: Búsqueda Web de Alias
        tab_web = QWidget()
        web_layout = QVBoxLayout(tab_web)
        web_layout.setContentsMargins(14, 14, 14, 14)
        web_layout.setSpacing(12)

        web_desc = QLabel(
            "🌐 Si buscas un personaje o saga poco común que no esté en el diccionario local, "
            "esta herramienta consulta Wikipedia ES/EN y bases abiertas para descubrir sus títulos y alias traducidos."
        )
        web_desc.setWordWrap(True)
        web_desc.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        web_layout.addWidget(web_desc)

        w_search_bar = QHBoxLayout()
        self.input_web_query = QLineEdit()
        self.input_web_query.setPlaceholderText("Nombre del personaje o evento a buscar online (ej: Moon Knight, Masacre, El Castigador)...")
        self.input_web_query.returnPressed.connect(self._start_web_lookup)
        w_search_bar.addWidget(self.input_web_query)

        self.btn_web_search = QPushButton("🚀 Buscar en la Web")
        self.btn_web_search.setStyleSheet("""
            background: #6366f1;
            color: white;
            font-weight: 700;
            padding: 8px 16px;
            border-radius: 6px;
        """)
        self.btn_web_search.clicked.connect(self._start_web_lookup)
        w_search_bar.addWidget(self.btn_web_search)
        web_layout.addLayout(w_search_bar)

        self.web_progress = QProgressBar()
        self.web_progress.setVisible(False)
        web_layout.addWidget(self.web_progress)

        self.web_results_box = QTextEdit()
        self.web_results_box.setReadOnly(True)
        self.web_results_box.setStyleSheet("background: rgba(15, 23, 42, 0.7); color: #f8fafc; font-size: 13px; padding: 10px;")
        web_layout.addWidget(self.web_results_box)

        self.tabs.addTab(tab_web, "🌐 Búsqueda Web Online")

        # Tab 3: Probador de Expansión de Consultas
        tab_tester = QWidget()
        test_layout = QVBoxLayout(tab_tester)
        test_layout.setContentsMargins(14, 14, 14, 14)
        test_layout.setSpacing(12)

        test_desc = QLabel(
            "⚡ Prueba cómo el motor de búsqueda transforma y expande una consulta de cómic compleja "
            "para encontrar los temas en La Mansión del CRG y Discord."
        )
        test_desc.setWordWrap(True)
        test_desc.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        test_layout.addWidget(test_desc)

        t_bar = QHBoxLayout()
        self.input_test_query = QLineEdit()
        self.input_test_query.setPlaceholderText("Escribe una búsqueda compuesta (ej: lobezno arma x, patrulla x dinastia de m)...")
        self.input_test_query.textChanged.connect(self._test_query_expansion)
        t_bar.addWidget(self.input_test_query)
        test_layout.addLayout(t_bar)

        self.test_output = QTextEdit()
        self.test_output.setReadOnly(True)
        self.test_output.setStyleSheet("background: rgba(15, 23, 42, 0.7); color: #38bdf8; font-family: monospace; font-size: 13px;")
        test_layout.addWidget(self.test_output)

        self.tabs.addTab(tab_tester, "⚡ Probador de Expansiones")

    def _reload_data(self):
        search_bank.load_dictionary()
        self._load_entities_table()

    def _on_search_text_changed(self):
        self._load_entities_table()

    def _load_entities_table(self):
        query = self.input_search.text().strip()
        type_idx = self.cb_filter_type.currentIndex()

        type_map = {
            1: "character",
            2: "event",
            3: "team",
            4: "imprint"
        }
        filter_type = type_map.get(type_idx)

        if query:
            entities = search_bank.search_entities(query, limit=100)
            if filter_type:
                entities = [e for e in entities if e.entity_type == filter_type]
        else:
            entities = search_bank.get_all_entities(entity_type=filter_type)

        self.table_entities.setRowCount(len(entities))
        for row, entity in enumerate(entities):
            item_canon = QTableWidgetItem(entity.canonical_name)
            item_canon.setData(Qt.ItemDataRole.UserRole, entity)

            type_labels = {
                "character": "👤 Personaje",
                "event": "💥 Evento/Saga",
                "team": "🛡️ Equipo",
                "imprint": "🏷️ Línea/Sello",
                "creator": "✍️ Creador"
            }
            item_type = QTableWidgetItem(type_labels.get(entity.entity_type, entity.entity_type))
            item_pub = QTableWidgetItem(f"{entity.publisher or 'Marvel'}")
            item_aliases = QTableWidgetItem(", ".join(entity.aliases))

            self.table_entities.setItem(row, 0, item_canon)
            self.table_entities.setItem(row, 1, item_type)
            self.table_entities.setItem(row, 2, item_pub)
            self.table_entities.setItem(row, 3, item_aliases)

    def _on_entity_selected(self):
        selected_rows = self.table_entities.selectedItems()
        if not selected_rows:
            return
        entity_item = self.table_entities.item(selected_rows[0].row(), 0)
        if not entity_item:
            return
        entity: ComicEntity = entity_item.data(Qt.ItemDataRole.UserRole)
        if not entity:
            return

        self.lbl_detail_name.setText(entity.canonical_name)
        self.lbl_detail_pub.setText(f"Editorial: {entity.publisher} | Tipo: {entity.entity_type.upper()}")
        self.txt_detail_aliases.setPlainText("\n".join(f"• {a}" for a in entity.aliases))
        self.txt_detail_desc.setPlainText(entity.description or "Sin descripción disponible.")

    def _start_web_lookup(self):
        query = self.input_web_query.text().strip()
        if not query:
            QMessageBox.warning(self, "Campo Vacío", "Por favor introduce un término de búsqueda para consultar en la web.")
            return

        self.btn_web_search.setEnabled(False)
        self.btn_web_search.setText("Buscando en la web...")
        self.web_progress.setVisible(True)
        self.web_progress.setRange(0, 0)
        self.web_results_box.setPlainText("Consultando Wikipedia ES/EN y APIs de datos de cómics...")

        self.web_worker = WebLookupWorker(query)
        self.web_worker.finished.connect(self._on_web_lookup_finished)
        self.web_worker.error.connect(self._on_web_lookup_error)
        self.web_worker.start()

    def _on_web_lookup_finished(self, result: WebLookupResult):
        self.btn_web_search.setEnabled(True)
        self.btn_web_search.setText("🚀 Buscar en la Web")
        self.web_progress.setVisible(False)

        if not result.found:
            self.web_results_box.setPlainText(f"❌ No se encontraron resultados web para '{result.query}'.")
            return

        output = []
        output.append(f"✅ ¡Entidad Detectada en la Web!")
        output.append(f"• Nombre Canónico Principal: {result.canonical_name}")
        output.append(f"• Editorial Probable: {result.publisher}")
        output.append(f"• Alias y Títulos Alternativos:\n  - " + "\n  - ".join(result.aliases))
        if result.summary:
            output.append(f"\n📖 Resumen:\n{result.summary}")
        if result.source_url:
            output.append(f"\n🔗 Fuente: {result.source_url}")

        output.append("\n💡 Estos alias se han registrado automáticamente en el Banco de Búsqueda local.")
        self.web_results_box.setPlainText("\n".join(output))
        self._load_entities_table()

    def _on_web_lookup_error(self, error_msg: str):
        self.btn_web_search.setEnabled(True)
        self.btn_web_search.setText("🚀 Buscar en la Web")
        self.web_progress.setVisible(False)
        self.web_results_box.setPlainText(f"⚠️ Error durante la consulta web: {error_msg}")

    def _test_query_expansion(self):
        query = self.input_test_query.text().strip()
        if not query:
            self.test_output.clear()
            return

        res = search_bank.expand_query(query)
        lines = []
        lines.append(f"Consulta Original: \"{res.original_query}\"")
        lines.append(f"Mejor Forma Canónica: \"{res.best_canonical_query}\"")
        
        if res.detected_entities:
            lines.append(f"\nEntidades Detectadas ({len(res.detected_entities)}):")
            for ent in res.detected_entities:
                lines.append(f"  • {ent.canonical_name} ({ent.entity_type}) -> Alias: {', '.join(ent.aliases[:4])}")

        lines.append(f"\nVariantes Generadas para Motores de Búsqueda (CRG / Discord):")
        for idx, variant in enumerate(res.expanded_queries, 1):
            lines.append(f"  [{idx}] {variant}")

        self.test_output.setPlainText("\n".join(lines))

import os
import sys
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional

from PyQt6.QtCore import Qt, QSize, pyqtSlot
from PyQt6.QtGui import QIcon, QPixmap, QColor, QFont, QDesktopServices
from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QCheckBox, QProgressBar, QTabWidget, QSpinBox,
    QFrame, QSplitter, QMessageBox, QSystemTrayIcon, QMenu, QAbstractItemView
)

from config.settings import settings
from ui.qt_theme import QT_STYLESHEET
from ui.qt_workers import CRGSearchWorker, ImageLoaderWorker, DownloadMonitorWorker
from ui.qt_logs_window import MTCLogsWindow
from ui.qt_auth_window import MTCAuthWindow
from ui.qt_search_bank_window import MTCSearchBankWindow
from modules.search_bank.alias_bank import search_bank
from modules.emule.manager import emule_manager
from modules.emule.installer import emule_installer
from utils.logger import logger

class MTCMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MTC-P | Gestor Automático de Cómics & eMule")
        self.resize(1300, 840)
        self.setMinimumSize(1000, 700)

        # Estado
        self.current_comic_data: Optional[Dict[str, Any]] = None
        self.current_all_links: List[Dict[str, Any]] = []
        self.current_new_links: List[Dict[str, Any]] = []
        self.current_filter: str = "all"
        self.selected_links: set = set()

        # Ventanas Secundarias
        self.logs_window: Optional[MTCLogsWindow] = None
        self.auth_window: Optional[MTCAuthWindow] = None
        self.bank_window: Optional[MTCSearchBankWindow] = None

        # Hilos secundarios
        self.search_worker: Optional[CRGSearchWorker] = None
        self.image_worker: Optional[ImageLoaderWorker] = None
        self.monitor_worker: Optional[DownloadMonitorWorker] = None

        # Configurar Interfaz
        self._init_ui()
        self._start_download_monitor()

    def _init_ui(self):
        central_widget = QWidget(self)
        central_widget.setObjectName("CentralWidget")
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(14)

        # 1. Top Navbar
        nav_frame = QFrame()
        nav_frame.setObjectName("TopNav")
        nav_frame.setStyleSheet("""
            QFrame#TopNav {
                background: rgba(15, 23, 42, 0.9);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 6px 12px;
            }
        """)
        nav_layout = QHBoxLayout(nav_frame)
        nav_layout.setContentsMargins(8, 4, 8, 4)
        nav_layout.setSpacing(6)

        # Logo y Título
        logo_layout = QHBoxLayout()
        logo_layout.setSpacing(8)
        lbl_logo_icon = QLabel("📖")
        lbl_logo_icon.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6366f1, stop:1 #8b5cf6);
            border-radius: 6px;
            padding: 4px 8px;
            font-size: 16px;
        """)
        logo_layout.addWidget(lbl_logo_icon)

        title_vbox = QVBoxLayout()
        title_vbox.setSpacing(1)
        lbl_app_title = QLabel("MTC-P HUB")
        lbl_app_title.setStyleSheet("font-size: 16px; font-weight: 800; color: #ffffff;")
        lbl_app_title.setMinimumWidth(95)
        lbl_app_sub = QLabel("Cómics & eMule")
        lbl_app_sub.setStyleSheet("font-size: 10px; color: #94a3b8;")
        title_vbox.addWidget(lbl_app_title)
        title_vbox.addWidget(lbl_app_sub)
        logo_layout.addLayout(title_vbox)
        nav_layout.addLayout(logo_layout)

        nav_layout.addStretch()

        # Botones de Acción en Cabecera
        btn_bank = QPushButton("📚 Banco de Alias")
        btn_bank.setToolTip("Abrir el Banco de Búsqueda, Diccionario de Cómics y Búsqueda Web de Alias")
        btn_bank.setStyleSheet("""
            QPushButton {
                background: rgba(168, 85, 247, 0.2);
                border: 1px solid #a855f7;
                color: #d8b4fe;
                font-weight: 700;
                font-size: 11px;
                padding: 5px 9px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(168, 85, 247, 0.35);
            }
        """)
        btn_bank.clicked.connect(self._open_bank_window)
        nav_layout.addWidget(btn_bank)

        btn_auth = QPushButton("🔐 Cuentas")
        btn_auth.setToolTip("Configurar o probar accesos a La Mansión del CRG y Discord")
        btn_auth.setStyleSheet("""
            QPushButton {
                background: rgba(99, 102, 241, 0.2);
                border: 1px solid #6366f1;
                color: #a5b4fc;
                font-weight: 700;
                font-size: 11px;
                padding: 5px 9px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(99, 102, 241, 0.35);
            }
        """)
        btn_auth.clicked.connect(self._open_auth_window)
        nav_layout.addWidget(btn_auth)

        btn_logs = QPushButton("📜 Logs")
        btn_logs.setToolTip("Abrir la Consola de Logs del Sistema en Vivo")
        btn_logs.setStyleSheet("""
            QPushButton {
                background: rgba(148, 163, 184, 0.15);
                border: 1px solid #64748b;
                color: #cbd5e1;
                font-weight: 700;
                font-size: 11px;
                padding: 5px 9px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(148, 163, 184, 0.3);
            }
        """)
        btn_logs.clicked.connect(self._open_logs_window)
        nav_layout.addWidget(btn_logs)

        self.btn_view_emule = QPushButton("⚡ eMule [0]")
        self.btn_view_emule.setToolTip("Ver y gestionar transferencias activas y completadas de eMule")
        self.btn_view_emule.setProperty("class", "btn-emule")
        self.btn_view_emule.setStyleSheet("""
            QPushButton {
                font-size: 11px;
                font-weight: 700;
                padding: 5px 9px;
                border-radius: 6px;
            }
        """)
        self.btn_view_emule.clicked.connect(self._switch_to_transfers_tab)
        nav_layout.addWidget(self.btn_view_emule)

        btn_open_folder = QPushButton("📁 Incoming")
        btn_open_folder.setToolTip("Abrir la carpeta Incoming donde se guardan los cómics descargados")
        btn_open_folder.setStyleSheet("""
            QPushButton {
                background: rgba(30, 41, 59, 0.8);
                border: 1px solid #475569;
                color: #e2e8f0;
                font-size: 11px;
                font-weight: 600;
                padding: 5px 9px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(51, 65, 85, 0.9);
            }
        """)
        btn_open_folder.clicked.connect(self._open_incoming_folder)
        nav_layout.addWidget(btn_open_folder)

        # Status Pills
        lbl_stealth = QLabel("🟢 Stealth")
        lbl_stealth.setToolTip("Motor Edge Stealth Autónomo")
        lbl_stealth.setProperty("class", "badge-emerald")
        lbl_stealth.setStyleSheet("font-size: 10px; font-weight: 700; padding: 4px 7px;")
        nav_layout.addWidget(lbl_stealth)

        self.btn_engine = QPushButton("⚡ Motor Activo")
        self.btn_engine.setToolTip("Estado del motor eMule Portable")
        self.btn_engine.setStyleSheet("""
            background: rgba(6, 182, 212, 0.15);
            border: 1px solid #06b6d4;
            border-radius: 6px;
            color: #22d3ee;
            font-size: 10px;
            font-weight: 700;
            padding: 4px 7px;
        """)
        self.btn_engine.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_engine.clicked.connect(self._toggle_or_ensure_emule)
        nav_layout.addWidget(self.btn_engine)

        main_layout.addWidget(nav_frame)

        # 2. Search Bar & Quick Tags
        search_frame = QFrame()
        search_layout = QVBoxLayout(search_frame)
        search_layout.setContentsMargins(0, 0, 0, 0)
        search_layout.setSpacing(6)

        search_input_hbox = QHBoxLayout()
        search_input_hbox.setSpacing(10)

        self.input_search = QLineEdit()
        self.input_search.setPlaceholderText("Escribe el cómic a buscar en CRG (ej: 'Lobezno', 'Absolute Wonder Woman', 'Batman')...")
        self.input_search.returnPressed.connect(self._on_search_clicked)
        self.input_search.textChanged.connect(self._on_search_text_changed)
        search_input_hbox.addWidget(self.input_search, 1)

        self.btn_search = QPushButton("⚡ Buscar en CRG")
        self.btn_search.setProperty("class", "btn-primary")
        self.btn_search.setMinimumHeight(42)
        self.btn_search.setMinimumWidth(160)
        self.btn_search.clicked.connect(self._on_search_clicked)
        search_input_hbox.addWidget(self.btn_search)

        search_layout.addLayout(search_input_hbox)

        # Label de Alias Inteligente
        self.lbl_alias_hint = QLabel("")
        self.lbl_alias_hint.setStyleSheet("font-size: 11px; color: #38bdf8; font-weight: 600; padding-left: 6px;")
        self.lbl_alias_hint.setVisible(False)
        search_layout.addWidget(self.lbl_alias_hint)

        # Quick Tags
        tags_layout = QHBoxLayout()
        tags_layout.setSpacing(8)
        lbl_tags = QLabel("🔥 Rápidos:")
        lbl_tags.setStyleSheet("color: #f59e0b; font-weight: 700; font-size: 12px;")
        tags_layout.addWidget(lbl_tags)

        quick_titles = [
            "Absolute Wonder Woman",
            "The Boy Wonder",
            "Ultimate Spider-Man",
            "Batman La Broma Asesina",
            "Crisis en Tierras Infinitas"
        ]
        for title in quick_titles:
            btn_t = QPushButton(title)
            btn_t.setProperty("class", "btn-tag")
            btn_t.clicked.connect(lambda checked, t=title: self._on_quick_tag_clicked(t))
            tags_layout.addWidget(btn_t)

        tags_layout.addStretch()
        search_layout.addLayout(tags_layout)
        main_layout.addWidget(search_frame)

        # 3. Main Tabs (Explorador CRG & Centro de Transferencias eMule)
        self.main_tabs = QTabWidget()

        # Tab 1: Explorador & Comparador
        self.tab_explorer = QWidget()
        self._init_explorer_tab(self.tab_explorer)
        self.main_tabs.addTab(self.tab_explorer, "📖 Explorador & Comparador CRG")

        # Tab 2: Centro de Transferencias
        self.tab_transfers = QWidget()
        self._init_transfers_tab(self.tab_transfers)
        self.main_tabs.addTab(self.tab_transfers, "⚡ Centro de Descargas eMule")

        main_layout.addWidget(self.main_tabs, 1)

        # 4. Status Bar
        self.statusBar().showMessage("Listo. Escribe un cómic para comenzar la búsqueda.")

    def _init_explorer_tab(self, parent_widget: QWidget):
        layout = QHBoxLayout(parent_widget)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(16)

        # --- Panel Izquierdo: Ficha del Cómic (340px) ---
        left_card = QFrame()
        left_card.setProperty("class", "card-panel")
        left_card.setFixedWidth(340)
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(14, 14, 14, 14)
        left_layout.setSpacing(12)

        # Header Ficha
        left_header = QHBoxLayout()
        lbl_fiche_title = QLabel("📖 Ficha del Cómic")
        lbl_fiche_title.setStyleSheet("font-weight: 700; font-size: 15px; color: #ffffff;")
        left_header.addWidget(lbl_fiche_title)
        
        self.lbl_comic_badge = QLabel("ESPERANDO BÚSQUEDA")
        self.lbl_comic_badge.setProperty("class", "badge-cyan")
        left_header.addWidget(self.lbl_comic_badge)
        left_layout.addLayout(left_header)

        # Portada
        self.lbl_cover = QLabel()
        self.lbl_cover.setFixedHeight(280)
        self.lbl_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_cover.setStyleSheet("""
            background: rgba(0, 0, 0, 0.4);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 8px;
            color: #64748b;
            font-size: 13px;
        """)
        self.lbl_cover.setText("Sin portada seleccionada")
        left_layout.addWidget(self.lbl_cover)

        # Metadatos
        self.lbl_comic_name = QLabel("Escribe un cómic arriba")
        self.lbl_comic_name.setStyleSheet("font-size: 16px; font-weight: 800; color: #ffffff;")
        self.lbl_comic_name.setWordWrap(True)
        left_layout.addWidget(self.lbl_comic_name)

        self.lbl_comic_author = QLabel("Usa la barra de búsqueda para explorar CRG")
        self.lbl_comic_author.setStyleSheet("color: #94a3b8; font-size: 12px;")
        left_layout.addWidget(self.lbl_comic_author)

        meta_badges = QHBoxLayout()
        self.lbl_category = QLabel("CRG Foro")
        self.lbl_category.setProperty("class", "badge-amber")
        meta_badges.addWidget(self.lbl_category)

        self.lbl_post_date = QLabel("-")
        self.lbl_post_date.setStyleSheet("color: #64748b; font-size: 11px;")
        meta_badges.addWidget(self.lbl_post_date)
        meta_badges.addStretch()
        left_layout.addLayout(meta_badges)

        # Origen / Discord Box
        origin_box = QFrame()
        origin_box.setStyleSheet("""
            background: rgba(0, 0, 0, 0.3);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 6px;
            padding: 8px 12px;
        """)
        origin_layout = QHBoxLayout(origin_box)
        origin_layout.setContentsMargins(8, 6, 8, 6)

        self.lbl_discord_icon = QLabel("🎮 Origen:")
        self.lbl_discord_icon.setStyleSheet("color: #818cf8; font-weight: 600; font-size: 12px;")
        origin_layout.addWidget(self.lbl_discord_icon)

        self.spin_origin_count = QSpinBox()
        self.spin_origin_count.setRange(0, 999)
        self.spin_origin_count.setValue(0)
        self.spin_origin_count.setSpecialValueText("Auto (Discord)")
        self.spin_origin_count.setToolTip("0 = Búsqueda automática en Discord. O introduce un número manual.")
        self.spin_origin_count.valueChanged.connect(self._on_origin_count_changed)
        origin_layout.addWidget(self.spin_origin_count)

        self.lbl_tomos_unit = QLabel("tomos")
        self.lbl_tomos_unit.setStyleSheet("color: #64748b; font-size: 12px;")
        origin_layout.addWidget(self.lbl_tomos_unit)

        left_layout.addWidget(origin_box)

        # Botón abrir post original
        self.btn_open_crg = QPushButton("↗ Ver Post Original en CRG")
        self.btn_open_crg.setEnabled(False)
        self.btn_open_crg.clicked.connect(self._open_crg_url)
        left_layout.addWidget(self.btn_open_crg)

        left_layout.addStretch()
        layout.addWidget(left_card)

        # --- Panel Derecho: Comparador & Tabla de Tomos ---
        right_card = QFrame()
        right_card.setProperty("class", "card-panel")
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(16, 16, 16, 16)
        right_layout.setSpacing(14)

        # Comparator Banner
        comp_banner = QFrame()
        comp_banner.setStyleSheet("""
            background: rgba(0, 0, 0, 0.35);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 10px;
            padding: 12px 18px;
        """)
        comp_layout = QHBoxLayout(comp_banner)

        self.lbl_comp_origin = QLabel("12")
        self.lbl_comp_origin.setStyleSheet("font-size: 28px; font-weight: 800; color: #94a3b8; font-family: 'JetBrains Mono';")
        comp_layout.addWidget(self.lbl_comp_origin)

        self.lbl_comp_diff = QLabel("➔  --")
        self.lbl_comp_diff.setStyleSheet("font-size: 14px; font-weight: 700; color: #6366f1;")
        comp_layout.addWidget(self.lbl_comp_diff)

        self.lbl_comp_crg = QLabel("--")
        self.lbl_comp_crg.setStyleSheet("font-size: 28px; font-weight: 800; color: #38bdf8; font-family: 'JetBrains Mono';")
        comp_layout.addWidget(self.lbl_comp_crg)

        comp_layout.addSpacing(20)

        comp_text_vbox = QVBoxLayout()
        self.lbl_comp_summary_title = QLabel("Comparador de Tomos")
        self.lbl_comp_summary_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #ffffff;")
        self.lbl_comp_summary_desc = QLabel("Busca un cómic para cotejar la cantidad de tomos frente a CRG.")
        self.lbl_comp_summary_desc.setStyleSheet("font-size: 12px; color: #94a3b8;")
        comp_text_vbox.addWidget(self.lbl_comp_summary_title)
        comp_text_vbox.addWidget(self.lbl_comp_summary_desc)
        comp_layout.addLayout(comp_text_vbox, 1)

        right_layout.addWidget(comp_banner)

        # Toolbar Acciones
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.btn_download_selected = QPushButton("📥 Descargar Seleccionados (0)")
        self.btn_download_selected.setProperty("class", "btn-glow")
        self.btn_download_selected.setEnabled(False)
        self.btn_download_selected.clicked.connect(self._download_selected_links)
        toolbar.addWidget(self.btn_download_selected)

        self.btn_download_all = QPushButton("⚡ Descargar Todos")
        self.btn_download_all.setEnabled(False)
        self.btn_download_all.clicked.connect(self._download_all_links)
        toolbar.addWidget(self.btn_download_all)

        toolbar.addStretch()

        self.chk_auto_inject = QCheckBox("Auto-Inyectar en eMule silencioso")
        self.chk_auto_inject.setChecked(True)
        toolbar.addWidget(self.chk_auto_inject)

        right_layout.addLayout(toolbar)

        # Filtros de Vista y Checkbox maestro
        filter_layout = QHBoxLayout()
        self.btn_tab_all = QPushButton("📑 Todos (0)")
        self.btn_tab_all.setProperty("class", "btn-primary")
        self.btn_tab_all.clicked.connect(lambda: self._set_filter("all"))
        filter_layout.addWidget(self.btn_tab_all)

        self.btn_tab_new = QPushButton("✨ Solo Nuevos (0)")
        self.btn_tab_new.clicked.connect(lambda: self._set_filter("new"))
        filter_layout.addWidget(self.btn_tab_new)

        filter_layout.addStretch()

        self.chk_select_all = QCheckBox("Seleccionar Todos")
        self.chk_select_all.setChecked(True)
        self.chk_select_all.stateChanged.connect(self._on_select_all_toggled)
        filter_layout.addWidget(self.chk_select_all)

        self.lbl_selection_counter = QLabel("0 tomos")
        self.lbl_selection_counter.setProperty("class", "badge-cyan")
        filter_layout.addWidget(self.lbl_selection_counter)

        right_layout.addLayout(filter_layout)

        # Tabla de Tomos
        self.table_issues = QTableWidget()
        self.table_issues.setColumnCount(5)
        self.table_issues.setHorizontalHeaderLabels(["Sel", "#", "Nombre del Archivo", "Tamaño", "Acción"])
        self.table_issues.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table_issues.setColumnWidth(0, 45)
        self.table_issues.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table_issues.setColumnWidth(1, 55)
        self.table_issues.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table_issues.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table_issues.setColumnWidth(3, 110)
        self.table_issues.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table_issues.setColumnWidth(4, 120)
        self.table_issues.verticalHeader().setVisible(False)
        self.table_issues.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        right_layout.addWidget(self.table_issues, 1)

        layout.addWidget(right_card, 1)

    def _init_transfers_tab(self, parent_widget: QWidget):
        layout = QVBoxLayout(parent_widget)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # Barra superior del Centro de Transferencias
        transfers_header = QHBoxLayout()
        lbl_transfers_title = QLabel("⚡ Monitor de Transferencias en Segundo Plano")
        lbl_transfers_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #ffffff;")
        transfers_header.addWidget(lbl_transfers_title)
        transfers_header.addStretch()

        btn_open_emule_gui = QPushButton("🖥️ Abrir Ventana de eMule")
        btn_open_emule_gui.setStyleSheet("""
            QPushButton {
                background: rgba(6, 182, 212, 0.2);
                border: 1px solid #06b6d4;
                color: #22d3ee;
                font-weight: 700;
                font-size: 12px;
                padding: 6px 12px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(6, 182, 212, 0.35);
            }
        """)
        btn_open_emule_gui.setToolTip("Abrir la interfaz gráfica nativa de eMule Portable")
        btn_open_emule_gui.clicked.connect(self._open_emule_window)
        transfers_header.addWidget(btn_open_emule_gui)

        btn_open_inc = QPushButton("📁 Abrir Carpeta Incoming")
        btn_open_inc.setProperty("class", "btn-primary")
        btn_open_inc.clicked.connect(self._open_incoming_folder)
        transfers_header.addWidget(btn_open_inc)
        layout.addLayout(transfers_header)

        # Sub-pestañas: Activas vs Completadas
        self.transfers_subtabs = QTabWidget()

        # 1. Subtab: Activas
        tab_active = QWidget()
        active_vbox = QVBoxLayout(tab_active)
        active_vbox.setContentsMargins(8, 8, 8, 8)

        self.table_active_transfers = QTableWidget()
        self.table_active_transfers.setColumnCount(7)
        self.table_active_transfers.setHorizontalHeaderLabels([
            "Archivo", "Tamaño", "Descargado", "Progreso", "Velocidad", "Restante", "Estado"
        ])
        self.table_active_transfers.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_active_transfers.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table_active_transfers.setColumnWidth(1, 90)
        self.table_active_transfers.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table_active_transfers.setColumnWidth(2, 90)
        self.table_active_transfers.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table_active_transfers.setColumnWidth(3, 180)
        self.table_active_transfers.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table_active_transfers.setColumnWidth(4, 100)
        self.table_active_transfers.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table_active_transfers.setColumnWidth(5, 90)
        self.table_active_transfers.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table_active_transfers.setColumnWidth(6, 120)
        self.table_active_transfers.verticalHeader().setVisible(False)
        active_vbox.addWidget(self.table_active_transfers)

        self.transfers_subtabs.addTab(tab_active, "⚡ En Descarga / Activas [0]")

        # 2. Subtab: Completadas
        tab_completed = QWidget()
        completed_vbox = QVBoxLayout(tab_completed)
        completed_vbox.setContentsMargins(8, 8, 8, 8)

        self.table_completed_transfers = QTableWidget()
        self.table_completed_transfers.setColumnCount(4)
        self.table_completed_transfers.setHorizontalHeaderLabels([
            "Archivo Cómic", "Tamaño", "Fecha de Descarga", "Acción"
        ])
        self.table_completed_transfers.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_completed_transfers.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table_completed_transfers.setColumnWidth(1, 100)
        self.table_completed_transfers.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table_completed_transfers.setColumnWidth(2, 160)
        self.table_completed_transfers.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table_completed_transfers.setColumnWidth(3, 140)
        self.table_completed_transfers.verticalHeader().setVisible(False)
        completed_vbox.addWidget(self.table_completed_transfers)

        self.transfers_subtabs.addTab(tab_completed, "📁 Completadas (En Disco) [0]")

        layout.addWidget(self.transfers_subtabs)

    # --- Lógica de Búsqueda y Scraping ---
    def _on_search_clicked(self):
        query = self.input_search.text().strip()
        if not query:
            QMessageBox.information(self, "Búsqueda", "Escribe el nombre del cómic que deseas buscar.")
            return

        if not settings.CRG_USERNAME or not settings.CRG_PASSWORD:
            QMessageBox.warning(
                self,
                "Autenticación Requerida",
                "⚠️ Debes configurar tus credenciales de La Mansión del CRG para poder buscar cómics.\n\nSe abrirá el Centro de Cuentas para que las configures."
            )
            self._open_auth_window()
            return

        self.btn_search.setEnabled(False)
        self.btn_search.setText("Buscando...")
        self.statusBar().showMessage(f"Buscando '{query}' en CRG y Discord...")

        # Consultar siempre Discord dinámicamente para el cómic buscado
        self.search_worker = CRGSearchWorker(query, origin_count=None, use_discord=True)
        self.search_worker.status_message.connect(self.statusBar().showMessage)
        self.search_worker.search_finished.connect(self._on_search_finished)
        self.search_worker.search_error.connect(self._on_search_error)
        self.search_worker.start()

    def _on_quick_tag_clicked(self, title: str):
        self.input_search.setText(title)
        self._on_search_clicked()

    @pyqtSlot(dict)
    def _on_search_finished(self, data: dict):
        self.btn_search.setEnabled(True)
        self.btn_search.setText("⚡ Buscar en CRG")
        self.current_comic_data = data

        post = data["post"]
        comp = data["comparison"]
        discord_found = data.get("discord_found", False)
        orig_cnt = comp.get("origin_count", 0)

        # 1. Actualizar Panel Izquierdo
        self.lbl_comic_name.setText(post.get("title", "Sin título"))
        self.lbl_comic_author.setText(f"Posteado por: {post.get('author', 'CRG')}")
        self.lbl_category.setText(post.get("category", "Cómics USA"))
        self.lbl_post_date.setText(post.get("date", "Reciente"))
        self.btn_open_crg.setEnabled(bool(post.get("url")))

        # Actualizar indicador de origen (Discord / Biblioteca)
        self.spin_origin_count.blockSignals(True)
        self.spin_origin_count.setValue(orig_cnt)
        self.spin_origin_count.blockSignals(False)

        if discord_found:
            self.lbl_discord_icon.setText("🎮 Discord:")
            self.lbl_tomos_unit.setText("tomos (Discord)")
            self.lbl_tomos_unit.setStyleSheet("color: #34d399; font-weight: 700; font-size: 11px;")
        else:
            self.lbl_discord_icon.setText("🎮 Biblioteca:")
            self.lbl_tomos_unit.setText("tomos")
            self.lbl_tomos_unit.setStyleSheet("color: #64748b; font-size: 12px;")

        # Cargar Portada
        cover_url = post.get("cover_url")
        if cover_url:
            self.lbl_cover.setText("Cargando portada...")
            self.image_worker = ImageLoaderWorker(cover_url)
            self.image_worker.image_loaded.connect(self._on_image_loaded)
            self.image_worker.start()
        else:
            self.lbl_cover.setText("Sin portada disponible")

        # 2. Actualizar Comparador
        diff = comp.get("diff_count", 0)
        crg_cnt = comp.get("crg_count", 0)

        self.lbl_comp_origin.setText(str(orig_cnt))
        self.lbl_comp_crg.setText(str(crg_cnt))
        
        if crg_cnt == 0:
            self.lbl_comp_diff.setText("➔  PRÓXIMAMENTE (0)")
            self.lbl_comp_diff.setStyleSheet("font-size: 14px; font-weight: 700; color: #c084fc;")
            self.lbl_comic_badge.setText("PRÓXIMAMENTE / 0 ENLACES")
            self.lbl_comic_badge.setProperty("class", "badge-cyan")
            self.lbl_comp_summary_title.setText("Aporte anunciado como 'Próximamente'")
            self.lbl_comp_summary_desc.setText("El post existe en CRG pero aún no contiene enlaces eD2K para descargar.")
        elif diff > 0:
            self.lbl_comp_diff.setText(f"➔  +{diff} NUEVOS")
            self.lbl_comp_diff.setStyleSheet("font-size: 14px; font-weight: 700; color: #fbbf24;")
            self.lbl_comic_badge.setText("ACTUALIZACIÓN DISPONIBLE")
            self.lbl_comic_badge.setProperty("class", "badge-amber")
            self.lbl_comp_summary_title.setText(f"¡Hay {diff} tomos nuevos disponibles en CRG!")
            self.lbl_comp_summary_desc.setText(f"CRG cuenta con {crg_cnt} tomos frente a los {orig_cnt} de tu biblioteca.")
        else:
            self.lbl_comp_diff.setText("➔  AL DÍA")
            self.lbl_comp_diff.setStyleSheet("font-size: 14px; font-weight: 700; color: #34d399;")
            self.lbl_comic_badge.setText("AL DÍA")
            self.lbl_comic_badge.setProperty("class", "badge-emerald")
            self.lbl_comp_summary_title.setText("La colección está completamente al día")
            self.lbl_comp_summary_desc.setText(f"Se verificaron los {crg_cnt} tomos disponibles en el post.")

        self.lbl_comic_badge.style().unpolish(self.lbl_comic_badge)
        self.lbl_comic_badge.style().polish(self.lbl_comic_badge)

        # 3. Listas
        self.current_all_links = comp.get("all_crg_links", [])
        self.current_new_links = comp.get("new_links", [])

        self.btn_tab_all.setText(f"📑 Todos ({len(self.current_all_links)})")
        self.btn_tab_new.setText(f"✨ Solo Nuevos ({len(self.current_new_links)})")

        self.selected_links = {l["raw_link"] for l in self.current_all_links}
        self._render_issues_table()

        self.btn_download_all.setEnabled(len(self.current_all_links) > 0)
        self.statusBar().showMessage(f"¡Cargados {crg_cnt} tomos de '{post.get('title')}'!")

    @pyqtSlot(str)
    def _on_search_error(self, err_msg: str):
        self.btn_search.setEnabled(True)
        self.btn_search.setText("⚡ Buscar en CRG")
        self.statusBar().showMessage(f"Error: {err_msg}")
        QMessageBox.warning(self, "Búsqueda en CRG", err_msg)

    @pyqtSlot(QPixmap)
    def _on_image_loaded(self, pixmap: QPixmap):
        scaled = pixmap.scaled(
            self.lbl_cover.width() - 4,
            self.lbl_cover.height() - 4,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.lbl_cover.setPixmap(scaled)

    def _on_origin_count_changed(self, new_val: int):
        if self.current_comic_data and self.current_comic_data.get("post"):
            all_links = self.current_all_links
            crg_cnt = len(all_links)
            diff = max(0, crg_cnt - new_val)
            new_ones = all_links[crg_cnt - diff:] if diff > 0 else []
            self.current_new_links = new_ones

            comp_updated = {
                "origin_count": new_val,
                "crg_count": crg_cnt,
                "diff_count": diff,
                "all_crg_links": all_links,
                "new_links": new_ones
            }
            self.current_comic_data["comparison"] = comp_updated
            self._on_search_finished(self.current_comic_data)

    def _set_filter(self, f: str):
        self.current_filter = f
        if f == "all":
            self.btn_tab_all.setProperty("class", "btn-primary")
            self.btn_tab_new.setProperty("class", "")
        else:
            self.btn_tab_new.setProperty("class", "btn-primary")
            self.btn_tab_all.setProperty("class", "")
        self.btn_tab_all.style().unpolish(self.btn_tab_all)
        self.btn_tab_all.style().polish(self.btn_tab_all)
        self.btn_tab_new.style().unpolish(self.btn_tab_new)
        self.btn_tab_new.style().polish(self.btn_tab_new)
        self._render_issues_table()

    def _render_issues_table(self):
        items = self.current_new_links if self.current_filter == "new" else self.current_all_links
        self.table_issues.setRowCount(len(items))

        for row, item in enumerate(items):
            raw = item.get("raw_link", "")
            is_selected = raw in self.selected_links
            fname = item.get("filename", "")
            fsize = item.get("size_formatted", "")

            # Checkbox
            chk_widget = QWidget()
            chk_layout = QHBoxLayout(chk_widget)
            chk_layout.setContentsMargins(12, 0, 0, 0)
            chk = QCheckBox()
            chk.setChecked(is_selected)
            chk.stateChanged.connect(lambda state, r=raw: self._on_item_check_changed(r, state == 2))
            chk_layout.addWidget(chk)
            self.table_issues.setCellWidget(row, 0, chk_widget)

            # # Tomo
            num_item = QTableWidgetItem(f"#{row + 1:02d}")
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            num_item.setForeground(QColor("#38bdf8"))
            self.table_issues.setItem(row, 1, num_item)

            # Nombre
            name_item = QTableWidgetItem(fname)
            name_item.setToolTip(fname)
            self.table_issues.setItem(row, 2, name_item)

            # Tamaño
            size_item = QTableWidgetItem(fsize)
            size_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_issues.setItem(row, 3, size_item)

            # Botón Descargar Individual
            btn_single = QPushButton("⚡ Descargar")
            btn_single.clicked.connect(lambda checked, l=[raw], n=fname: self._download_links_direct(l, n))
            self.table_issues.setCellWidget(row, 4, btn_single)

        self._update_selection_summary()

    def _on_item_check_changed(self, raw_link: str, is_checked: bool):
        if is_checked:
            self.selected_links.add(raw_link)
        else:
            self.selected_links.discard(raw_link)
        self._update_selection_summary()

    def _on_select_all_toggled(self, state: int):
        items = self.current_new_links if self.current_filter == "new" else self.current_all_links
        is_checked = state == 2
        for item in items:
            raw = item.get("raw_link", "")
            if is_checked:
                self.selected_links.add(raw)
            else:
                self.selected_links.discard(raw)
        self._render_issues_table()

    def _update_selection_summary(self):
        count = len(self.selected_links)
        self.btn_download_selected.setText(f"📥 Descargar Seleccionados ({count})")
        self.btn_download_selected.setEnabled(count > 0)
        self.lbl_selection_counter.setText(f"{count} seleccionados")

    # --- Descargas eMule ---
    def _download_selected_links(self):
        if not self.selected_links:
            return
        links = list(self.selected_links)
        self._download_links_direct(links, f"Selección de {len(links)} tomos")

    def _download_all_links(self):
        links = [l["raw_link"] for l in self.current_all_links]
        if links:
            self._download_links_direct(links, f"Colección completa ({len(links)} tomos)")

    def _download_links_direct(self, links: List[str], label: str):
        title = self.current_comic_data.get("post", {}).get("title", "comic") if self.current_comic_data else "comic"
        self.statusBar().showMessage(f"Inyectando {len(links)} enlace(s) a eMule...")

        res = emule_manager.send_links(links, method="silent", comic_title=title)
        if res.get("success"):
            self.statusBar().showMessage(f"✅ ¡{len(links)} enlace(s) inyectados exitosamente en eMule!")
            self._switch_to_transfers_tab()

    # --- Centro de Transferencias ---
    def _start_download_monitor(self):
        # Iniciar eMule silenciosamente de forma automática al abrir MTC-P
        emule_manager.ensure_daemon_running()
        self.monitor_worker = DownloadMonitorWorker()
        self.monitor_worker.status_updated.connect(self._on_transfers_status_updated)
        self.monitor_worker.start()

    def _toggle_or_ensure_emule(self):
        emule_manager.ensure_daemon_running()
        emule_manager.open_emule_gui()
        self.statusBar().showMessage("⚡ Ventana de eMule Portable abierta (Auto-conectado y activo).")

    @pyqtSlot(dict)
    def _on_transfers_status_updated(self, data: dict):
        active = data.get("active", [])
        completed = data.get("completed", [])

        # Actualizar botón superior
        tot_active = len(active)
        tot_comp = len(completed)
        self.btn_view_emule.setText(f"⚡ eMule [{tot_active}]")
        self.transfers_subtabs.setTabText(0, f"⚡ En Descarga / Activas [{tot_active}]")
        self.transfers_subtabs.setTabText(1, f"📁 Completadas (En Disco) [{tot_comp}]")

        # 1. Llenar tabla de Activas
        self.table_active_transfers.setRowCount(len(active))
        for row, item in enumerate(active):
            self.table_active_transfers.setItem(row, 0, QTableWidgetItem(item.get("filename", "")))
            self.table_active_transfers.setItem(row, 1, QTableWidgetItem(item.get("total_mb", "")))
            self.table_active_transfers.setItem(row, 2, QTableWidgetItem(item.get("downloaded_mb", "")))

            # Barra de Progreso
            pbar = QProgressBar()
            pbar.setValue(int(item.get("progress", 0)))
            self.table_active_transfers.setCellWidget(row, 3, pbar)

            self.table_active_transfers.setItem(row, 4, QTableWidgetItem(item.get("speed", "-")))
            self.table_active_transfers.setItem(row, 5, QTableWidgetItem(item.get("remaining", "-")))
            self.table_active_transfers.setItem(row, 6, QTableWidgetItem(item.get("status", "En cola")))

        # 2. Llenar tabla de Completadas
        self.table_completed_transfers.setRowCount(len(completed))
        for row, item in enumerate(completed):
            fname = item.get("filename", "")
            self.table_completed_transfers.setItem(row, 0, QTableWidgetItem(fname))
            self.table_completed_transfers.setItem(row, 1, QTableWidgetItem(item.get("total_mb", "")))
            self.table_completed_transfers.setItem(row, 2, QTableWidgetItem(item.get("added_on", "")))

            btn_read = QPushButton("📖 Leer Cómic")
            btn_read.setStyleSheet("background: rgba(16, 185, 129, 0.2); border: 1px solid #10b981; color: #34d399; font-weight: 700;")
            btn_read.clicked.connect(lambda checked, f=fname: self._read_comic_file(f))
            self.table_completed_transfers.setCellWidget(row, 3, btn_read)

    def _read_comic_file(self, filename: str):
        success = emule_manager.open_file(filename)
        if success:
            self.statusBar().showMessage(f"Abierto cómic: {filename}")
        else:
            QMessageBox.warning(self, "Lector de Cómics", f"No se pudo abrir el archivo {filename}.")

    def _switch_to_transfers_tab(self):
        self.main_tabs.setCurrentIndex(1)

    def _open_incoming_folder(self):
        folder = emule_manager.incoming_dir
        folder.mkdir(parents=True, exist_ok=True)
        folder_str = str(folder.resolve())
        if os.name == "nt":
            try:
                os.startfile(folder_str)
            except Exception as e:
                logger.error(f"Error abriendo carpeta con os.startfile: {e}")
                subprocess.Popen(["explorer.exe", folder_str])
        else:
            subprocess.Popen(["xdg-open", folder_str])

    def _open_emule_window(self):
        success = emule_manager.open_emule_gui()
        if success:
            self.statusBar().showMessage("Abierta la ventana gráfica de eMule Portable.")
        else:
            QMessageBox.warning(self, "eMule Portable", "No se pudo abrir la ventana de eMule.")
        self.statusBar().showMessage(f"Carpeta Incoming: {folder_str}")

    def _open_crg_url(self):
        if self.current_comic_data and self.current_comic_data.get("post"):
            url = self.current_comic_data["post"].get("url")
            if url:
                QDesktopServices.openUrl(QUrl(url))

    def _open_bank_window(self):
        if self.bank_window is None:
            self.bank_window = MTCSearchBankWindow(self)
        self.bank_window.show()
        self.bank_window.raise_()
        self.bank_window.activateWindow()

    def _on_search_text_changed(self, text: str):
        clean = text.strip()
        if len(clean) >= 3:
            try:
                exp = search_bank.expand_query(clean)
                if exp.detected_entities:
                    top_entity = exp.detected_entities[0]
                    aliases_str = ", ".join(top_entity.aliases[:3])
                    self.lbl_alias_hint.setText(f"💡 Alias detectado: <b>{top_entity.canonical_name}</b> ({aliases_str})")
                    self.lbl_alias_hint.setVisible(True)
                    return
            except Exception:
                pass
        self.lbl_alias_hint.setVisible(False)

    def _open_logs_window(self):
        if self.logs_window is None:
            self.logs_window = MTCLogsWindow(self)
        self.logs_window.show()
        self.logs_window.raise_()
        self.logs_window.activateWindow()

    def _open_auth_window(self):
        if self.auth_window is None:
            self.auth_window = MTCAuthWindow(self)
            self.auth_window.credentials_updated.connect(self._on_credentials_updated)
        self.auth_window.show()
        self.auth_window.raise_()
        self.auth_window.activateWindow()

    def _on_credentials_updated(self):
        self.statusBar().showMessage("Credenciales de servicios actualizadas con éxito.")

    def closeEvent(self, event):
        if self.logs_window:
            self.logs_window.close()
        if self.auth_window:
            self.auth_window.close()
        if self.bank_window:
            self.bank_window.close()
        if self.monitor_worker:
            self.monitor_worker.stop()
        event.accept()

def launch_qt_app():
    """Función de arranque principal de la app PyQt6."""
    app = QApplication(sys.argv)
    app.setStyleSheet(QT_STYLESHEET)
    
    window = MTCMainWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    launch_qt_app()

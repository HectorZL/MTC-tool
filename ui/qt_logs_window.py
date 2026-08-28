import os
import time
from typing import Dict, Any, List
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from PyQt6.QtGui import QFont, QColor, QTextCursor
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTextEdit, QComboBox,
    QCheckBox, QFileDialog, QMessageBox, QFrame
)
from utils.logger import get_recent_logs, add_log_listener, remove_log_listener

class LogSignalEmitter(QObject):
    log_received = pyqtSignal(dict)

class MTCLogsWindow(QMainWindow):
    """
    Ventana independiente para monitoreo y visualización de logs en tiempo real.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📜 Consola de Logs del Sistema | MTC-P")
        self.resize(960, 620)
        self.setMinimumSize(700, 450)

        self.emitter = LogSignalEmitter()
        self.emitter.log_received.connect(self._on_log_received)
        self.raw_logs: List[Dict[str, Any]] = []

        self._init_ui()
        self._load_initial_logs()

        # Registrar callback de logs
        add_log_listener(self._emit_log)

    def closeEvent(self, event):
        # Desuscribir listener al cerrar
        remove_log_listener(self._emit_log)
        event.accept()

    def _emit_log(self, entry: dict):
        self.emitter.log_received.emit(entry)

    def _init_ui(self):
        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        # 1. Barra de Herramientas Superior
        toolbar = QFrame()
        toolbar.setStyleSheet("""
            QFrame {
                background: rgba(15, 23, 42, 0.85);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 6px 12px;
            }
        """)
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(6, 4, 6, 4)
        tb_layout.setSpacing(10)

        # Filtro de Nivel
        tb_layout.addWidget(QLabel("Nivel:"))
        self.combo_level = QComboBox()
        self.combo_level.addItems(["Todos", "INFO", "WARNING", "ERROR", "DEBUG"])
        self.combo_level.currentTextChanged.connect(self._apply_filter)
        tb_layout.addWidget(self.combo_level)

        # Búsqueda
        tb_layout.addWidget(QLabel("Buscar:"))
        self.input_search = QLineEdit()
        self.input_search.setPlaceholderText("Filtrar texto en logs...")
        self.input_search.textChanged.connect(self._apply_filter)
        tb_layout.addWidget(self.input_search, 1)

        # Auto-scroll
        self.chk_autoscroll = QCheckBox("Auto-scroll")
        self.chk_autoscroll.setChecked(True)
        tb_layout.addWidget(self.chk_autoscroll)

        # Botón Limpiar
        btn_clear = QPushButton("🗑️ Limpiar")
        btn_clear.clicked.connect(self._clear_logs)
        tb_layout.addWidget(btn_clear)

        # Botón Copiar
        btn_copy = QPushButton("📋 Copiar")
        btn_copy.clicked.connect(self._copy_logs)
        tb_layout.addWidget(btn_copy)

        # Botón Exportar
        btn_export = QPushButton("💾 Guardar...")
        btn_export.clicked.connect(self._export_logs)
        tb_layout.addWidget(btn_export)

        layout.addWidget(toolbar)

        # 2. Visor de Texto Enriquecido
        self.txt_logs = QTextEdit()
        self.txt_logs.setReadOnly(True)
        self.txt_logs.setFont(QFont("Consolas", 10))
        self.txt_logs.setStyleSheet("""
            QTextEdit {
                background-color: #060913;
                color: #e2e8f0;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 10px;
                line-height: 1.4;
            }
        """)
        layout.addWidget(self.txt_logs, 1)

        # 3. Status Bar
        self.lbl_status = QLabel("Listo. Monitoreando eventos del sistema...")
        self.lbl_status.setStyleSheet("color: #94a3b8; font-size: 11px;")
        layout.addWidget(self.lbl_status)

    def _load_initial_logs(self):
        recent = get_recent_logs(200)
        self.raw_logs.extend(recent)
        self._apply_filter()

    def _on_log_received(self, entry: dict):
        self.raw_logs.append(entry)
        if len(self.raw_logs) > 2000:
            self.raw_logs.pop(0)

        # Comprobar si cumple los filtros actuales
        if self._matches_filter(entry):
            self._append_formatted_log(entry)

    def _matches_filter(self, entry: dict) -> bool:
        sel_level = self.combo_level.currentText()
        if sel_level != "Todos" and entry.get("level") != sel_level:
            return False

        search_txt = self.input_search.text().strip().lower()
        if search_txt:
            msg = entry.get("message", "").lower()
            lvl = entry.get("level", "").lower()
            if search_txt not in msg and search_txt not in lvl:
                return False

        return True

    def _apply_filter(self):
        self.txt_logs.clear()
        for entry in self.raw_logs:
            if self._matches_filter(entry):
                self._append_formatted_log(entry, auto_scroll=False)

        if self.chk_autoscroll.isChecked():
            self._scroll_to_bottom()

        self.lbl_status.setText(f"Mostrando logs filtrados ({self.txt_logs.document().lineCount()} líneas)")

    def _append_formatted_log(self, entry: dict, auto_scroll: bool = True):
        lvl = entry.get("level", "INFO").upper()
        msg = entry.get("message", "")
        ts = entry.get("timestamp", time.time())
        time_str = time.strftime("%H:%M:%S", time.localtime(ts))

        color = "#38bdf8" # cyan
        if lvl == "WARNING":
            color = "#fbbf24" # yellow
        elif lvl in ("ERROR", "CRITICAL"):
            color = "#f87171" # red
        elif lvl == "DEBUG":
            color = "#94a3b8" # gray

        # Limpiar tags de Rich [bold], [/bold], etc.
        import re
        clean_msg = re.sub(r'\[/?[a-zA-Z0-9_\s#]+\]', '', msg)

        # Escapar HTML
        clean_msg = clean_msg.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

        html_line = f"<span style='color: #64748b;'>[{time_str}]</span> <b style='color: {color};'>[{lvl}]</b> {clean_msg}<br>"
        self.txt_logs.insertHtml(html_line)

        if auto_scroll and self.chk_autoscroll.isChecked():
            self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        cursor = self.txt_logs.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.txt_logs.setTextCursor(cursor)

    def _clear_logs(self):
        self.raw_logs.clear()
        self.txt_logs.clear()
        self.lbl_status.setText("Consola de logs limpiada.")

    def _copy_logs(self):
        from PyQt6.QtWidgets import QApplication
        text = self.txt_logs.toPlainText()
        QApplication.clipboard().setText(text)
        QMessageBox.information(self, "Copiado", "Los logs han sido copiados al portapapeles.")

    def _export_logs(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar Logs",
            os.path.join(os.getcwd(), "mtc_logs.txt"),
            "Archivos de Texto (*.txt);;Todos los Archivos (*)"
        )
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(self.txt_logs.toPlainText())
                QMessageBox.information(self, "Guardado", f"Logs guardados con éxito en:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo guardar el archivo: {e}")

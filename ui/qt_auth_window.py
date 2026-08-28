import os
from pathlib import Path
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTabWidget, QFrame,
    QMessageBox, QProgressBar
)
from config.settings import settings
from core.session import SessionManager as crg_session
from modules.discord.session import DiscordSessionManager
from core.browser import BrowserManager
from utils.logger import logger

class CRGAuthWorker(QThread):
    finished = pyqtSignal(bool, str)

    def __init__(self, username, password):
        super().__init__()
        self.username = username
        self.password = password

    def run(self):
        try:
            with BrowserManager(headless=True) as browser_mgr:
                success = crg_session.login(browser_mgr, username=self.username, password=self.password)
                if success:
                    self.finished.emit(True, "¡Autenticación en La Mansión del CRG exitosa!")
                else:
                    self.finished.emit(False, "Fallo al iniciar sesión en CRG. Verifica tus credenciales.")
        except Exception as e:
            self.finished.emit(False, f"Error durante autenticación CRG: {e}")

class DiscordAuthWorker(QThread):
    finished = pyqtSignal(bool, str)

    def __init__(self, email, password, headless=False):
        super().__init__()
        self.email = email
        self.password = password
        self.headless = headless

    def run(self):
        try:
            with BrowserManager(headless=self.headless) as browser_mgr:
                success = DiscordSessionManager.login(browser_mgr, email=self.email, password=self.password)
                if success:
                    self.finished.emit(True, "¡Inicio de sesión en Discord exitoso y guardado permanentemente!")
                else:
                    self.finished.emit(False, "No se pudo completar el login en Discord.")
        except Exception as e:
            self.finished.emit(False, f"Error durante login de Discord: {e}")

class MTCAuthWindow(QMainWindow):
    """
    Ventana independiente para gestión de cuentas y credenciales de CRG y Discord.
    """
    credentials_updated = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🔐 Centro de Autenticación & Cuentas | MTC-P")
        self.resize(650, 520)
        self.setMinimumSize(550, 420)

        self.crg_worker = None
        self.discord_worker = None

        self._init_ui()
        self._refresh_status()

    def _init_ui(self):
        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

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
        lbl_icon = QLabel("🔐")
        lbl_icon.setStyleSheet("font-size: 22px;")
        h_layout.addWidget(lbl_icon)

        h_vbox = QVBoxLayout()
        lbl_title = QLabel("Cuentas & Servicios Conectados")
        lbl_title.setStyleSheet("font-size: 16px; font-weight: 800; color: #ffffff;")
        lbl_sub = QLabel("Configura tus accesos para La Mansión del CRG y el servidor de Discord")
        lbl_sub.setStyleSheet("font-size: 11px; color: #94a3b8;")
        h_vbox.addWidget(lbl_title)
        h_vbox.addWidget(lbl_sub)
        h_layout.addLayout(h_vbox)
        h_layout.addStretch()
        layout.addWidget(header)

        # Tabs de Autenticación
        self.tabs = QTabWidget()

        # Tab CRG
        tab_crg = QWidget()
        self._init_crg_tab(tab_crg)
        self.tabs.addTab(tab_crg, "🏛️ La Mansión del CRG")

        # Tab Discord
        tab_discord = QWidget()
        self._init_discord_tab(tab_discord)
        self.tabs.addTab(tab_discord, "🍃 Discord (TODO COMICS)")

        layout.addWidget(self.tabs, 1)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

    def _init_crg_tab(self, tab: QWidget):
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # Status
        status_box = QHBoxLayout()
        status_box.addWidget(QLabel("Estado de Conexión:"))
        self.lbl_crg_status = QLabel("Comprobando...")
        self.lbl_crg_status.setProperty("class", "badge-emerald")
        status_box.addWidget(self.lbl_crg_status)
        status_box.addStretch()
        layout.addLayout(status_box)

        # Inputs
        layout.addWidget(QLabel("Usuario de CRG:"))
        self.input_crg_user = QLineEdit("")
        self.input_crg_user.setPlaceholderText("Tu usuario de La Mansión del CRG")
        layout.addWidget(self.input_crg_user)

        layout.addWidget(QLabel("Contraseña de CRG:"))
        self.input_crg_pass = QLineEdit("")
        self.input_crg_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_crg_pass.setPlaceholderText("Tu contraseña de CRG")
        layout.addWidget(self.input_crg_pass)

        # Botones de Acción
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)

        self.btn_crg_test = QPushButton("⚡ Probar Conexión CRG")
        self.btn_crg_test.setProperty("class", "btn-primary")
        self.btn_crg_test.clicked.connect(self._test_crg_login)
        btn_box.addWidget(self.btn_crg_test)

        btn_crg_save = QPushButton("💾 Guardar en .env")
        btn_crg_save.clicked.connect(self._save_crg_credentials)
        btn_box.addWidget(btn_crg_save)

        layout.addLayout(btn_box)
        layout.addStretch()

    def _init_discord_tab(self, tab: QWidget):
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # Status
        status_box = QHBoxLayout()
        status_box.addWidget(QLabel("Estado de Sesión:"))
        self.lbl_discord_status = QLabel("Comprobando...")
        self.lbl_discord_status.setProperty("class", "badge-cyan")
        status_box.addWidget(self.lbl_discord_status)
        status_box.addStretch()
        layout.addLayout(status_box)

        # Inputs
        layout.addWidget(QLabel("Correo de Discord:"))
        self.input_discord_email = QLineEdit("")
        self.input_discord_email.setPlaceholderText("ejemplo@protonmail.com")
        layout.addWidget(self.input_discord_email)

        layout.addWidget(QLabel("Contraseña de Discord:"))
        self.input_discord_pass = QLineEdit("")
        self.input_discord_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_discord_pass.setPlaceholderText("Tu contraseña de Discord")
        layout.addWidget(self.input_discord_pass)

        # Servidor
        srv_layout = QHBoxLayout()
        srv_vbox = QVBoxLayout()
        srv_vbox.addWidget(QLabel("Servidor Conectado:"))
        lbl_server = QLabel("TODO COMICS 🍃 (ID: 977358920702119997)")
        lbl_server.setStyleSheet("color: #38bdf8; font-weight: 700;")
        srv_vbox.addWidget(lbl_server)
        srv_layout.addLayout(srv_vbox)
        layout.addLayout(srv_layout)

        # Botones de Acción
        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)

        self.btn_discord_login = QPushButton("🚀 Iniciar Sesión Asistido (con 2FA)")
        self.btn_discord_login.setProperty("class", "btn-primary")
        self.btn_discord_login.clicked.connect(self._start_discord_assisted_login)
        btn_box.addWidget(self.btn_discord_login)

        btn_discord_save = QPushButton("💾 Guardar en .env")
        btn_discord_save.clicked.connect(self._save_discord_credentials)
        btn_box.addWidget(btn_discord_save)

        btn_discord_logout = QPushButton("🗑️ Cerrar Sesión")
        btn_discord_logout.setStyleSheet("color: #f87171;")
        btn_discord_logout.clicked.connect(self._clear_discord_session)
        btn_box.addWidget(btn_discord_logout)

        layout.addLayout(btn_box)
        layout.addStretch()

    def _refresh_status(self):
        # Estado CRG
        if settings.CRG_USERNAME and settings.CRG_PASSWORD:
            self.lbl_crg_status.setText("🟢 Credenciales Guardadas & Activas")
            self.lbl_crg_status.setStyleSheet("color: #4ade80; font-weight: 700;")
        else:
            self.lbl_crg_status.setText("🔴 Sin Credenciales")
            self.lbl_crg_status.setStyleSheet("color: #f87171; font-weight: 700;")

        # Estado Discord
        if DiscordSessionManager.is_session_saved():
            self.lbl_discord_status.setText("🟢 Sesión Guardada & Activa")
            self.lbl_discord_status.setStyleSheet("color: #4ade80; font-weight: 700;")
        elif settings.DISCORD_EMAIL:
            self.lbl_discord_status.setText("🟡 Credenciales Listas (No logueado)")
            self.lbl_discord_status.setStyleSheet("color: #fbbf24; font-weight: 700;")
        else:
            self.lbl_discord_status.setText("🔴 Desconectado")
            self.lbl_discord_status.setStyleSheet("color: #f87171; font-weight: 700;")

    def _test_crg_login(self):
        user = self.input_crg_user.text().strip() or settings.CRG_USERNAME
        pwd = self.input_crg_pass.text().strip() or settings.CRG_PASSWORD
        if not user or not pwd:
            QMessageBox.warning(self, "Campos Vacíos", "Por favor introduce tu usuario y contraseña de CRG.")
            return

        self.btn_crg_test.setEnabled(False)
        self.btn_crg_test.setText("Probando conexión...")
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)

        self.crg_worker = CRGAuthWorker(user, pwd)
        self.crg_worker.finished.connect(self._on_crg_auth_finished)
        self.crg_worker.start()

    def _on_crg_auth_finished(self, success: bool, message: str):
        self.btn_crg_test.setEnabled(True)
        self.btn_crg_test.setText("⚡ Probar Conexión CRG")
        self.progress.setVisible(False)
        self._refresh_status()

        if success:
            QMessageBox.information(self, "Éxito CRG", message)
            if self.input_crg_user.text().strip() and self.input_crg_pass.text().strip():
                self._save_crg_credentials(silent=True)
        else:
            QMessageBox.critical(self, "Error CRG", message)

    def _save_crg_credentials(self, silent=False):
        user = self.input_crg_user.text().strip()
        pwd = self.input_crg_pass.text().strip()
        if not user or not pwd:
            if not silent:
                QMessageBox.warning(self, "Campos Vacíos", "Por favor introduce usuario y contraseña antes de guardar.")
            return
        self._update_env_file({"CRG_USERNAME": user, "CRG_PASSWORD": pwd})
        settings.CRG_USERNAME = user
        settings.CRG_PASSWORD = pwd
        self._refresh_status()
        self.credentials_updated.emit()
        if not silent:
            QMessageBox.information(self, "Guardado", "Credenciales de CRG guardadas en .env.")

    def _start_discord_assisted_login(self):
        email = self.input_discord_email.text().strip() or settings.DISCORD_EMAIL
        pwd = self.input_discord_pass.text().strip() or settings.DISCORD_PASSWORD
        if not email or not pwd:
            QMessageBox.warning(self, "Campos Vacíos", "Por favor introduce tu correo y contraseña de Discord.")
            return

        if self.input_discord_email.text().strip() and self.input_discord_pass.text().strip():
            self._save_discord_credentials(silent=True)

        self.btn_discord_login.setEnabled(False)
        self.btn_discord_login.setText("Abriendo ventana de Discord...")
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)

        self.discord_worker = DiscordAuthWorker(email, pwd, headless=False)
        self.discord_worker.finished.connect(self._on_discord_auth_finished)
        self.discord_worker.start()

    def _on_discord_auth_finished(self, success: bool, message: str):
        self.btn_discord_login.setEnabled(True)
        self.btn_discord_login.setText("🚀 Iniciar Sesión Asistido (con 2FA)")
        self.progress.setVisible(False)
        self._refresh_status()

        if success:
            QMessageBox.information(self, "Éxito Discord", message)
        else:
            QMessageBox.critical(self, "Error Discord", message)

    def _save_discord_credentials(self, silent=False):
        email = self.input_discord_email.text().strip()
        pwd = self.input_discord_pass.text().strip()
        self._update_env_file({
            "DISCORD_EMAIL": email,
            "DISCORD_PASSWORD": pwd,
            "DISCORD_SERVER_NAME": "TODO COMICS 🍃",
            "DISCORD_SERVER_ID": "977358920702119997"
        })
        settings.DISCORD_EMAIL = email
        settings.DISCORD_PASSWORD = pwd
        self._refresh_status()
        self.credentials_updated.emit()
        if not silent:
            QMessageBox.information(self, "Guardado", "Credenciales de Discord guardadas en .env.")

    def _clear_discord_session(self):
        if settings.DISCORD_SESSION_FILE.exists():
            try:
                settings.DISCORD_SESSION_FILE.unlink()
                QMessageBox.information(self, "Sesión Eliminada", "Se ha cerrado la sesión de Discord y eliminado el archivo de cookies.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo eliminar la sesión: {e}")
        else:
            QMessageBox.information(self, "Información", "No había ninguna sesión de Discord guardada.")
        self._refresh_status()

    def _update_env_file(self, new_vars: dict):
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

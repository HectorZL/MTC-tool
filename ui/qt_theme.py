"""
MTC-P - Tema y Estilos QSS Modernos para PyQt6 (Dark Glassmorphism)
"""

QT_STYLESHEET = """
/* ==========================================================================
   MTC-P HUB - PyQt6 Dark Theme QSS
   ========================================================================== */

QMainWindow, QWidget#CentralWidget {
    background-color: #070a12;
    color: #f8fafc;
    font-family: 'Segoe UI', 'Outfit', sans-serif;
    font-size: 13px;
}

/* Scrollbars */
QScrollBar:vertical {
    border: none;
    background: rgba(15, 23, 42, 0.6);
    width: 8px;
    border-radius: 4px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.15);
    min-height: 25px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(99, 102, 241, 0.5);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background: rgba(15, 23, 42, 0.6);
    height: 8px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background: rgba(255, 255, 255, 0.15);
    min-width: 25px;
    border-radius: 4px;
}

/* GroupBoxes / Cards */
QGroupBox, QFrame.card-panel {
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 16px;
    margin-top: 10px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 10px;
    color: #818cf8;
    font-weight: 700;
    font-size: 14px;
}

/* LineEdit / Inputs */
QLineEdit {
    background: rgba(15, 23, 42, 0.95);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 8px;
    padding: 10px 14px;
    color: #ffffff;
    font-size: 14px;
    selection-background-color: #6366f1;
}
QLineEdit:focus {
    border: 1px solid #6366f1;
    background: rgba(20, 30, 55, 0.95);
}

/* SpinBox */
QSpinBox {
    background: rgba(15, 23, 42, 0.95);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 6px;
    padding: 6px 10px;
    color: #38bdf8;
    font-weight: 700;
    font-size: 14px;
}
QSpinBox:focus {
    border-color: #38bdf8;
}

/* Buttons */
QPushButton {
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.1);
    color: #e2e8f0;
    padding: 8px 16px;
    border-radius: 8px;
    font-weight: 600;
    font-size: 13px;
}
QPushButton:hover {
    background: rgba(255, 255, 255, 0.12);
    border-color: rgba(255, 255, 255, 0.2);
}
QPushButton:pressed {
    background: rgba(255, 255, 255, 0.04);
}
QPushButton:disabled {
    background: rgba(255, 255, 255, 0.02);
    color: #475569;
    border-color: rgba(255, 255, 255, 0.04);
}

QPushButton.btn-primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6366f1, stop:1 #8b5cf6);
    color: #ffffff;
    border: none;
    font-weight: 700;
}
QPushButton.btn-primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #4f46e5, stop:1 #7c3aed);
}

QPushButton.btn-glow {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #06b6d4, stop:1 #10b981);
    color: #000000;
    font-weight: 800;
    border: none;
}
QPushButton.btn-glow:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #22d3ee, stop:1 #34d399);
}

QPushButton.btn-emule {
    background: rgba(6, 182, 212, 0.15);
    border: 1px solid rgba(6, 182, 212, 0.4);
    color: #38bdf8;
    font-weight: 700;
}
QPushButton.btn-emule:hover {
    background: rgba(6, 182, 212, 0.3);
    color: #ffffff;
}

QPushButton.btn-tag {
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.08);
    color: #94a3b8;
    border-radius: 12px;
    padding: 4px 12px;
    font-size: 12px;
}
QPushButton.btn-tag:hover {
    background: rgba(99, 102, 241, 0.2);
    color: #a5b4fc;
    border-color: #6366f1;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid rgba(255, 255, 255, 0.08);
    background: rgba(15, 23, 42, 0.7);
    border-radius: 12px;
}
QTabBar::tab {
    background: transparent;
    color: #94a3b8;
    padding: 10px 20px;
    font-weight: 600;
    font-size: 13px;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:selected {
    color: #38bdf8;
    border-bottom: 2px solid #06b6d4;
}
QTabBar::tab:hover {
    color: #ffffff;
}

/* Tables */
QTableWidget {
    background: rgba(10, 15, 29, 0.8);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 8px;
    gridline-color: rgba(255, 255, 255, 0.04);
    color: #f1f5f9;
    selection-background-color: rgba(99, 102, 241, 0.25);
    selection-color: #ffffff;
}
QHeaderView::section {
    background: rgba(15, 23, 42, 0.95);
    color: #94a3b8;
    padding: 8px 12px;
    font-weight: 700;
    font-size: 12px;
    border: none;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

/* Checkbox */
QCheckBox {
    color: #cbd5e1;
    spacing: 8px;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid rgba(255, 255, 255, 0.2);
    background: rgba(255, 255, 255, 0.06);
}
QCheckBox::indicator:checked {
    background: #6366f1;
    border-color: #6366f1;
}

/* Progress Bar */
QProgressBar {
    background: rgba(0, 0, 0, 0.5);
    border-radius: 4px;
    text-align: center;
    color: #ffffff;
    font-weight: 700;
    font-size: 11px;
    height: 12px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #06b6d4, stop:1 #10b981);
    border-radius: 4px;
}

/* Labels */
QLabel.heading-1 {
    font-size: 22px;
    font-weight: 800;
    color: #ffffff;
}
QLabel.heading-2 {
    font-size: 16px;
    font-weight: 700;
    color: #f1f5f9;
}
QLabel.text-muted {
    color: #94a3b8;
    font-size: 12px;
}
QLabel.badge-cyan {
    background: rgba(6, 182, 212, 0.15);
    color: #38bdf8;
    border: 1px solid rgba(6, 182, 212, 0.3);
    border-radius: 4px;
    padding: 2px 6px;
    font-weight: 700;
    font-size: 11px;
}
QLabel.badge-emerald {
    background: rgba(16, 185, 129, 0.15);
    color: #34d399;
    border: 1px solid rgba(16, 185, 129, 0.3);
    border-radius: 4px;
    padding: 2px 6px;
    font-weight: 700;
    font-size: 11px;
}
QLabel.badge-amber {
    background: rgba(245, 158, 11, 0.15);
    color: #fbbf24;
    border: 1px solid rgba(245, 158, 11, 0.3);
    border-radius: 4px;
    padding: 2px 6px;
    font-weight: 700;
    font-size: 11px;
}
"""

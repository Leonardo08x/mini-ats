"""Tema visual (QSS) e componentes auxiliares de estilo da interface PyQt6."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QWidget

PALETA = {
    "primaria": "#2563eb",
    "primaria_hover": "#1d4ed8",
    "sucesso": "#059669",
    "sucesso_bg": "#ecfdf5",
    "alerta": "#d97706",
    "alerta_bg": "#fffbeb",
    "perigo": "#dc2626",
    "perigo_bg": "#fef2f2",
    "neutro": "#475569",
    "neutro_bg": "#f1f5f9",
    "roxo": "#4f46e5",
    "roxo_bg": "#eef2ff",
}

ESTILO_QSS = """
QMainWindow, QDialog {
    background-color: #f8fafc;
    color: #0f172a;
    font-family: "Inter", "Segoe UI", "Ubuntu", "Noto Sans", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #0f172a;
}

QTabWidget#abasPrincipais::pane {
    border: 1px solid #e2e8f0;
    background: #f8fafc;
    border-radius: 8px;
    top: -1px;
}

QTabWidget#abasPrincipais > QTabBar::tab {
    background: #e2e8f0;
    color: #334155;
    font-weight: 600;
    font-size: 13px;
    padding: 10px 18px;
    margin-right: 6px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}

QTabWidget#abasPrincipais > QTabBar::tab:selected {
    background: #2563eb;
    color: #ffffff;
}

QTabWidget#abasPrincipais > QTabBar::tab:hover:!selected {
    background: #cbd5e1;
}

QFrame#card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}

QFrame#bannerEtico {
    background-color: #eff6ff;
    border: 1px solid #bfdbfe;
    border-radius: 8px;
}

QFrame#bannerAlerta {
    background-color: #fffbeb;
    border: 1px solid #fde68a;
    border-radius: 8px;
}

QLabel#tituloSecao {
    font-size: 15px;
    font-weight: 700;
    color: #0f172a;
}

QLabel#subtitulo {
    font-size: 12px;
    color: #475569;
}

QLabel#rotuloCampo {
    font-size: 11px;
    font-weight: 700;
    color: #64748b;
    text-transform: uppercase;
}

QLabel#valorDestaque {
    font-size: 16px;
    font-weight: 700;
    color: #0f172a;
}

QPushButton {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 7px 13px;
    font-weight: 600;
    color: #1e293b;
}

QPushButton:hover {
    background-color: #f1f5f9;
    border-color: #94a3b8;
}

QPushButton:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QPushButton#primario {
    background-color: #2563eb;
    border: 1px solid #1d4ed8;
    color: #ffffff;
}

QPushButton#primario:hover {
    background-color: #1d4ed8;
}

QPushButton#primario:disabled {
    background-color: #93c5fd;
    border-color: #93c5fd;
    color: #ffffff;
}

QPushButton#sucesso {
    background-color: #059669;
    border: 1px solid #047857;
    color: #ffffff;
}

QPushButton#sucesso:hover {
    background-color: #047857;
}

QPushButton#perigo {
    background-color: #ffffff;
    border: 1px solid #fca5a5;
    color: #b91c1c;
}

QPushButton#perigo:hover {
    background-color: #fef2f2;
}

QLineEdit, QPlainTextEdit, QTextEdit, QComboBox {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 9px;
    color: #0f172a;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}

QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #2563eb;
}

QListWidget {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 4px;
    outline: none;
}

QListWidget::item {
    padding: 8px 10px;
    border-radius: 6px;
    margin-bottom: 2px;
}

QListWidget::item:selected {
    background-color: #dbeafe;
    color: #1e3a8a;
    font-weight: 600;
}

QListWidget::item:hover:!selected {
    background-color: #f1f5f9;
}

QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    gridline-color: #f1f5f9;
    selection-background-color: #dbeafe;
    selection-color: #0f172a;
}

QHeaderView::section {
    background-color: #f1f5f9;
    color: #334155;
    font-weight: 700;
    font-size: 12px;
    padding: 8px 8px;
    border: none;
    border-bottom: 1px solid #cbd5e1;
    border-right: 1px solid #e2e8f0;
}

QScrollArea {
    border: none;
    background: transparent;
}

QStatusBar {
    background-color: #ffffff;
    border-top: 1px solid #e2e8f0;
    color: #475569;
}
"""


def criar_badge(texto: str, tom: str = "neutro", parent: QWidget | None = None) -> QLabel:
    """Cria uma etiqueta estilo 'pill/chip' para habilidades, alertas e status."""
    estilos = {
        "sucesso": ("#065f46", "#d1fae5", "#6ee7b7"),
        "alerta": ("#92400e", "#fef3c7", "#fcd34d"),
        "perigo": ("#991b1b", "#fee2e2", "#fca5a5"),
        "info": ("#1e40af", "#dbeafe", "#93c5fd"),
        "roxo": ("#3730a3", "#e0e7ff", "#a5b4fc"),
        "neutro": ("#334155", "#f1f5f9", "#cbd5e1"),
    }
    fg, bg, borda = estilos.get(tom, estilos["neutro"])
    lbl = QLabel(texto, parent)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(
        f"background-color: {bg}; color: {fg}; border: 1px solid {borda}; "
        "border-radius: 10px; padding: 3px 9px; font-size: 11px; font-weight: 600;"
    )
    return lbl


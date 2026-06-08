STYLE = """
QDialog, QWidget {
    font-family: -apple-system, "SF Pro Text", "Segoe UI", sans-serif;
}
QPushButton {
    border: 1px solid #4a82cc;
    border-radius: 6px;
    padding: 5px 14px;
    font-size: 12px;
    background: #4a82cc;
    color: white;
    font-weight: 600;
    min-height: 26px;
}
QPushButton:hover  { background: #5892dc; border-color: #5892dc; }
QPushButton:pressed { background: #3872bc; }
QPushButton:disabled {
    background: rgba(74,130,204,0.25);
    border-color: rgba(74,130,204,0.25);
    color: rgba(255,255,255,0.45);
}
QPushButton#secondary {
    background: transparent;
    color: #4a82cc;
    border: 1px solid rgba(74,130,204,0.5);
}
QPushButton#secondary:hover { background: rgba(74,130,204,0.10); }
QPushButton#danger {
    background: #c05050;
    border-color: #c05050;
}
QPushButton#danger:hover { background: #d06060; border-color: #d06060; }
QPushButton#success {
    background: #3a9e6a;
    border-color: #3a9e6a;
}
QPushButton#success:hover { background: #4aae7a; }
QLineEdit, QTextEdit, QPlainTextEdit {
    border: 1px solid palette(mid);
    border-radius: 5px;
    padding: 5px 8px;
    background: palette(base);
    font-size: 12px;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border-color: #4a82cc;
    outline: none;
}
QSpinBox {
    border: 1px solid palette(mid);
    border-radius: 5px;
    padding: 4px 6px;
    background: palette(base);
    min-height: 26px;
}
QComboBox {
    border: 1px solid palette(mid);
    border-radius: 5px;
    padding: 4px 8px;
    background: palette(base);
    min-height: 26px;
}
QComboBox:focus { border-color: #4a82cc; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QTabWidget::pane {
    border: 1px solid palette(mid);
    border-top: none;
}
QTabBar::tab {
    padding: 8px 20px;
    font-size: 12px;
    border: 1px solid palette(mid);
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    color: #4a82cc;
    font-weight: 700;
    border-bottom: 1px solid palette(window);
}
QLabel#section_label {
    font-size: 10px;
    font-weight: 700;
    color: palette(placeholderText);
    letter-spacing: 0.8px;
}
QCheckBox { font-size: 12px; }
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid palette(mid);
    border-radius: 3px;
}
QCheckBox::indicator:checked {
    background: #4a82cc;
    border-color: #4a82cc;
}
"""

HEADER_STYLE = "background: #1a2440;"
HEADER_TITLE_STYLE = "color: white; font-size: 15px; font-weight: 700; background: transparent;"
HEADER_SUB_STYLE = "color: rgba(255,255,255,0.55); font-size: 11px; background: transparent;"

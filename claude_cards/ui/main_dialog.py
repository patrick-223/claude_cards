from aqt.qt import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                    QTabWidget, QWidget, Qt)
from aqt import mw
from .styles import STYLE, HEADER_STYLE, HEADER_TITLE_STYLE, HEADER_SUB_STYLE

ADDON_NAME = "claude_cards"


class ClaudeCardDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent or mw)
        self.setWindowTitle("Claude Card Maker")
        self.setMinimumSize(740, 640)
        self.setWindowFlags(Qt.WindowType.Window)
        self.setStyleSheet(STYLE)
        self._build_ui()

    def _build_ui(self):
        config = mw.addonManager.getConfig(ADDON_NAME) or {}
        features = config.get("features", {})

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._make_header())

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        if features.get("card_generation", True):
            from .generate_tab import GenerateTab
            self.generate_tab = GenerateTab(config, self)
            self.tabs.addTab(self.generate_tab, "Generate Cards")

        if features.get("qbank_mode", True):
            from .qbank_tab import QBankTab
            self.qbank_tab = QBankTab(config, self)
            self.tabs.addTab(self.qbank_tab, "Q-Bank")

        if features.get("update_by_tag", True):
            from .update_tab import UpdateTab
            self.update_tab = UpdateTab(config, self)
            self.tabs.addTab(self.update_tab, "Update by Tag")

        from .settings_tab import SettingsTab
        self.settings_tab = SettingsTab(config, self)
        self.tabs.addTab(self.settings_tab, "Settings")

        root.addWidget(self.tabs)

    def _make_header(self) -> QWidget:
        w = QWidget()
        w.setFixedHeight(50)
        w.setStyleSheet(HEADER_STYLE)

        lay = QHBoxLayout(w)
        lay.setContentsMargins(18, 0, 18, 0)

        title = QLabel("Claude Card Maker")
        title.setStyleSheet(HEADER_TITLE_STYLE)
        sub = QLabel("AI-powered medical flashcards  •  AnKing + Australian guidelines")
        sub.setStyleSheet(HEADER_SUB_STYLE)

        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(title)
        col.addWidget(sub)
        lay.addLayout(col)
        lay.addStretch()
        return w

    def refresh_config(self):
        """Called after settings are saved — lets tabs pick up new config."""
        config = mw.addonManager.getConfig(ADDON_NAME) or {}
        for attr in ("generate_tab", "qbank_tab", "update_tab", "settings_tab"):
            tab = getattr(self, attr, None)
            if tab:
                tab.config = config

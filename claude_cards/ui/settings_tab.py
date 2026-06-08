from aqt.qt import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                    QPushButton, QComboBox, QCheckBox, QFrame, QFileDialog,
                    QSpinBox, Qt)
from aqt import mw
from aqt.utils import showInfo

ADDON_NAME = "claude_cards"


class SettingsTab(QWidget):
    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.config = dict(config)
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(14)

        # ── Claude ────────────────────────────────────────────────────────
        self._section("CLAUDE CLI", lay)
        claude_row = QHBoxLayout()
        self._claude_input = QLineEdit(self.config.get("claude_path", "/opt/homebrew/bin/claude"))
        self._claude_input.setPlaceholderText("/opt/homebrew/bin/claude")
        browse_btn = QPushButton("Browse")
        browse_btn.setObjectName("secondary")
        browse_btn.setFixedWidth(74)
        browse_btn.clicked.connect(self._browse_claude)
        claude_row.addWidget(self._claude_input)
        claude_row.addWidget(browse_btn)
        lay.addLayout(claude_row)

        # Timeout
        timeout_row = QHBoxLayout()
        timeout_row.addWidget(QLabel("Response timeout (seconds):"))
        self._timeout_spin = QSpinBox()
        self._timeout_spin.setRange(60, 600)
        self._timeout_spin.setSingleStep(30)
        self._timeout_spin.setValue(self.config.get("claude_timeout", 300))
        self._timeout_spin.setFixedWidth(80)
        timeout_row.addWidget(self._timeout_spin)
        timeout_row.addStretch()
        lay.addLayout(timeout_row)

        verify_btn = QPushButton("Test Connection")
        verify_btn.setObjectName("secondary")
        verify_btn.setFixedWidth(140)
        verify_btn.clicked.connect(self._test_claude)
        self._verify_lbl = QLabel("")
        self._verify_lbl.setStyleSheet("font-size: 11px;")
        verify_row = QHBoxLayout()
        verify_row.addWidget(verify_btn)
        verify_row.addWidget(self._verify_lbl)
        verify_row.addStretch()
        lay.addLayout(verify_row)

        sep1 = QFrame(); sep1.setFrameShape(QFrame.Shape.HLine)
        sep1.setStyleSheet("color: palette(mid);"); lay.addWidget(sep1)

        # ── Default deck + note type ───────────────────────────────────────
        self._section("DEFAULTS", lay)
        defaults_row = QHBoxLayout()
        defaults_row.setSpacing(14)

        deck_col = QVBoxLayout()
        deck_col.addWidget(QLabel("Default Deck"))
        self._deck_combo = QComboBox()
        self._populate_decks()
        deck_col.addWidget(self._deck_combo)
        defaults_row.addLayout(deck_col, 2)

        type_col = QVBoxLayout()
        type_col.addWidget(QLabel("Default Note Type"))
        self._type_combo = QComboBox()
        self._populate_note_types()
        type_col.addWidget(self._type_combo)
        defaults_row.addLayout(type_col, 2)

        lay.addLayout(defaults_row)

        # Q-Bank search deck
        qb_col = QVBoxLayout()
        qb_col.addWidget(QLabel("Q-Bank Library Search Deck  (leave blank to search all decks)"))
        self._qb_deck_combo = QComboBox()
        self._populate_qb_deck()
        qb_col.addWidget(self._qb_deck_combo)
        lay.addLayout(qb_col)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet("color: palette(mid);"); lay.addWidget(sep2)

        # ── Images ────────────────────────────────────────────────────────
        self._section("IMAGES", lay)

        bing_row = QHBoxLayout()
        bing_lbl = QLabel("Bing Image API key:")
        bing_lbl.setFixedWidth(160)
        bing_row.addWidget(bing_lbl)
        self._bing_input = QLineEdit(self.config.get("bing_api_key", ""))
        self._bing_input.setPlaceholderText("paste key from portal.azure.com → Bing Search v7")
        self._bing_input.setEchoMode(QLineEdit.EchoMode.Password)
        bing_row.addWidget(self._bing_input)
        lay.addLayout(bing_row)

        img_field_row = QHBoxLayout()
        img_field_lbl = QLabel("Image target field:")
        img_field_lbl.setFixedWidth(160)
        img_field_row.addWidget(img_field_lbl)
        self._img_field_input = QLineEdit(self.config.get("image_field", "Lecture Notes"))
        self._img_field_input.setPlaceholderText("Lecture Notes")
        img_field_row.addWidget(self._img_field_input)
        lay.addLayout(img_field_row)

        img_count_row = QHBoxLayout()
        img_count_lbl = QLabel("Image options per card:")
        img_count_lbl.setFixedWidth(160)
        img_count_row.addWidget(img_count_lbl)
        self._img_limit_spin = QSpinBox()
        self._img_limit_spin.setRange(1, 8)
        self._img_limit_spin.setValue(self.config.get("image_limit", 5))
        self._img_limit_spin.setFixedWidth(60)
        img_count_row.addWidget(self._img_limit_spin)
        img_count_row.addStretch()
        lay.addLayout(img_count_row)

        self._internal_browser_cb = QCheckBox(
            "Open search buttons in Anki window  (uncheck to use system browser)"
        )
        self._internal_browser_cb.setChecked(self.config.get("use_internal_browser", True))
        lay.addWidget(self._internal_browser_cb)

        sep3 = QFrame(); sep3.setFrameShape(QFrame.Shape.HLine)
        sep3.setStyleSheet("color: palette(mid);"); lay.addWidget(sep3)

        # ── Features ──────────────────────────────────────────────────────
        self._section("FEATURES", lay)
        feats = self.config.get("features", {})
        self._feat_gen = QCheckBox("Card Generation mode")
        self._feat_gen.setChecked(feats.get("card_generation", True))
        self._feat_qb = QCheckBox("Q-Bank mode")
        self._feat_qb.setChecked(feats.get("qbank_mode", True))
        self._feat_wa = QCheckBox("Prefer WA / Australian guidelines")
        self._feat_wa.setChecked(self.config.get("prefer_wa_sources", True))
        lay.addWidget(self._feat_gen)
        lay.addWidget(self._feat_qb)
        lay.addWidget(self._feat_wa)

        lay.addStretch()

        # ── Save ──────────────────────────────────────────────────────────
        save_btn = QPushButton("Save Settings")
        save_btn.setMinimumHeight(38)
        save_btn.clicked.connect(self._save)
        lay.addWidget(save_btn)

        self._save_lbl = QLabel("")
        self._save_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._save_lbl.setStyleSheet("font-size: 11px; color: #3a9e6a;")
        lay.addWidget(self._save_lbl)

    # ── helpers ────────────────────────────────────────────────────────────

    def _section(self, text: str, layout):
        lbl = QLabel(text)
        lbl.setObjectName("section_label")
        layout.addWidget(lbl)

    def _populate_decks(self):
        self._deck_combo.clear()
        try:
            names = sorted(mw.col.decks.all_names())
        except Exception:
            names = []
        for n in names:
            self._deck_combo.addItem(n)
        saved = self.config.get("deck", "")
        idx = self._deck_combo.findText(saved) if saved else -1
        if idx >= 0:
            self._deck_combo.setCurrentIndex(idx)

    def _populate_note_types(self):
        self._type_combo.clear()
        try:
            models = sorted(mw.col.models.all(), key=lambda m: m["name"])
        except Exception:
            models = []
        saved = self.config.get("note_type", "")
        default_idx = 0
        for i, m in enumerate(models):
            self._type_combo.addItem(m["name"])
            if saved and m["name"] == saved:
                default_idx = i
            elif not saved and "anking" in m["name"].lower():
                default_idx = i
        self._type_combo.setCurrentIndex(default_idx)

    def _populate_qb_deck(self):
        self._qb_deck_combo.clear()
        self._qb_deck_combo.addItem("All Decks")
        try:
            names = sorted(mw.col.decks.all_names())
            for n in names:
                self._qb_deck_combo.addItem(n)
        except Exception:
            pass
        saved = self.config.get("qbank_search_deck", "")
        if saved:
            idx = self._qb_deck_combo.findText(saved)
            if idx >= 0:
                self._qb_deck_combo.setCurrentIndex(idx)

    def _browse_claude(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Claude Binary", "/opt/homebrew/bin")
        if path:
            self._claude_input.setText(path)

    def _test_claude(self):
        import threading
        path = self._claude_input.text().strip()
        self._verify_lbl.setText("Testing…")
        self._verify_lbl.setStyleSheet("font-size: 11px; color: palette(placeholderText);")

        def _run():
            try:
                from ..claude_bridge import run_claude
                resp = run_claude("Reply with exactly: OK", claude_path=path, timeout=30)
                ok = "OK" in resp.upper()
                mw.taskman.run_on_main(lambda: self._verify_result(ok, resp))
            except Exception as e:
                err = str(e)
                mw.taskman.run_on_main(lambda: self._verify_result(False, err))

        threading.Thread(target=_run, daemon=True).start()

    def _verify_result(self, ok: bool, detail: str):
        if ok:
            self._verify_lbl.setText("✓ Claude is responding")
            self._verify_lbl.setStyleSheet("font-size: 11px; color: #3a9e6a;")
        else:
            short = detail[:120]
            self._verify_lbl.setText(f"✗ {short}")
            self._verify_lbl.setStyleSheet("font-size: 11px; color: #c05050;")

    def _save(self):
        qb_deck = self._qb_deck_combo.currentText()
        if qb_deck == "All Decks":
            qb_deck = ""

        new_config = {
            "claude_path": self._claude_input.text().strip(),
            "claude_timeout": self._timeout_spin.value(),
            "deck": self._deck_combo.currentText(),
            "note_type": self._type_combo.currentText(),
            "qbank_search_deck": qb_deck,
            "bing_api_key": self._bing_input.text().strip(),
            "image_field": self._img_field_input.text().strip() or "Lecture Notes",
            "image_limit": self._img_limit_spin.value(),
            "use_internal_browser": self._internal_browser_cb.isChecked(),
            "prefer_wa_sources": self._feat_wa.isChecked(),
            "num_cards": self.config.get("num_cards", 5),
            "tags": self.config.get("tags", []),
            "shortcut": self.config.get("shortcut", "Ctrl+Alt+C"),
            "features": {
                "card_generation": self._feat_gen.isChecked(),
                "qbank_mode": self._feat_qb.isChecked(),
            },
        }

        mw.addonManager.writeConfig(ADDON_NAME, new_config)
        self.config = new_config

        # Propagate to sibling tabs
        parent = self.window()
        if hasattr(parent, "refresh_config"):
            parent.refresh_config()

        self._save_lbl.setText("Settings saved.")
        from aqt.qt import QTimer
        QTimer.singleShot(3000, lambda: self._save_lbl.setText(""))

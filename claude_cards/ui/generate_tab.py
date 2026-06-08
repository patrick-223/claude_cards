import os
import threading

from aqt.qt import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                    QPushButton, QTextEdit, QSpinBox, QComboBox, QCheckBox,
                    QFileDialog, QScrollArea, Qt, QSizePolicy)
from aqt import mw
from aqt.utils import showWarning

ADDON_NAME = "claude_cards"


class GenerateTab(QWidget):
    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.config = config
        self._pdf_path = None
        self._pdf_text = None
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        # ── Topic ──────────────────────────────────────────────────────────
        self._section("TOPIC / CLINICAL QUESTION", lay)
        self.topic_input = QTextEdit()
        self.topic_input.setPlaceholderText(
            "e.g. 'Management of acute otitis media in children < 2 years'\n"
            "'First-line antibiotics for community-acquired pneumonia in adults'"
        )
        self.topic_input.setMinimumHeight(80)
        self.topic_input.setMaximumHeight(110)
        lay.addWidget(self.topic_input)

        # ── Source material ─────────────────────────────────────────────────
        self._section("SOURCE MATERIAL  (optional — paste or upload guideline text)", lay)

        # PDF row
        pdf_row = QHBoxLayout()
        self.pdf_status = QLabel("No PDF loaded")
        self.pdf_status.setStyleSheet("color: palette(placeholderText); font-size: 11px;")
        self.pdf_status.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.clear_pdf_btn = QPushButton("✕ Clear")
        self.clear_pdf_btn.setObjectName("secondary")
        self.clear_pdf_btn.setFixedWidth(70)
        self.clear_pdf_btn.setVisible(False)
        self.clear_pdf_btn.clicked.connect(self._clear_pdf)
        self.upload_btn = QPushButton("Upload PDF")
        self.upload_btn.setObjectName("secondary")
        self.upload_btn.setFixedWidth(100)
        self.upload_btn.clicked.connect(self._upload_pdf)
        pdf_row.addWidget(self.pdf_status)
        pdf_row.addWidget(self.clear_pdf_btn)
        pdf_row.addWidget(self.upload_btn)
        lay.addLayout(pdf_row)

        # Text paste area (eTG, RACGP, TGA PI, etc.)
        self.source_paste = QTextEdit()
        self.source_paste.setPlaceholderText(
            "Paste guideline text here (eTG Complete, RACGP, TGA Product Information, RCH, RANZCOG…)\n"
            "Copy the relevant section from your institutional access and paste it — Claude will treat this as the authoritative source."
        )
        self.source_paste.setMinimumHeight(70)
        self.source_paste.setMaximumHeight(120)
        lay.addWidget(self.source_paste)

        # ── Settings ────────────────────────────────────────────────────────
        self._section("CARD SETTINGS", lay)
        settings_row = QHBoxLayout()
        settings_row.setSpacing(14)

        deck_col = QVBoxLayout()
        deck_col.addWidget(QLabel("Deck"))
        self.deck_combo = QComboBox()
        self._populate_decks()
        deck_col.addWidget(self.deck_combo)
        settings_row.addLayout(deck_col, 3)

        type_col = QVBoxLayout()
        type_col.addWidget(QLabel("Note Type"))
        self.type_combo = QComboBox()
        self._populate_note_types()
        type_col.addWidget(self.type_combo)
        settings_row.addLayout(type_col, 3)

        num_col = QVBoxLayout()
        num_col.addWidget(QLabel("Cards"))
        self.num_spin = QSpinBox()
        self.num_spin.setRange(1, 20)
        self.num_spin.setValue(self.config.get("num_cards", 5))
        num_col.addWidget(self.num_spin)
        settings_row.addLayout(num_col, 1)

        lay.addLayout(settings_row)

        # ── Tags ────────────────────────────────────────────────────────────
        self._section("TAGS  (space-separated)", lay)
        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("e.g.  ENT  paediatrics  antibiotic")
        saved = self.config.get("tags", [])
        if saved:
            self.tags_input.setText(" ".join(saved))
        lay.addWidget(self.tags_input)

        lay.addStretch()

        # ── Research option ─────────────────────────────────────────────────
        self._research_cb = QCheckBox(
            "Research topic from LITFL, StatPearls, DermNet, Radiopaedia before generating"
        )
        self._research_cb.setChecked(True)
        self._research_cb.setStyleSheet("font-size: 11px;")
        lay.addWidget(self._research_cb)

        # ── Generate button ─────────────────────────────────────────────────
        self.gen_btn = QPushButton("Generate Cards")
        self.gen_btn.setMinimumHeight(40)
        self.gen_btn.setStyleSheet(
            "QPushButton { font-size: 14px; }"
            "QPushButton:hover { background: #5892dc; }"
        )
        self.gen_btn.clicked.connect(self._generate)
        lay.addWidget(self.gen_btn)

        self.status_lbl = QLabel("")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_lbl.setStyleSheet("font-size: 11px; color: palette(placeholderText);")
        lay.addWidget(self.status_lbl)

    # ── helpers ────────────────────────────────────────────────────────────

    def _section(self, text: str, layout):
        lbl = QLabel(text)
        lbl.setObjectName("section_label")
        layout.addWidget(lbl)

    def _populate_decks(self):
        self.deck_combo.clear()
        try:
            names = sorted(mw.col.decks.all_names())
        except Exception:
            names = []
        for n in names:
            self.deck_combo.addItem(n)
        saved = self.config.get("deck", "")
        idx = self.deck_combo.findText(saved) if saved else -1
        if idx >= 0:
            self.deck_combo.setCurrentIndex(idx)

    def _populate_note_types(self):
        self.type_combo.clear()
        try:
            models = sorted(mw.col.models.all(), key=lambda m: m["name"])
        except Exception:
            models = []
        saved = self.config.get("note_type", "")
        default_idx = 0
        for i, m in enumerate(models):
            self.type_combo.addItem(m["name"])
            if saved and m["name"] == saved:
                default_idx = i
            elif not saved and "anking" in m["name"].lower():
                default_idx = i
        self.type_combo.setCurrentIndex(default_idx)

    # ── PDF ────────────────────────────────────────────────────────────────

    def _upload_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", "PDF Files (*.pdf)")
        if not path:
            return
        self.upload_btn.setEnabled(False)
        self.pdf_status.setText("Extracting text…")
        self.pdf_status.setStyleSheet("color: palette(placeholderText); font-size: 11px;")

        def _run():
            try:
                from ..pdf_handler import extract_pdf_text
                text = extract_pdf_text(path)
                mw.taskman.run_on_main(lambda: self._pdf_ready(path, text))
            except Exception as e:
                err = str(e)
                mw.taskman.run_on_main(lambda: self._pdf_error(err))

        threading.Thread(target=_run, daemon=True).start()

    def _pdf_ready(self, path: str, text: str):
        self._pdf_path = path
        self._pdf_text = text
        name = os.path.basename(path)
        words = len(text.split())
        self.pdf_status.setText(f"✓  {name}  ({words:,} words extracted)")
        self.pdf_status.setStyleSheet("color: #3a9e6a; font-size: 11px;")
        self.clear_pdf_btn.setVisible(True)
        self.upload_btn.setEnabled(True)

    def _pdf_error(self, msg: str):
        self.pdf_status.setText("PDF extraction failed")
        self.pdf_status.setStyleSheet("color: #c05050; font-size: 11px;")
        self.upload_btn.setEnabled(True)
        showWarning(f"Could not read PDF:\n\n{msg}")

    def _clear_pdf(self):
        self._pdf_path = None
        self._pdf_text = None
        self.pdf_status.setText("No PDF loaded")
        self.pdf_status.setStyleSheet("color: palette(placeholderText); font-size: 11px;")
        self.clear_pdf_btn.setVisible(False)

    # ── Generate ───────────────────────────────────────────────────────────

    def _generate(self):
        topic = self.topic_input.toPlainText().strip()
        pasted = self.source_paste.toPlainText().strip()

        # Combine PDF text and pasted text; pasted text goes first (user's choice)
        source_parts = []
        if pasted:
            source_parts.append(pasted)
        if self._pdf_text:
            source_parts.append(self._pdf_text)
        combined_source = "\n\n---\n\n".join(source_parts) if source_parts else None

        if not topic and not combined_source:
            showWarning("Enter a topic or provide source material before generating.")
            return

        deck = self.deck_combo.currentText()
        note_type = self.type_combo.currentText()
        num = self.num_spin.value()
        tags = [t for t in self.tags_input.text().split() if t]
        claude_path = self.config.get("claude_path", "/opt/homebrew/bin/claude")
        timeout = self.config.get("claude_timeout", 300)

        do_research = self._research_cb.isChecked()

        self.gen_btn.setEnabled(False)
        self.status_lbl.setText(
            "Fetching sources from LITFL, StatPearls…" if do_research
            else "Generating… Claude is writing cards"
        )

        def _run():
            try:
                source_text = combined_source or ""

                if do_research:
                    from ..web_research import research_topic
                    researched = research_topic(topic or "")
                    if researched:
                        # Research goes first so Claude prioritises it over its training data
                        source_text = researched + ("\n\n---\n\n" + source_text if source_text else "")
                    mw.taskman.run_on_main(lambda: self.status_lbl.setText(
                        "Sources fetched — generating cards…" if researched
                        else "No live sources found — generating from training data…"
                    ))

                from ..card_generator import generate_cards
                cards = generate_cards(topic, num, claude_path,
                                       pdf_text=source_text or None,
                                       timeout=timeout)
                mw.taskman.run_on_main(lambda: self._on_done(cards, deck, note_type, tags))
            except Exception as e:
                err = str(e)
                mw.taskman.run_on_main(lambda: self._on_error(err))

        threading.Thread(target=_run, daemon=True).start()

    def _on_done(self, cards: list, deck: str, note_type: str, tags: list):
        self.gen_btn.setEnabled(True)
        self.status_lbl.setText("")
        from .review_dialog import ReviewDialog
        dlg = ReviewDialog(cards, deck, note_type, tags, self.config, parent=self.window())
        dlg.exec()

    def _on_error(self, msg: str):
        self.gen_btn.setEnabled(True)
        self.status_lbl.setText("")
        showWarning(f"Generation failed:\n\n{msg}")

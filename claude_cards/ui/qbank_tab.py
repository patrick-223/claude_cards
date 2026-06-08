import threading

from aqt.qt import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                    QPushButton, QTextEdit, QScrollArea, QFrame, QFileDialog,
                    Qt, QSizePolicy, QComboBox, QTimer)
from aqt import mw
from aqt.utils import showWarning, showInfo

ADDON_NAME = "claude_cards"


class MissEntryWidget(QFrame):
    """Displays a single Q-bank miss entry with search/create actions."""

    def __init__(self, entry: dict, index: int, config: dict,
                 on_delete, on_done, parent=None):
        super().__init__(parent)
        self.entry = entry
        self.index = index
        self.config = config
        self._on_delete = on_delete
        self._on_done = on_done
        self._search_expanded = False
        self._build_ui()

    def _build_ui(self):
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            "MissEntryWidget { border: 1px solid palette(mid); border-radius: 7px;"
            " background: palette(base); margin: 2px; }"
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(6)

        # ── Header row ─────────────────────────────────────────────────────
        hdr = QHBoxLayout()

        done = self.entry.get("done", False)
        status = "✓ " if done else ""
        ts = self.entry.get("timestamp", "")
        num_lbl = QLabel(f"{status}Miss #{self.index + 1}  {ts}")
        num_lbl.setStyleSheet(
            f"font-weight: 700; font-size: 11px;"
            f"{'color: #3a9e6a;' if done else ''}"
        )
        hdr.addWidget(num_lbl)
        hdr.addStretch()

        del_btn = QPushButton("✕")
        del_btn.setObjectName("secondary")
        del_btn.setFixedSize(26, 24)
        del_btn.setToolTip("Remove entry")
        del_btn.clicked.connect(lambda: self._on_delete(self.index))
        hdr.addWidget(del_btn)
        lay.addLayout(hdr)

        # ── Note text ──────────────────────────────────────────────────────
        note_lbl = QLabel(self.entry.get("note", ""))
        note_lbl.setWordWrap(True)
        note_lbl.setStyleSheet("font-size: 12px; padding: 2px 4px;")
        note_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(note_lbl)

        # Screenshot badge
        ss = self.entry.get("screenshot")
        if ss:
            import os
            ss_lbl = QLabel(f"📷  {os.path.basename(ss)}")
            ss_lbl.setStyleSheet(
                "font-size: 10px; color: #4a82cc;"
                " background: rgba(74,130,204,0.08);"
                " border-radius: 4px; padding: 2px 6px;"
            )
            lay.addWidget(ss_lbl)

        # ── Action buttons ─────────────────────────────────────────────────
        act_row = QHBoxLayout()
        act_row.setSpacing(6)

        search_btn = QPushButton("Search Library")
        search_btn.setObjectName("secondary")
        search_btn.clicked.connect(self._toggle_search)

        create_btn = QPushButton("Create Cards")
        create_btn.setObjectName("secondary")
        create_btn.clicked.connect(self._create_cards)

        done_btn = QPushButton("Mark Done")
        done_btn.setObjectName("secondary")
        done_btn.clicked.connect(lambda: self._on_done(self.index))

        act_row.addWidget(search_btn)
        act_row.addWidget(create_btn)
        act_row.addWidget(done_btn)
        act_row.addStretch()
        lay.addLayout(act_row)

        # ── Search panel (hidden by default) ──────────────────────────────
        self._search_panel = QWidget()
        self._search_panel.setVisible(False)
        sp_lay = QVBoxLayout(self._search_panel)
        sp_lay.setContentsMargins(0, 4, 0, 0)
        sp_lay.setSpacing(4)

        sp_lbl = QLabel("SEARCH YOUR LIBRARY")
        sp_lbl.setObjectName("section_label")
        sp_lay.addWidget(sp_lbl)

        sr_row = QHBoxLayout()
        self._kw_input = QLineEdit()
        self._kw_input.setPlaceholderText("Keywords to search — pre-filled from your note")
        self._kw_input.setText(self._extract_keywords(self.entry.get("note", "")))
        self._kw_input.returnPressed.connect(self._do_search)

        deck_lbl = QLabel("Deck:")
        deck_lbl.setStyleSheet("font-size: 11px;")
        self._deck_combo = QComboBox()
        self._deck_combo.setMinimumWidth(160)
        self._populate_decks()

        search_go_btn = QPushButton("Search")
        search_go_btn.clicked.connect(self._do_search)

        sr_row.addWidget(self._kw_input, 2)
        sr_row.addWidget(deck_lbl)
        sr_row.addWidget(self._deck_combo, 2)
        sr_row.addWidget(search_go_btn)
        sp_lay.addLayout(sr_row)

        self._search_result_lbl = QLabel("")
        self._search_result_lbl.setStyleSheet("font-size: 11px; color: palette(placeholderText);")
        sp_lay.addWidget(self._search_result_lbl)

        lay.addWidget(self._search_panel)
        self._status_lbl = QLabel("")
        self._status_lbl.setStyleSheet("font-size: 10px; color: palette(placeholderText);")
        lay.addWidget(self._status_lbl)

    # ── helpers ────────────────────────────────────────────────────────────

    def _extract_keywords(self, text: str) -> str:
        """Pull key words from the miss note for pre-filling the search box."""
        stopwords = {
            "i", "the", "a", "an", "was", "is", "for", "of", "that", "in",
            "and", "or", "but", "forgot", "missed", "thought", "line", "first",
            "should", "would", "could", "have", "had", "be", "been", "not"
        }
        words = [w.strip(".,;:!?'\"") for w in text.split() if w.strip()]
        keywords = [w for w in words if w.lower() not in stopwords and len(w) > 2]
        return " ".join(keywords[:6])

    def _populate_decks(self):
        self._deck_combo.clear()
        self._deck_combo.addItem("All Decks")
        try:
            names = sorted(mw.col.decks.all_names())
            for n in names:
                self._deck_combo.addItem(n)
        except Exception:
            pass
        saved = self.config.get("qbank_search_deck", "")
        if saved:
            idx = self._deck_combo.findText(saved)
            if idx >= 0:
                self._deck_combo.setCurrentIndex(idx)

    def _toggle_search(self):
        self._search_expanded = not self._search_expanded
        self._search_panel.setVisible(self._search_expanded)

    def _do_search(self):
        keywords = self._kw_input.text().strip()
        if not keywords:
            showWarning("Enter at least one keyword to search.")
            return

        deck = self._deck_combo.currentText()
        if deck == "All Decks":
            deck = None

        try:
            from ..library_search import search_collection, open_browser_with_nids
            nids = search_collection(keywords, deck)
            if nids:
                self._search_result_lbl.setText(
                    f"Found {len(nids)} note(s) — opening browser…"
                )
                open_browser_with_nids(nids)
            else:
                self._search_result_lbl.setText(
                    "No matching cards found. Try different keywords or create new cards."
                )
        except Exception as e:
            self._search_result_lbl.setText(f"Search error: {e}")

    def _create_cards(self):
        note_text = self.entry.get("note", "")
        if not note_text:
            showWarning("No note text to generate cards from.")
            return

        self._status_lbl.setText("Generating cards from your missed question…")
        claude_path = self.config.get("claude_path", "/opt/homebrew/bin/claude")
        num_cards = self.config.get("num_cards", 3)

        def _run():
            try:
                from ..card_generator import generate_qbank_cards
                cards = generate_qbank_cards(note_text, num_cards, claude_path)
                mw.taskman.run_on_main(lambda: self._cards_ready(cards))
            except Exception as e:
                err = str(e)
                mw.taskman.run_on_main(lambda: self._create_error(err))

        threading.Thread(target=_run, daemon=True).start()

    def _cards_ready(self, cards: list):
        self._status_lbl.setText("")
        deck = self.config.get("deck", "Default")
        note_type = self.config.get("note_type", "")
        tags = list(self.config.get("tags", []))

        from .review_dialog import ReviewDialog
        dlg = ReviewDialog(cards, deck, note_type, tags, self.config,
                           parent=self.window())
        dlg.exec()

    def _create_error(self, msg: str):
        self._status_lbl.setText(f"Error: {msg[:120]}")


class QBankTab(QWidget):
    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.config = config
        self._build_ui()
        self._refresh_list()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        # ── Add entry section ──────────────────────────────────────────────
        add_lbl = QLabel("ADD MISSED QUESTION / KNOWLEDGE GAP")
        add_lbl.setObjectName("section_label")
        lay.addWidget(add_lbl)

        self._note_input = QTextEdit()
        self._note_input.setPlaceholderText(
            "What did you get wrong or forget?\n"
            'e.g.  "forgot amoxicillin is first-line for AOM, not azithromycin"'
        )
        self._note_input.setMinimumHeight(70)
        self._note_input.setMaximumHeight(90)
        lay.addWidget(self._note_input)

        add_row = QHBoxLayout()
        self._ss_btn = QPushButton("+ Screenshot")
        self._ss_btn.setObjectName("secondary")
        self._ss_btn.clicked.connect(self._pick_screenshot)
        self._ss_lbl = QLabel("")
        self._ss_lbl.setStyleSheet("font-size: 11px; color: palette(placeholderText);")
        self._ss_path = None

        add_btn = QPushButton("Add to Session")
        add_btn.clicked.connect(self._add_entry)

        add_row.addWidget(self._ss_btn)
        add_row.addWidget(self._ss_lbl)
        add_row.addStretch()
        add_row.addWidget(add_btn)
        lay.addLayout(add_row)

        # Divider + session header
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: palette(mid);")
        lay.addWidget(sep)

        sess_hdr = QHBoxLayout()
        self._session_lbl = QLabel("SESSION ENTRIES")
        self._session_lbl.setObjectName("section_label")
        sess_hdr.addWidget(self._session_lbl)
        sess_hdr.addStretch()
        clear_btn = QPushButton("Clear All")
        clear_btn.setObjectName("secondary")
        clear_btn.setFixedHeight(24)
        clear_btn.clicked.connect(self._clear_all)
        sess_hdr.addWidget(clear_btn)
        lay.addLayout(sess_hdr)

        # Scrollable entries list
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._list_widget = QWidget()
        self._list_layout = QVBoxLayout(self._list_widget)
        self._list_layout.setSpacing(6)
        self._list_layout.setContentsMargins(0, 0, 6, 0)
        self._list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._scroll.setWidget(self._list_widget)
        lay.addWidget(self._scroll)

        self._empty_lbl = QLabel("No entries yet — add a missed question above.")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setStyleSheet("color: palette(placeholderText); font-size: 12px;")
        lay.addWidget(self._empty_lbl)

    # ── entry management ───────────────────────────────────────────────────

    def _pick_screenshot(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Screenshot", "", "Images (*.png *.jpg *.jpeg *.gif *.webp)"
        )
        if path:
            import os
            self._ss_path = path
            self._ss_lbl.setText(os.path.basename(path))

    def _add_entry(self):
        note = self._note_input.toPlainText().strip()
        if not note:
            showWarning("Type what you missed before adding.")
            return
        from ..qbank_manager import session
        session.add_entry(note, self._ss_path)
        self._note_input.clear()
        self._ss_path = None
        self._ss_lbl.setText("")
        self._refresh_list()

    def _delete_entry(self, idx: int):
        from ..qbank_manager import session
        session.remove_entry(idx)
        self._refresh_list()

    def _mark_done(self, idx: int):
        from ..qbank_manager import session
        session.mark_done(idx)
        self._refresh_list()

    def _clear_all(self):
        from ..qbank_manager import session
        session.clear()
        self._refresh_list()

    def _refresh_list(self):
        # Clear layout
        for i in reversed(range(self._list_layout.count())):
            w = self._list_layout.itemAt(i).widget()
            if w:
                w.setParent(None)

        from ..qbank_manager import session
        entries = session.entries

        has_entries = bool(entries)
        self._scroll.setVisible(has_entries)
        self._empty_lbl.setVisible(not has_entries)
        self._session_lbl.setText(
            f"SESSION ENTRIES  ({len(entries)} total)"
            if entries else "SESSION ENTRIES"
        )

        for i, entry in enumerate(entries):
            widget = MissEntryWidget(
                entry, i, self.config,
                on_delete=self._delete_entry,
                on_done=self._mark_done,
            )
            self._list_layout.addWidget(widget)

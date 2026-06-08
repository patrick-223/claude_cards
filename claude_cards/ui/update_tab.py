import threading

from aqt.qt import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                    QPushButton, QProgressBar, QScrollArea, QFrame,
                    QCompleter, QStringListModel, QComboBox, Qt, QTimer)
from aqt import mw
from aqt.utils import showWarning, askUser

ADDON_NAME = "claude_cards"


class UpdateTab(QWidget):
    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.config = config
        self._notes = []
        self._running = False
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        # ── Filter section ─────────────────────────────────────────────────
        self._section("FILTER NOTES", lay)
        hint = QLabel(
            "Select a deck and/or enter a tag to find the notes you want to copy. "
            "At least one filter is required."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("font-size: 11px; color: palette(placeholderText);")
        lay.addWidget(hint)

        # Search deck row
        deck_row = QHBoxLayout()
        deck_lbl = QLabel("Search deck:")
        deck_lbl.setFixedWidth(90)
        deck_row.addWidget(deck_lbl)
        self._deck_combo = QComboBox()
        self._deck_combo.setMinimumWidth(260)
        self._deck_combo.currentIndexChanged.connect(self._on_filter_changed)
        deck_row.addWidget(self._deck_combo)
        deck_row.addStretch()
        lay.addLayout(deck_row)

        # Tag row
        tag_row = QHBoxLayout()
        tag_lbl = QLabel("Tag:")
        tag_lbl.setFixedWidth(90)
        tag_row.addWidget(tag_lbl)
        self._tag_input = QLineEdit()
        self._tag_input.setPlaceholderText(
            "optional — e.g.  made_by_claude_cards   or   Malleus_CM::#Subjects::Psychiatry"
        )
        self._tag_input.textChanged.connect(self._on_filter_changed)
        tag_row.addWidget(self._tag_input)

        self._find_btn = QPushButton("Find Notes")
        self._find_btn.setObjectName("secondary")
        self._find_btn.setFixedWidth(100)
        self._find_btn.clicked.connect(self._find_notes)
        tag_row.addWidget(self._find_btn)
        lay.addLayout(tag_row)

        self._refresh_search_decks()
        self._refresh_completer()

        # ── Found notes info ───────────────────────────────────────────────
        self._found_lbl = QLabel("")
        self._found_lbl.setStyleSheet("font-size: 12px; font-weight: 600;")
        lay.addWidget(self._found_lbl)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: palette(mid);")
        lay.addWidget(sep)

        # ── Copy destination ───────────────────────────────────────────────
        self._section("COPY TO DECK", lay)
        copy_hint = QLabel(
            "Updated copies will be created in this deck. Original notes are not modified."
        )
        copy_hint.setWordWrap(True)
        copy_hint.setStyleSheet("font-size: 11px; color: palette(placeholderText);")
        lay.addWidget(copy_hint)

        copy_row = QHBoxLayout()
        copy_lbl = QLabel("Destination:")
        copy_lbl.setFixedWidth(90)
        copy_row.addWidget(copy_lbl)
        self._copy_combo = QComboBox()
        self._copy_combo.setMinimumWidth(260)
        copy_row.addWidget(self._copy_combo)
        copy_row.addStretch()
        lay.addLayout(copy_row)

        self._refresh_copy_decks()

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet("color: palette(mid);")
        lay.addWidget(sep2)

        # ── Progress ───────────────────────────────────────────────────────
        self._section("PROGRESS", lay)
        self._progress = QProgressBar()
        self._progress.setVisible(False)
        lay.addWidget(self._progress)

        self._status_lbl = QLabel("")
        self._status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_lbl.setStyleSheet("font-size: 11px; color: palette(placeholderText);")
        lay.addWidget(self._status_lbl)

        # ── Results scroll ─────────────────────────────────────────────────
        self._section("RESULTS", lay)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(160)
        self._results_container = QWidget()
        self._results_layout = QVBoxLayout(self._results_container)
        self._results_layout.setSpacing(4)
        self._results_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(self._results_container)
        lay.addWidget(scroll)

        # ── Action buttons ─────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self._cancel_btn = QPushButton("Stop")
        self._cancel_btn.setObjectName("danger")
        self._cancel_btn.setVisible(False)
        self._cancel_btn.clicked.connect(self._cancel)
        btn_row.addWidget(self._cancel_btn)

        self._update_btn = QPushButton("Create Updated Copies")
        self._update_btn.setMinimumHeight(38)
        self._update_btn.setMinimumWidth(180)
        self._update_btn.setEnabled(False)
        self._update_btn.clicked.connect(self._start_update)
        btn_row.addWidget(self._update_btn)
        lay.addLayout(btn_row)

    # ── helpers ────────────────────────────────────────────────────────────

    def _section(self, text: str, layout):
        lbl = QLabel(text)
        lbl.setObjectName("section_label")
        layout.addWidget(lbl)

    def _deck_names(self) -> list:
        try:
            return sorted(mw.col.decks.all_names())
        except Exception:
            return []

    def _refresh_search_decks(self):
        self._deck_combo.blockSignals(True)
        self._deck_combo.clear()
        self._deck_combo.addItem("All Decks")
        for name in self._deck_names():
            self._deck_combo.addItem(name)
        self._deck_combo.blockSignals(False)

    def _refresh_copy_decks(self):
        self._copy_combo.blockSignals(True)
        current = self._copy_combo.currentText()
        self._copy_combo.clear()
        for name in self._deck_names():
            self._copy_combo.addItem(name)
        idx = self._copy_combo.findText(current)
        if idx >= 0:
            self._copy_combo.setCurrentIndex(idx)
        self._copy_combo.blockSignals(False)

    def _refresh_completer(self):
        try:
            tags = sorted(mw.col.tags.all())
        except Exception:
            tags = []
        model = QStringListModel(tags)
        completer = QCompleter(model, self._tag_input)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._tag_input.setCompleter(completer)

    def _selected_search_deck(self) -> str:
        text = self._deck_combo.currentText()
        return "" if text == "All Decks" else text

    def _on_filter_changed(self):
        self._notes = []
        self._found_lbl.setText("")
        self._update_btn.setEnabled(False)

    # ── Find ───────────────────────────────────────────────────────────────

    def _find_notes(self):
        deck = self._selected_search_deck()
        tag = self._tag_input.text().strip()

        if not deck and not tag:
            showWarning("Select a deck or enter a tag (or both) before searching.")
            return

        try:
            from ..note_creator import get_notes_by_filter
            self._notes = get_notes_by_filter(deck=deck, tag=tag)
        except Exception as e:
            showWarning(f"Error searching notes:\n\n{e}")
            return

        n = len(self._notes)
        parts = []
        if deck:
            parts.append('deck "' + deck + '"')
        if tag:
            parts.append('tag "' + tag + '"')
        label = " + ".join(parts)

        if n == 0:
            self._found_lbl.setText(f"No notes found for {label}.")
            self._found_lbl.setStyleSheet("font-size: 12px; color: #c05050;")
            self._update_btn.setEnabled(False)
        else:
            self._found_lbl.setText(
                f"Found {n} note{'s' if n != 1 else ''} in {label} — ready to copy."
            )
            self._found_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #3a9e6a;")
            self._update_btn.setEnabled(True)

    # ── Update ─────────────────────────────────────────────────────────────

    def _start_update(self):
        if not self._notes:
            return

        dest_deck = self._copy_combo.currentText().strip()
        if not dest_deck:
            showWarning("Select a destination deck before copying.")
            return

        n = len(self._notes)
        if not askUser(
            f"This will create {n} updated cop{'ies' if n != 1 else 'y'} in "
            f'"{dest_deck}".\n\n'
            f"Original notes will NOT be modified. Continue?"
        ):
            return

        # Clear previous results
        while self._results_layout.count():
            item = self._results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cancelled = False

        self._progress.setMaximum(n)
        self._progress.setValue(0)
        self._progress.setVisible(True)
        self._update_btn.setEnabled(False)
        self._find_btn.setEnabled(False)
        self._cancel_btn.setVisible(True)
        self._status_lbl.setText(f"Processing 0 / {n}…")
        self._running = True

        self._queue = list(self._notes)
        self._total = n
        self._done = 0
        self._dest_deck = dest_deck
        self._process_next()

    def _process_next(self):
        if self._cancelled or not self._queue:
            self._finish()
            return
        nid, text, back_extra = self._queue.pop(0)
        claude_path = self.config.get("claude_path", "/opt/homebrew/bin/claude")
        timeout = self.config.get("claude_timeout", 300)

        def _run():
            try:
                from ..card_generator import update_card
                card_data = update_card(nid, text, back_extra, claude_path, timeout=timeout)
                mw.taskman.run_on_main(lambda: self._on_note_done(nid, card_data, None))
            except Exception as e:
                err = str(e)
                mw.taskman.run_on_main(lambda: self._on_note_done(nid, None, err))

        threading.Thread(target=_run, daemon=True).start()

    def _on_note_done(self, nid: int, card_data, error: str):
        self._done += 1
        self._progress.setValue(self._done)
        self._status_lbl.setText(f"Processing {self._done} / {self._total}…")

        if error:
            self._add_result_row(nid, success=False, detail=error[:140])
        else:
            try:
                from ..note_creator import create_note_copy
                note_type = self.config.get("note_type", "")
                create_note_copy(nid, card_data, self._dest_deck, note_type)
                self._add_result_row(nid, success=True, detail=card_data.get("text", "")[:100])
            except Exception as e:
                self._add_result_row(nid, success=False, detail=str(e)[:140])

        if not self._cancelled and self._queue:
            QTimer.singleShot(200, self._process_next)
        else:
            self._finish()

    def _add_result_row(self, nid: int, success: bool, detail: str):
        row = QLabel(
            f"{'✓' if success else '✗'}  Note {nid}  —  {detail}"
        )
        row.setWordWrap(True)
        row.setStyleSheet(
            f"font-size: 10px; color: {'#3a9e6a' if success else '#c05050'}; padding: 2px 4px;"
        )
        self._results_layout.addWidget(row)

    def _finish(self):
        self._running = False
        self._cancel_btn.setVisible(False)
        self._find_btn.setEnabled(True)
        self._progress.setVisible(False)
        self._status_lbl.setText(
            f"Done — {self._done} cop{'ies' if self._done != 1 else 'y'} created."
        )
        mw.reset()

    def _cancel(self):
        self._cancelled = True
        self._cancel_btn.setEnabled(False)
        self._status_lbl.setText("Stopping after current note…")

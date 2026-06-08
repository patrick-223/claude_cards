import threading
import urllib.parse

from aqt.qt import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                    QScrollArea, QWidget, QFrame, QLineEdit, Qt, QTimer,
                    QSizePolicy, QPixmap)
from aqt import mw
from aqt.utils import showInfo, showWarning
from .styles import STYLE
from .browser_dialog import open_url as _open_browser


class ImagePickerWidget(QWidget):
    """Searches tag-routed sources and shows up to N thumbnail options."""

    def __init__(self, query: str, malleus_tags: list, card: dict,
                 image_lbl: QLabel, image_field: str, bing_key: str,
                 limit: int, use_internal_browser: bool = True, parent=None):
        super().__init__(parent)
        self._query = query
        self._malleus_tags = malleus_tags
        self._card = card
        self._image_lbl = image_lbl    # label showing image_field content
        self._image_field = image_field
        self._bing_key = bing_key
        self._limit = limit
        self._use_internal_browser = use_internal_browser
        self._build_ui()
        self._search()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 0)
        lay.setSpacing(4)

        hdr = QLabel("IMAGE OPTIONS")
        hdr.setStyleSheet(
            "font-size: 9px; font-weight: 700; color: palette(placeholderText);"
        )
        lay.addWidget(hdr)

        # Show which source(s) will be tried
        from ..image_fetcher import _is_skin_query, _RADIO_TAGS
        tags_str = " ".join(self._malleus_tags).lower()
        if "dermatology" in tags_str or _is_skin_query(self._query):
            source_hint = "NLM Open-i + DermNet NZ"
        elif any(t in tags_str for t in _RADIO_TAGS):
            source_hint = "NLM Open-i + Radiopaedia"
        else:
            source_hint = "NLM Open-i + Wikipedia"
        self._status = QLabel(f'Searching {source_hint} for "{self._query}"…')
        self._status.setStyleSheet("font-size: 10px; color: palette(placeholderText);")
        lay.addWidget(self._status)

        self._img_row = QHBoxLayout()
        self._img_row.setSpacing(10)
        self._img_row.setAlignment(Qt.AlignmentFlag.AlignLeft)
        lay.addLayout(self._img_row)

        # ── Manual search ──────────────────────────────────────────────────
        man_sep = QFrame()
        man_sep.setFrameShape(QFrame.Shape.HLine)
        man_sep.setStyleSheet("color: palette(mid);")
        lay.addWidget(man_sep)

        man_hdr = QLabel("MANUAL SEARCH")
        man_hdr.setStyleSheet(
            "font-size: 9px; font-weight: 700; color: palette(placeholderText);"
        )
        lay.addWidget(man_hdr)

        # Browser buttons row
        browser_row = QHBoxLayout()
        browser_row.setSpacing(6)
        q_enc = urllib.parse.quote(self._query)
        for label, url_tpl, color in [
            ("Google Images", "https://www.google.com/search?q={q}&tbm=isch",                    "#4a82cc"),
            ("NLM Open-i",    "https://openi.nlm.nih.gov/gridquery?q={q}&m=1&n=15&it=xg",        "#8a4acc"),
            ("DermNet NZ",    "https://dermnetnz.org/search?q={q}",                              "#2a7a4a"),
            ("Radiopaedia",   "https://radiopaedia.org/search?q={q}&scope=articles",             "#c05020"),
        ]:
            btn = QPushButton(label)
            btn.setFixedHeight(24)
            btn.setStyleSheet(
                f"font-size: 10px; color: {color}; border: 1px solid {color};"
                " border-radius: 4px; padding: 0 8px; background: transparent;"
            )
            target_url = url_tpl.replace("{q}", q_enc)
            btn.clicked.connect(lambda _=None, u=target_url, lbl=label:
                _open_browser(u, title=lbl, use_internal=self._use_internal_browser, parent=self))
            browser_row.addWidget(btn)
        browser_row.addStretch()
        lay.addLayout(browser_row)

        # URL paste row
        paste_row = QHBoxLayout()
        paste_row.setSpacing(6)
        paste_lbl = QLabel("Paste URL:")
        paste_lbl.setStyleSheet("font-size: 10px; color: palette(placeholderText);")
        paste_lbl.setFixedWidth(60)
        paste_row.addWidget(paste_lbl)
        self._paste_input = QLineEdit()
        self._paste_input.setPlaceholderText(
            "right-click any image → Copy image address → paste here"
        )
        self._paste_input.setFixedHeight(26)
        paste_row.addWidget(self._paste_input)
        add_url_btn = QPushButton("Add")
        add_url_btn.setFixedWidth(46)
        add_url_btn.setFixedHeight(26)
        add_url_btn.clicked.connect(self._add_pasted_url)
        paste_row.addWidget(add_url_btn)
        lay.addLayout(paste_row)

        self._paste_status = QLabel("")
        self._paste_status.setStyleSheet("font-size: 10px; color: palette(placeholderText);")
        lay.addWidget(self._paste_status)

    def _search(self):
        def _run():
            try:
                from ..image_fetcher import search_images
                results = search_images(
                    self._query, self._malleus_tags,
                    limit=self._limit, bing_key=self._bing_key,
                )
                mw.taskman.run_on_main(lambda: self._show_results(results))
            except Exception:
                mw.taskman.run_on_main(
                    lambda: self._status.setText("Image search unavailable.")
                )
        threading.Thread(target=_run, daemon=True).start()

    def _show_results(self, results: list):
        if not results:
            self._status.setText("No images found for this query.")
            return
        self._status.setVisible(False)
        for result in results:
            self._add_option(result)

    def _add_option(self, result: dict):
        frame = QFrame()
        frame.setStyleSheet(
            "QFrame { border: 1px solid palette(mid); border-radius: 6px;"
            " background: palette(base); }"
        )
        frame.setFixedWidth(170)
        vlay = QVBoxLayout(frame)
        vlay.setContentsMargins(6, 6, 6, 6)
        vlay.setSpacing(4)

        # Thumbnail
        thumb = QLabel("Loading…")
        thumb.setFixedSize(156, 116)
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setStyleSheet(
            "font-size: 10px; color: palette(placeholderText);"
            " background: palette(midlight); border-radius: 4px; border: none;"
        )
        vlay.addWidget(thumb)

        # Source badge + title
        source = result.get("source", "")
        source_color = {"DermNet NZ": "#2a7a4a", "Radiopaedia": "#c05020",
                        "Wikipedia": "#4a82cc"}.get(source, "#888")
        source_lbl = QLabel(source)
        source_lbl.setStyleSheet(
            f"font-size: 8px; font-weight: 700; color: {source_color}; border: none;"
        )
        vlay.addWidget(source_lbl)

        title_lbl = QLabel(result["title"][:36] + ("…" if len(result["title"]) > 36 else ""))
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet(
            "font-size: 9px; color: palette(placeholderText); border: none;"
        )
        vlay.addWidget(title_lbl)

        # Buttons
        btn_row = QHBoxLayout()
        add_btn = QPushButton("Add to card")
        add_btn.setObjectName("secondary")
        add_btn.setFixedHeight(22)

        skip_btn = QPushButton("Skip")
        skip_btn.setObjectName("danger")
        skip_btn.setFixedHeight(22)
        skip_btn.clicked.connect(frame.hide)

        btn_row.addWidget(add_btn)
        btn_row.addWidget(skip_btn)
        vlay.addLayout(btn_row)

        self._img_row.addWidget(frame)

        # Load thumbnail in background
        thumb_url = result["thumb_url"]
        full_url = result["url"]

        def _load():
            try:
                from ..image_fetcher import fetch_thumb_bytes
                data = fetch_thumb_bytes(thumb_url)
                mw.taskman.run_on_main(lambda: self._set_pixmap(thumb, data))
            except Exception:
                pass
        threading.Thread(target=_load, daemon=True).start()

        add_btn.clicked.connect(lambda: self._add_image(full_url, add_btn, frame))

    def _add_pasted_url(self):
        url = self._paste_input.text().strip()
        if not url:
            return
        self._paste_status.setText("Downloading…")
        self._paste_input.setEnabled(False)

        def _dl():
            try:
                from ..image_fetcher import download_to_media
                filename = download_to_media(url, mw.col.media.dir())
                mw.taskman.run_on_main(lambda: self._pasted_done(filename))
            except Exception as e:
                err = str(e)[:80]
                mw.taskman.run_on_main(lambda: self._pasted_error(err))

        threading.Thread(target=_dl, daemon=True).start()

    def _pasted_done(self, filename: str):
        img_tag = f'<img src="{filename}">'
        self._card["image_content"] = self._card.get("image_content", "") + f"\n{img_tag}"
        self._image_lbl.setText(self._card["image_content"].strip())
        self._paste_input.clear()
        self._paste_input.setEnabled(True)
        self._paste_status.setText("✓ Image added")
        QTimer.singleShot(3000, lambda: self._paste_status.setText(""))

    def _pasted_error(self, msg: str):
        self._paste_input.setEnabled(True)
        self._paste_status.setText(f"✗ {msg}")

    def _set_pixmap(self, lbl: QLabel, data: bytes):
        px = QPixmap()
        px.loadFromData(data)
        if not px.isNull():
            px = px.scaled(
                156, 116,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            lbl.setPixmap(px)
            lbl.setText("")

    def _add_image(self, url: str, btn: QPushButton, frame: QFrame):
        btn.setEnabled(False)
        btn.setText("Downloading…")

        def _dl():
            try:
                from ..image_fetcher import download_to_media
                filename = download_to_media(url, mw.col.media.dir())
                mw.taskman.run_on_main(lambda: self._inserted(filename, btn, frame))
            except Exception as e:
                err = str(e)
                mw.taskman.run_on_main(lambda: self._dl_error(err, btn))
        threading.Thread(target=_dl, daemon=True).start()

    def _inserted(self, filename: str, btn: QPushButton, frame: QFrame):
        img_tag = f'<img src="{filename}">'
        self._card["image_content"] = self._card.get("image_content", "") + f"\n{img_tag}"
        self._image_lbl.setText(self._card["image_content"].strip())
        btn.setText("✓ Added")
        btn.setStyleSheet("color: #3a9e6a; border: none;")
        for i in range(frame.layout().count()):
            item = frame.layout().itemAt(i)
            if item and item.layout():
                for j in range(item.layout().count()):
                    w = item.layout().itemAt(j)
                    if w and w.widget() and w.widget() is not btn:
                        w.widget().setVisible(False)

    def _dl_error(self, msg: str, btn: QPushButton):
        btn.setEnabled(True)
        btn.setText("Retry")


class CardRow(QFrame):
    """One generated card displayed in the review list."""

    def __init__(self, card: dict, number: int, config: dict, parent=None):
        super().__init__(parent)
        self.card = card
        self.number = number
        self.config = config
        self.rejected = False
        self._build_ui()

    def _build_ui(self):
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._apply_style(rejected=False)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(6)

        # Header row
        hdr = QHBoxLayout()
        self._num_lbl = QLabel(f"Card {self.number}")
        self._num_lbl.setStyleSheet("font-weight: 700; font-size: 12px;")
        hdr.addWidget(self._num_lbl)
        hdr.addStretch()

        self._remake_btn = QPushButton("Remake")
        self._remake_btn.setObjectName("secondary")
        self._remake_btn.setFixedHeight(24)
        self._remake_btn.clicked.connect(self._toggle_remake)

        self._reject_btn = QPushButton("Reject")
        self._reject_btn.setObjectName("danger")
        self._reject_btn.setFixedHeight(24)
        self._reject_btn.clicked.connect(self._toggle_reject)

        hdr.addWidget(self._remake_btn)
        hdr.addWidget(self._reject_btn)
        lay.addLayout(hdr)

        # Cloze text
        lbl_text = QLabel("Text (cloze):")
        lbl_text.setStyleSheet("font-size: 10px; font-weight: 700; color: palette(placeholderText);")
        lay.addWidget(lbl_text)

        self._text_lbl = QLabel(self.card.get("text", ""))
        self._text_lbl.setWordWrap(True)
        self._text_lbl.setStyleSheet("font-size: 12px; padding: 2px 4px;")
        self._text_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self._text_lbl)

        # Back Extra
        lbl_extra = QLabel("Back Extra:")
        lbl_extra.setStyleSheet("font-size: 10px; font-weight: 700; color: palette(placeholderText);")
        lay.addWidget(lbl_extra)

        self._extra_lbl = QLabel(self.card.get("back_extra", ""))
        self._extra_lbl.setWordWrap(True)
        self._extra_lbl.setStyleSheet(
            "font-size: 11px; color: palette(placeholderText); padding: 2px 4px;"
        )
        self._extra_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self._extra_lbl)

        # Source citation
        lbl_src_hdr = QLabel("Source:")
        lbl_src_hdr.setStyleSheet("font-size: 10px; font-weight: 700; color: palette(placeholderText);")
        lay.addWidget(lbl_src_hdr)
        self._src_lbl = QLabel(self.card.get("source", "") or "(no source)")
        self._src_lbl.setWordWrap(True)
        self._src_lbl.setStyleSheet("font-size: 10px; color: #3a9e6a; padding: 2px 4px;")
        self._src_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self._src_lbl)

        # Malleus tags
        malleus_tags = self.card.get("malleus_tags", [])
        lbl_tags_hdr = QLabel("Malleus tags:")
        lbl_tags_hdr.setStyleSheet("font-size: 10px; font-weight: 700; color: palette(placeholderText);")
        lay.addWidget(lbl_tags_hdr)
        self._tags_lbl = QLabel("  ".join(malleus_tags) if malleus_tags else "(none)")
        self._tags_lbl.setWordWrap(True)
        self._tags_lbl.setStyleSheet("font-size: 9px; color: #8a6ec0; padding: 2px 4px;")
        self._tags_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self._tags_lbl)

        # Image picker — only for cards where Claude suggested an image search
        image_query = self.card.get("image_search")
        if image_query:
            sep = QFrame()
            sep.setFrameShape(QFrame.Shape.HLine)
            sep.setStyleSheet("color: palette(mid);")
            lay.addWidget(sep)

            image_field = self.config.get("image_field", "Lecture Notes")
            img_field_hdr = QLabel(f"{image_field} (accepted images):")
            img_field_hdr.setStyleSheet(
                "font-size: 10px; font-weight: 700; color: palette(placeholderText);"
            )
            lay.addWidget(img_field_hdr)
            self._image_field_lbl = QLabel("(none yet)")
            self._image_field_lbl.setWordWrap(True)
            self._image_field_lbl.setStyleSheet(
                "font-size: 10px; color: #4a82cc; padding: 2px 4px;"
            )
            lay.addWidget(self._image_field_lbl)

            self._img_picker = ImagePickerWidget(
                image_query,
                self.card.get("malleus_tags", []),
                self.card,
                self._image_field_lbl,
                image_field,
                self.config.get("bing_api_key", ""),
                self.config.get("image_limit", 5),
                use_internal_browser=self.config.get("use_internal_browser", True),
                parent=self,
            )
            lay.addWidget(self._img_picker)

        # Remake row (hidden initially)
        remake_row = QHBoxLayout()
        self._remake_input = QLineEdit()
        self._remake_input.setPlaceholderText(
            "Instruction — e.g. 'focus on dosing', 'make it about mechanism', 'simpler'"
        )
        self._remake_input.setVisible(False)
        self._remake_input.returnPressed.connect(self._confirm_remake)

        self._go_btn = QPushButton("Go")
        self._go_btn.setFixedWidth(46)
        self._go_btn.setVisible(False)
        self._go_btn.clicked.connect(self._confirm_remake)

        remake_row.addWidget(self._remake_input)
        remake_row.addWidget(self._go_btn)
        lay.addLayout(remake_row)

        self._status_lbl = QLabel("")
        self._status_lbl.setStyleSheet("font-size: 10px; color: palette(placeholderText);")
        lay.addWidget(self._status_lbl)

    def _apply_style(self, rejected: bool):
        if rejected:
            self.setStyleSheet(
                "CardRow { border: 1px solid rgba(192,80,80,0.4); border-radius: 8px;"
                " background: rgba(192,80,80,0.04); margin: 2px; }"
            )
        else:
            self.setStyleSheet(
                "CardRow { border: 1px solid palette(mid); border-radius: 8px;"
                " background: palette(base); margin: 2px; }"
            )

    def _toggle_reject(self):
        self.rejected = not self.rejected
        self._apply_style(self.rejected)
        if self.rejected:
            self._reject_btn.setText("Undo")
            self._reject_btn.setObjectName("secondary")
            self._num_lbl.setStyleSheet(
                "font-weight: 700; font-size: 12px; color: rgba(192,80,80,0.6);"
                " text-decoration: line-through;"
            )
        else:
            self._reject_btn.setText("Reject")
            self._reject_btn.setObjectName("danger")
            self._num_lbl.setStyleSheet("font-weight: 700; font-size: 12px;")
        self._reject_btn.style().unpolish(self._reject_btn)
        self._reject_btn.style().polish(self._reject_btn)

    def _toggle_remake(self):
        visible = not self._remake_input.isVisible()
        self._remake_input.setVisible(visible)
        self._go_btn.setVisible(visible)
        if visible:
            self._remake_input.setFocus()

    def _confirm_remake(self):
        instruction = self._remake_input.text().strip()
        if not instruction:
            return

        self._remake_btn.setEnabled(False)
        self._go_btn.setEnabled(False)
        self._status_lbl.setText("Asking Claude to remake…")

        card_snapshot = dict(self.card)
        claude_path = self.config.get("claude_path", "/opt/homebrew/bin/claude")
        timeout = self.config.get("claude_timeout", 300)

        def _run():
            try:
                from ..card_generator import remake_card
                new = remake_card(card_snapshot, instruction, claude_path, timeout=timeout)
                mw.taskman.run_on_main(lambda: self._remade(new))
            except Exception as e:
                err = str(e)
                mw.taskman.run_on_main(lambda: self._remake_error(err))

        threading.Thread(target=_run, daemon=True).start()

    def _remade(self, new_card: dict):
        self.card = new_card
        self._text_lbl.setText(new_card.get("text", ""))
        self._extra_lbl.setText(new_card.get("back_extra", ""))
        self._src_lbl.setText(new_card.get("source", ""))
        self._tags_lbl.setText("  ".join(new_card.get("malleus_tags", [])))
        self._remake_input.clear()
        self._remake_input.setVisible(False)
        self._go_btn.setVisible(False)
        self._remake_btn.setEnabled(True)
        self._go_btn.setEnabled(True)
        self._status_lbl.setText("✓ Card remade")
        QTimer.singleShot(3000, lambda: self._status_lbl.setText(""))

    def _remake_error(self, msg: str):
        self._remake_btn.setEnabled(True)
        self._go_btn.setEnabled(True)
        self._status_lbl.setText(f"Error: {msg[:100]}")


class ReviewDialog(QDialog):
    def __init__(self, cards: list, deck: str, note_type: str, tags: list,
                 config: dict, parent=None):
        super().__init__(parent)
        self.cards_data = cards
        self.deck = deck
        self.note_type = note_type
        self.tags = tags
        self.config = config
        self.rows: list[CardRow] = []
        self._obo_queue = []
        self._obo_idx = 0

        self.setWindowTitle(f"Review Generated Cards — {len(cards)} card(s)")
        self.setMinimumSize(700, 580)
        self.setWindowFlags(Qt.WindowType.Window)
        self.setStyleSheet(STYLE)
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        # Header info
        h_hdr = QHBoxLayout()
        hdr_lbl = QLabel(f"{len(self.cards_data)} Generated Card(s)")
        hdr_lbl.setStyleSheet("font-size: 14px; font-weight: 700;")
        h_hdr.addWidget(hdr_lbl)
        h_hdr.addStretch()

        tag_str = "  ".join(self.tags) if self.tags else "none"
        meta = QLabel(f"Deck: {self.deck}   Tags: {tag_str}")
        meta.setStyleSheet("font-size: 11px; color: palette(placeholderText);")
        h_hdr.addWidget(meta)
        lay.addLayout(h_hdr)

        hint = QLabel(
            "Review each card — reject unwanted ones, use Remake to refine, "
            "accept or skip image options, then add."
        )
        hint.setStyleSheet("font-size: 11px; color: palette(placeholderText);")
        lay.addWidget(hint)

        # Scrollable cards
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        self._cards_layout = QVBoxLayout(container)
        self._cards_layout.setSpacing(6)
        self._cards_layout.setContentsMargins(2, 2, 8, 2)
        self._cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        for i, card in enumerate(self.cards_data):
            row = CardRow(card, i + 1, self.config)
            self.rows.append(row)
            self._cards_layout.addWidget(row)

        scroll.setWidget(container)
        lay.addWidget(scroll)

        # Bottom action row
        btn_row = QHBoxLayout()
        self._count_lbl = QLabel(self._count_text())
        self._count_lbl.setStyleSheet("font-size: 11px; color: palette(placeholderText);")
        btn_row.addWidget(self._count_lbl)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("secondary")
        cancel_btn.clicked.connect(self.reject)

        obo_btn = QPushButton("Enter One-by-One")
        obo_btn.setObjectName("secondary")
        obo_btn.setToolTip(
            "Open Anki Add Cards dialog for each approved card in sequence — "
            "pause to edit before adding"
        )
        obo_btn.clicked.connect(self._start_one_by_one)

        auto_btn = QPushButton("Auto-Add All")
        auto_btn.setToolTip("Add all approved cards directly to Anki without opening editor")
        auto_btn.clicked.connect(self._auto_add)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(obo_btn)
        btn_row.addWidget(auto_btn)
        lay.addLayout(btn_row)

        # One-by-one "Load Next" row (hidden until needed)
        self._obo_row = QHBoxLayout()
        self._obo_lbl = QLabel("")
        self._obo_lbl.setStyleSheet("font-size: 11px; color: #4a82cc;")
        self._obo_next_btn = QPushButton("Load Next Card →")
        self._obo_next_btn.setObjectName("success")
        self._obo_next_btn.clicked.connect(self._load_next_obo)
        self._obo_row.addWidget(self._obo_lbl)
        self._obo_row.addStretch()
        self._obo_row.addWidget(self._obo_next_btn)

        self._obo_widget = QWidget()
        self._obo_widget.setLayout(self._obo_row)
        self._obo_widget.setVisible(False)
        lay.addWidget(self._obo_widget)

    def _count_text(self) -> str:
        approved = sum(1 for r in self.rows if not r.rejected)
        return f"{approved} of {len(self.rows)} cards approved"

    def _approved(self) -> list:
        return [r.card for r in self.rows if not r.rejected]

    # ── Auto-add ───────────────────────────────────────────────────────────

    def _auto_add(self):
        cards = self._approved()
        if not cards:
            showWarning("No approved cards — reject fewer or regenerate.")
            return
        try:
            from ..note_creator import create_all_notes
            image_field = self.config.get("image_field", "Lecture Notes")
            n = create_all_notes(cards, self.deck, self.tags, self.note_type, image_field)
            showInfo(f"Added {n} card(s) to '{self.deck}'.")
            self.accept()
        except Exception as e:
            showWarning(f"Failed to add cards:\n\n{e}")

    # ── One-by-one ─────────────────────────────────────────────────────────

    def _start_one_by_one(self):
        cards = self._approved()
        if not cards:
            showWarning("No approved cards to load.")
            return
        self._obo_queue = cards
        self._obo_idx = 0
        self._obo_widget.setVisible(True)
        self._load_next_obo()

    def _load_next_obo(self):
        if self._obo_idx >= len(self._obo_queue):
            self._obo_lbl.setText("All cards loaded — check the Add Cards dialog.")
            self._obo_next_btn.setVisible(False)
            return

        card = self._obo_queue[self._obo_idx]
        total = len(self._obo_queue)
        current = self._obo_idx + 1

        try:
            from ..note_creator import open_add_cards_prefilled
            image_field = self.config.get("image_field", "Lecture Notes")
            open_add_cards_prefilled(card, self.deck, self.tags, self.note_type, image_field)
        except Exception as e:
            showWarning(f"Could not open Add Cards:\n{e}")
            return

        self._obo_idx += 1
        remaining = total - self._obo_idx

        self._obo_lbl.setText(
            f"Card {current}/{total} loaded in Add Cards.  Add it, then come back here."
        )
        self._count_lbl.setText(self._count_text())

        if remaining == 0:
            self._obo_next_btn.setText("Done ✓")
            self._obo_next_btn.clicked.disconnect()
            self._obo_next_btn.clicked.connect(
                lambda: (self._obo_lbl.setText("All cards loaded."),
                         self._obo_next_btn.setVisible(False))
            )
        else:
            self._obo_next_btn.setText(f"Load Next ({remaining} remaining)")

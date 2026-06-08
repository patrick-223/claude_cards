from aqt import mw
from aqt.utils import showWarning

BASE_TAG = "made_by_claude_cards"


def _find_note_type(name: str = None):
    """Return the first matching AnKing model, or the first cloze type."""
    col = mw.col
    if name:
        m = col.models.by_name(name)
        if m:
            return m
    for m in col.models.all():
        if "anking" in m["name"].lower():
            return m
    for m in col.models.all():
        if m["type"] == 1:  # MODEL_CLOZE
            return m
    return None


def _field_names(model: dict) -> list:
    return [f["name"] for f in model["flds"]]


def _set_field(note, name: str, value: str):
    try:
        if name in note:
            note[name] = value
    except Exception:
        pass


def _build_tags(card_data: dict, user_tags: list) -> list:
    """Merge base tag + Claude-suggested Malleus tags + user-provided tags, deduped."""
    malleus = card_data.get("malleus_tags", [])
    seen = set()
    result = []
    for tag in [BASE_TAG] + list(malleus) + list(user_tags):
        if tag and tag not in seen:
            seen.add(tag)
            result.append(tag)
    return result


def create_note(card_data: dict, deck_name: str, tags: list, note_type_name: str = None,
                image_field: str = "Lecture Notes") -> bool:
    col = mw.col
    model = _find_note_type(note_type_name)
    if not model:
        showWarning("No AnKing note type found. Check Settings.")
        return False

    deck_id = col.decks.id(deck_name)
    note = col.new_note(model)
    fields = _field_names(model)

    # Text (cloze)
    for f in ("Text", "text"):
        if f in fields:
            _set_field(note, f, card_data.get("text", ""))
            break

    # Back Extra — key points + optional PDF excerpt
    back = card_data.get("back_extra", "")
    excerpt = card_data.get("pdf_excerpt", "")
    if excerpt:
        back += f"\n\n<hr><small><b>Guideline excerpt:</b> {excerpt[:600]}</small>"
    for f in ("Back Extra", "Extra"):
        if f in fields:
            _set_field(note, f, back)
            break

    # Source field
    source = card_data.get("source", "")
    if source:
        for f in ("Source", "source", "References", "Reference"):
            if f in fields:
                _set_field(note, f, source)
                break

    # Images → configurable field (default: Lecture Notes)
    image_content = card_data.get("image_content", "")
    if image_content and image_field in fields:
        _set_field(note, image_field, image_content)

    note.tags = _build_tags(card_data, tags)
    col.add_note(note, deck_id)
    col.save()
    return True


def create_all_notes(cards: list, deck_name: str, tags: list, note_type_name: str = None,
                     image_field: str = "Lecture Notes") -> int:
    added = 0
    for card in cards:
        if create_note(card, deck_name, tags, note_type_name, image_field):
            added += 1
    if added:
        mw.reset()
    return added


def get_notes_by_filter(deck: str = "", tag: str = "") -> list:
    """Return list of (note_id, text, back_extra) matching deck and/or tag."""
    col = mw.col
    parts = []
    if deck:
        parts.append(f'deck:"{deck}"')
    if tag:
        parts.append(f'tag:"{tag}"')
    if not parts:
        return []
    query = " ".join(parts)
    note_ids = col.find_notes(query)
    results = []
    for nid in note_ids:
        note = col.get_note(nid)
        fields = _field_names(note.note_type())

        text = ""
        back = ""
        for f in ("Text", "text"):
            if f in fields:
                text = note[f]
                break
        for f in ("Back Extra", "Extra"):
            if f in fields:
                back = note[f]
                break

        # Fallback: if neither standard field has content, collect ALL non-empty
        # fields so notes from any note type (Basic, etc.) can still be processed
        if not text.strip() and not back.strip():
            parts_content = []
            for f in fields:
                val = note[f].strip()
                if val:
                    parts_content.append(f"[{f}]: {val}")
            text = "\n\n".join(parts_content)

        results.append((nid, text, back))
    return results


def create_note_copy(nid: int, card_data: dict, dest_deck_name: str,
                     note_type_name: str = None) -> bool:
    """Create an AnKing-format copy of nid in dest_deck with Claude-updated content."""
    col = mw.col
    try:
        original = col.get_note(nid)
    except Exception:
        return False

    # Always target the AnKing note type regardless of the original's type,
    # because the whole point is to produce a Malleus CM cloze card.
    model = _find_note_type(note_type_name)
    if not model:
        showWarning("No AnKing note type found. Check Settings.")
        return False

    deck_id = col.decks.id(dest_deck_name)
    note = col.new_note(model)
    fields = _field_names(model)

    # Rescue any <img> tags from the original note's fields that aren't already
    # captured in card_data (card_generator._reinsert_images covers Text/Back Extra
    # but the original might have a dedicated image field)
    orig_imgs = []
    for f in _field_names(original.note_type()):
        import re
        orig_imgs += re.findall(r'<img[^>]+>', original[f], re.IGNORECASE)
    if orig_imgs:
        current_back = card_data.get("back_extra", "")
        missing = [img for img in orig_imgs if img not in current_back]
        if missing:
            card_data = dict(card_data)
            card_data["back_extra"] = current_back + "\n" + "\n".join(missing)

    # Write Claude's output into the AnKing fields
    for f in ("Text", "text"):
        if f in fields:
            _set_field(note, f, card_data.get("text", ""))
            break

    back = card_data.get("back_extra", "")
    for f in ("Back Extra", "Extra"):
        if f in fields:
            _set_field(note, f, back)
            break

    source = card_data.get("source", "")
    if source:
        for f in ("Source", "source", "References", "Reference"):
            if f in fields:
                _set_field(note, f, source)
                break

    existing = [t for t in original.tags
                if not t.startswith("Malleus_CM") and t != BASE_TAG]
    note.tags = _build_tags(card_data, existing)

    col.add_note(note, deck_id)
    col.save()
    return True


def apply_update_to_note(nid: int, card_data: dict) -> bool:
    """Overwrite Text, Back Extra, Source and tags on an existing note."""
    col = mw.col
    try:
        note = col.get_note(nid)
    except Exception:
        return False
    fields = _field_names(note.note_type())

    for f in ("Text", "text"):
        if f in fields:
            _set_field(note, f, card_data.get("text", ""))
            break

    back = card_data.get("back_extra", "")
    for f in ("Back Extra", "Extra"):
        if f in fields:
            _set_field(note, f, back)
            break

    source = card_data.get("source", "")
    if source:
        for f in ("Source", "source", "References", "Reference"):
            if f in fields:
                _set_field(note, f, source)
                break

    # Preserve existing tags that are NOT Malleus_CM or made_by_claude_cards,
    # then replace with freshly-built set
    existing = [t for t in note.tags
                if not t.startswith("Malleus_CM") and t != BASE_TAG]
    note.tags = _build_tags(card_data, existing)

    col.update_note(note)
    col.save()
    return True


def open_add_cards_prefilled(card_data: dict, deck_name: str, tags: list,
                             note_type_name: str = None, image_field: str = "Lecture Notes"):
    """Open Anki Add Cards dialog with fields pre-filled from card_data."""
    from aqt import dialogs
    from aqt.qt import QTimer

    add_dialog = dialogs.open("AddCards", mw)
    add_dialog.activateWindow()

    def _fill():
        try:
            editor = add_dialog.editor
            note = editor.note
            if not note:
                return
            fields = _field_names(note.note_type())

            for f in ("Text", "text"):
                if f in fields:
                    note[f] = card_data.get("text", "")
                    break

            back = card_data.get("back_extra", "")
            for f in ("Back Extra", "Extra"):
                if f in fields:
                    note[f] = back
                    break

            source = card_data.get("source", "")
            if source:
                for f in ("Source", "source", "References", "Reference"):
                    if f in fields:
                        note[f] = source
                        break

            image_content = card_data.get("image_content", "")
            if image_content and image_field in fields:
                note[image_field] = image_content

            note.tags = _build_tags(card_data, tags)
            editor.loadNote()
        except Exception as e:
            print(f"[claude_cards] pre-fill error: {e}")

    QTimer.singleShot(250, _fill)

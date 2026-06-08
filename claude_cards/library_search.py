from aqt import mw, dialogs


def search_collection(keywords: str, deck: str = None) -> list:
    """Search Anki collection. Returns list of note IDs."""
    col = mw.col
    if not col:
        return []

    parts = []
    if keywords.strip():
        parts.append(keywords.strip())
    if deck and deck.strip() and deck.strip() != "All Decks":
        parts.append(f'deck:"{deck.strip()}"')

    if not parts:
        return []

    try:
        return list(col.find_notes(" ".join(parts)))
    except Exception as e:
        print(f"[claude_cards] search error: {e}")
        return []


def open_browser_with_nids(nids: list):
    """Open browser showing specific notes by ID."""
    if not nids:
        return
    query = " OR ".join(f"nid:{nid}" for nid in nids[:200])
    _open_browser(query)


def open_browser_with_query(query: str):
    _open_browser(query)


def _open_browser(query: str):
    browser = dialogs.open("Browser", mw)
    browser.activateWindow()
    browser.form.searchEdit.lineEdit().setText(query)
    if hasattr(browser, "onSearch"):
        browser.onSearch()
    else:
        browser.onSearchActivated()

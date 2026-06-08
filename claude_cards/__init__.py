from aqt import mw, gui_hooks
from aqt.qt import QAction, QKeySequence

ADDON_NAME = "claude_cards"

_dialog = None


def open_main_dialog():
    global _dialog
    try:
        from .ui.main_dialog import ClaudeCardDialog
        if _dialog is None or not _dialog.isVisible():
            _dialog = ClaudeCardDialog(mw)
        _dialog.show()
        _dialog.activateWindow()
        _dialog.raise_()
    except Exception as e:
        from aqt.utils import showWarning
        showWarning(f"Claude Card Maker failed to open:\n\n{e}")


def setup():
    config = mw.addonManager.getConfig(ADDON_NAME) or {}
    shortcut = config.get("shortcut", "Ctrl+Alt+C")

    action = QAction("Claude Card Maker", mw)
    action.setShortcut(QKeySequence(shortcut))
    action.triggered.connect(open_main_dialog)
    mw.form.menuTools.addAction(action)


gui_hooks.main_window_did_init.append(setup)

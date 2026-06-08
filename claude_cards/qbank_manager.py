import json
import os
from datetime import datetime


class QBankSession:
    def __init__(self):
        self.entries = []

    def add_entry(self, note: str, screenshot_path: str = None):
        self.entries.append(
            {
                "note": note,
                "screenshot": screenshot_path,
                "timestamp": datetime.now().strftime("%H:%M"),
                "done": False,
            }
        )

    def remove_entry(self, index: int):
        if 0 <= index < len(self.entries):
            self.entries.pop(index)

    def mark_done(self, index: int):
        if 0 <= index < len(self.entries):
            self.entries[index]["done"] = True

    def clear(self):
        self.entries = []

    def save(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.entries, f, indent=2)

    def load(self, path: str):
        if not os.path.exists(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.entries = json.load(f)
        except (json.JSONDecodeError, IOError):
            self.entries = []


# Module-level session — persists for the lifetime of the Anki process
session = QBankSession()

try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    _HAS_WEBENGINE = True
except ImportError:
    _HAS_WEBENGINE = False

from aqt.qt import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
                    QLineEdit, QUrl, QDesktopServices, Qt)


class InternalBrowserDialog(QDialog):
    def __init__(self, url: str, title: str = "Browser", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(1100, 780)
        self.setMinimumSize(800, 580)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Navigation bar
        nav = QHBoxLayout()
        nav.setContentsMargins(6, 5, 6, 5)
        nav.setSpacing(6)

        back_btn = QPushButton("←")
        back_btn.setFixedWidth(32)
        back_btn.setObjectName("secondary")
        fwd_btn = QPushButton("→")
        fwd_btn.setFixedWidth(32)
        fwd_btn.setObjectName("secondary")

        self._url_bar = QLineEdit(url)
        self._url_bar.returnPressed.connect(self._go)

        go_btn = QPushButton("Go")
        go_btn.setFixedWidth(40)
        go_btn.setObjectName("secondary")
        go_btn.clicked.connect(self._go)

        ext_btn = QPushButton("Open in Browser")
        ext_btn.setFixedWidth(120)
        ext_btn.setObjectName("secondary")
        ext_btn.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl(self._url_bar.text())))

        nav.addWidget(back_btn)
        nav.addWidget(fwd_btn)
        nav.addWidget(self._url_bar)
        nav.addWidget(go_btn)
        nav.addWidget(ext_btn)
        lay.addLayout(nav)

        self._view = QWebEngineView()
        self._view.setUrl(QUrl(url))
        self._view.urlChanged.connect(lambda u: self._url_bar.setText(u.toString()))
        back_btn.clicked.connect(self._view.back)
        fwd_btn.clicked.connect(self._view.forward)
        lay.addWidget(self._view)

    def _go(self):
        self._view.setUrl(QUrl(self._url_bar.text()))


def open_url(url: str, title: str = "Browser", use_internal: bool = True, parent=None):
    """Open a URL in an embedded Anki browser window or the system default browser."""
    if use_internal and _HAS_WEBENGINE:
        dlg = InternalBrowserDialog(url, title=title, parent=parent)
        dlg.show()
    else:
        QDesktopServices.openUrl(QUrl(url))

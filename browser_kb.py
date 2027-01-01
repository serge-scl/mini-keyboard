import sys
from PyQt6.QtCore import Qt, QUrl, QEvent
from PyQt6.QtGui import QAction, QKeyEvent
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QToolBar, QLineEdit, QTabWidget,
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton
)
from PyQt6.QtWebEngineWidgets import QWebEngineView


class FloatingKeyboard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pyramid Keyboard")
        # Окно поверх остальных и НЕ забирает фокус при клике
        self.setWindowFlags(
            Qt.WindowType.Tool |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self.shift_active = False
        self.buttons = []
        self.init_ui()

    def init_ui(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #2b2d30;
            }
            QPushButton {
                background-color: #e6e8eb;
                color: #1e1f22;
                border: 1px solid #b0b4ba;
                border-radius: 5px;
                font-size: 14px;
                font-weight: bold;
                min-width: 34px;
                min-height: 36px;
                padding: 4px 8px;
            }
            QPushButton:pressed {
                background-color: #cfd3d8;
            }
            QPushButton:checked {
                background-color: #9ec5fe;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        layout.setContentsMargins(8, 8, 8, 8)

        rows = [
            ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "⌫"],
            ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "[", "]"],
            ["a", "s", "d", "f", "g", "h", "j", "k", "l", ";", "'", "Enter"],
            ["Shift", "z", "x", "c", "v", "b", "n", "m", ",", ".", "/"],
            ["Space"]
        ]

        for row in rows:
            h_layout = QHBoxLayout()
            h_layout.setSpacing(5)
            for key_label in row:
                btn = QPushButton(key_label)
                btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)

                if key_label == "Space":
                    btn.setMinimumWidth(260)
                elif key_label in ("Shift", "Enter", "⌫"):
                    btn.setMinimumWidth(64)

                if key_label == "Shift":
                    btn.setCheckable(True)
                    btn.clicked.connect(self.toggle_shift)
                    self.shift_btn = btn
                else:
                    btn.clicked.connect(lambda _, k=key_label: self.on_key_click(k))
                    if len(key_label) == 1 and key_label.isalpha():
                        self.buttons.append(btn)

                h_layout.addWidget(btn)
            layout.addLayout(h_layout)

    def toggle_shift(self, checked: bool):
        self.shift_active = checked
        for btn in self.buttons:
            ch = btn.text()
            btn.setText(ch.upper() if checked else ch.lower())

    def on_key_click(self, label: str):
        target = QApplication.focusWidget()
        if not target:
            return

        if label == "⌫":
            key_code = Qt.Key.Key_Backspace
            text = ""
        elif label == "Enter":
            key_code = Qt.Key.Key_Return
            text = "\r"
        elif label == "Space":
            key_code = Qt.Key.Key_Space
            text = " "
        else:
            text = label.upper() if self.shift_active else label
            key_code = ord(text.upper()) if len(text) == 1 else Qt.Key.Key_unknown

        press = QKeyEvent(QEvent.Type.KeyPress, key_code, Qt.KeyboardModifier.NoModifier, text)
        release = QKeyEvent(QEvent.Type.KeyRelease, key_code, Qt.KeyboardModifier.NoModifier, text)
        QApplication.sendEvent(target, press)
        QApplication.sendEvent(target, release)

        if self.shift_active and len(label) == 1 and label.isalpha():
            self.shift_btn.setChecked(False)
            self.toggle_shift(False)


class Browser(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pyramid Keyboard Browser")
        self.resize(1200, 800)

        self.keyboard = FloatingKeyboard(self)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBarDoubleClicked.connect(lambda i: self.add_tab() if i == -1 else None)
        self.tabs.currentChanged.connect(self.sync_url_bar)
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.setCentralWidget(self.tabs)

        nav = QToolBar("Navigation")
        self.addToolBar(nav)

        back_btn = QAction("←", self)
        back_btn.triggered.connect(lambda: self.current_view().back())
        nav.addAction(back_btn)

        fwd_btn = QAction("→", self)
        fwd_btn.triggered.connect(lambda: self.current_view().forward())
        nav.addAction(fwd_btn)

        reload_btn = QAction("↻", self)
        reload_btn.triggered.connect(lambda: self.current_view().reload())
        nav.addAction(reload_btn)

        self.url_bar = QLineEdit()
        self.url_bar.returnPressed.connect(self.navigate_to_url)
        nav.addWidget(self.url_bar)

        kbd_btn = QAction("⌨", self)
        kbd_btn.setToolTip("Show / hide keyboard")
        kbd_btn.triggered.connect(self.toggle_keyboard)
        nav.addAction(kbd_btn)

        new_tab_btn = QAction("+", self)
        new_tab_btn.triggered.connect(lambda: self.add_tab())
        nav.addAction(new_tab_btn)

        self.add_tab("https://duckduckgo.com")

    def toggle_keyboard(self):
        if self.keyboard.isVisible():
            self.keyboard.hide()
        else:
            self.keyboard.show()

    def current_view(self) -> QWebEngineView:
        return self.tabs.currentWidget()

    def add_tab(self, url: str = "https://duckduckgo.com"):
        view = QWebEngineView()
        view.setUrl(QUrl(url))
        idx = self.tabs.addTab(view, "Loading...")
        self.tabs.setCurrentIndex(idx)
        view.urlChanged.connect(lambda qurl, v=view: self.on_url_changed(qurl, v))
        view.titleChanged.connect(lambda title, v=view: self.on_title_changed(title, v))

    def close_tab(self, idx: int):
        if self.tabs.count() > 1:
            self.tabs.removeTab(idx)

    def navigate_to_url(self):
        text = self.url_bar.text().strip()
        if not text:
            return
        if "." not in text or " " in text:
            url = QUrl(f"https://duckduckgo.com{text}")
        else:
            if not text.startswith(("http://", "https://")):
                text = "https://" + text
            url = QUrl(text)
        self.current_view().setUrl(url)

    def sync_url_bar(self, idx: int):
        view = self.tabs.widget(idx)
        if view:
            self.url_bar.setText(view.url().toString())

    def on_url_changed(self, qurl: QUrl, view: QWebEngineView):
        if view == self.current_view():
            self.url_bar.setText(qurl.toString())

    def on_title_changed(self, title: str, view: QWebEngineView):
        idx = self.tabs.indexOf(view)
        if idx != -1:
            self.tabs.setTabText(idx, title[:25] or "Tab")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Browser()
    window.show()
    sys.exit(app.exec())


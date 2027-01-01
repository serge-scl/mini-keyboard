import sys
from PyQt6.QtCore import Qt, QUrl, QEvent, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QKeyEvent
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QToolBar, QLineEdit, QTabWidget,
    QWidget, QVBoxLayout, QGridLayout, QLabel, QToolButton
)
from PyQt6.QtWebEngineWidgets import QWebEngineView


TB_CHARS = [
    "'1", '"2', "(3", "[4", "{5",
    "$6", "#7", "@8", ";9", "%0",
    ">+", "<-", "&*", ":/", "!=",
]
RL_CHARS = [
    "QW", "ER", "TY", "UI", "OP",
    "AS", "DF", "GH", "JK", "L^",
    "ZX", "CV", "BN", "M?", ",.",
]


class PyramidKeyboard(QWidget):
    key_pressed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cells = []
        layout = QGridLayout(self)
        layout.setSpacing(4)

        for index, (tb_chars, rl_chars) in enumerate(zip(TB_CHARS, RL_CHARS)):
            row, col = divmod(index, 5)
            tile = QWidget()
            keys = QGridLayout(tile)
            keys.setContentsMargins(2, 2, 2, 2)
            keys.setSpacing(1)

            top = self._symbol_button(tb_chars[0])
            bottom = self._symbol_button(tb_chars[1])
            left = self._symbol_button(rl_chars[0])
            right = self._symbol_button(rl_chars[1])
            tip = QLabel("x")
            tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tip.setMinimumSize(26, 24)

            keys.addWidget(top, 0, 1)
            keys.addWidget(left, 1, 0)
            keys.addWidget(tip, 1, 1)
            keys.addWidget(right, 1, 2)
            keys.addWidget(bottom, 2, 1)
            layout.addWidget(tile, row, col)
            self.cells.append((tile, (top, left, right, bottom), tip))

        self.setStyleSheet("""
            QToolButton {
                background: #d1eeee;
                color: #1e1f22;
                border: 1px solid #aeb8b8;
                border-radius: 3px;
                min-width: 15px;
                min-height: 15px;
                font-weight: bold;
            }
            QLabel {
                background: #d1eeee;
                color: #1e1f22;
                border-radius: 3px;
            }
        """)
        self.set_active(None)

    def _symbol_button(self, character):
        button = QToolButton()
        button.setText(character)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(
            lambda checked=False, ch=character: self.key_pressed.emit(ch)
        )
        return button

    def set_active(self, index):
        for cell_index, (_, buttons, tip) in enumerate(self.cells):
            active = cell_index == index
            style = (
                "background: #e6c229; color: #b42318; border: 1px solid #c5a51f;"
                if active
                else ""
            )
            for button in buttons:
                button.setStyleSheet(style)
            tip.setText("X" if active else "x")
            tip.setStyleSheet(style)

    def highlight_character(self, character):
        if not character:
            return
        folded = character.casefold()
        for index, (tb_chars, rl_chars) in enumerate(zip(TB_CHARS, RL_CHARS)):
            if folded in (tb_chars + rl_chars + rl_chars.lower()).casefold():
                self.set_active(index)
                return
        self.set_active(None)


class JoystickFrame(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QGridLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(3)

        for text, row, column in (
            ("←", 1, 0),
            ("shift", 0, 1),
            ("Del", 2, 1),
            ("Ctrl", 1, 2),
            ("Alt", 1, 3),
            ("Shift", 0, 4),
            ("Enter", 2, 4),
            ("→", 1, 5),
        ):
            label = QLabel(text)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label, row, column)

        self.left_indicator = self._indicator()
        self.right_indicator = self._indicator()
        layout.addWidget(self.left_indicator, 1, 1)
        layout.addWidget(self.right_indicator, 1, 4)

    def _indicator(self):
        indicator = QLabel("x")
        indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        indicator.setMinimumSize(26, 24)
        indicator.setStyleSheet(
            "background:#d1eeee; color:#1e1f22; border-radius:3px;"
        )
        return indicator

    def set_left(self, active):
        self._set_indicator(self.left_indicator, active)

    def set_right(self, active):
        self._set_indicator(self.right_indicator, active)

    @staticmethod
    def _set_indicator(indicator, active):
        if active:
            indicator.setText("X")
            indicator.setStyleSheet(
                "background:#e6c229; color:#b42318; border:1px solid #c5a51f; "
                "border-radius:3px;"
            )
        else:
            indicator.setText("x")
            indicator.setStyleSheet(
                "background:#d1eeee; color:#1e1f22; border-radius:3px;"
            )


class FloatingKeyboard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pyramid Keyboard")
        self.setWindowFlags(
            Qt.WindowType.Tool |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("""
            QWidget#windowContent {
                background-color: rgba(30, 31, 34, 64);
            }
        """)

        self.keyboard = PyramidKeyboard()
        self.joysticks = JoystickFrame()
        self.keyboard.key_pressed.connect(self.on_key_click)
        self._highlight_timer = QTimer(self)
        self._highlight_timer.setSingleShot(True)
        self._highlight_timer.timeout.connect(
            lambda: self.keyboard.set_active(None)
        )

        content = QWidget()
        content.setObjectName("windowContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(8, 6, 8, 8)
        layout.setSpacing(6)
        layout.addWidget(self.keyboard, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.joysticks, 0, Qt.AlignmentFlag.AlignHCenter)
        window_layout = QVBoxLayout(self)
        window_layout.setContentsMargins(0, 0, 0, 0)
        window_layout.addWidget(content)
        self._last_target = QApplication.focusWidget()
        QApplication.instance().focusChanged.connect(self._remember_focus)
        QApplication.instance().installEventFilter(self)

    def on_key_click(self, character: str):
        target = QApplication.focusWidget()
        if target is None or self.isAncestorOf(target):
            target = self._last_target
        if target is None:
            return

        key_code = ord(character.upper()) if len(character) == 1 else Qt.Key.Key_unknown
        press = QKeyEvent(
            QEvent.Type.KeyPress, key_code, Qt.KeyboardModifier.NoModifier, character
        )
        release = QKeyEvent(
            QEvent.Type.KeyRelease, key_code, Qt.KeyboardModifier.NoModifier, character
        )
        QApplication.sendEvent(target, press)
        QApplication.sendEvent(target, release)

    def _remember_focus(self, old, new):
        if new is not None and not self.isAncestorOf(new):
            self._last_target = new
        elif old is not None and not self.isAncestorOf(old):
            self._last_target = old

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.KeyPress:
            if isinstance(watched, QWidget) and not self.isAncestorOf(watched):
                self._last_target = watched
            side = self._joystick_side_for_key(event.key())
            if side == "left":
                self.joysticks.set_left(True)
            elif side == "right":
                self.joysticks.set_right(True)
            if event.text():
                self.keyboard.highlight_character(event.text())
                self._highlight_timer.start(500)
        elif event.type() == QEvent.Type.KeyRelease:
            side = self._joystick_side_for_key(event.key())
            if side == "left":
                self.joysticks.set_left(False)
            elif side == "right":
                self.joysticks.set_right(False)
            if event.text():
                self._highlight_timer.start(500)
        return super().eventFilter(watched, event)

    @staticmethod
    def _joystick_side_for_key(key):
        if key in (
            Qt.Key.Key_Backspace,
            Qt.Key.Key_Control,
            Qt.Key.Key_Delete,
            Qt.Key.Key_Shift,
        ):
            return "left"
        if key in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Space,
            Qt.Key.Key_Alt,
        ):
            return "right"
        return None

    def closeEvent(self, event):
        QApplication.instance().removeEventFilter(self)
        super().closeEvent(event)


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



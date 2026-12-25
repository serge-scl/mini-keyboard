import ast
import operator
import sys
import threading

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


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
    """3x5 symbol keyboard modeled after the pyramid layout in text_editor.py."""

    key_pressed = Signal(str)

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
            tip.setAlignment(Qt.AlignCenter)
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
                background: LightCyan2;
                color: #dfe1e5;
                border: 1px solid #aeb8b8;
                border-radius: 3px;
                min-width: 28px;
                min-height: 25px;
                font-weight: bold;
            }
            QLabel {
                background: LightCyan2;
                color: #dfe1e5;
                border-radius: 3px;
            }
        """)
        self.set_active(None)

    def _symbol_button(self, character):
        button = QToolButton()
        button.setText(character)
        button.setFocusPolicy(Qt.NoFocus)
        button.clicked.connect(lambda checked=False, ch=character: self.key_pressed.emit(ch))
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


class SheetWithKeyboard(QMainWindow):
    hid_report_received = Signal(int)
    hid_status_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sheet + Pyramid Keyboard")
        self.resize(1100, 680)
        self._hid_stop = threading.Event()
        self._highlight_timer = QTimer(self)
        self._highlight_timer.setSingleShot(True)
        self._highlight_timer.timeout.connect(lambda: self.keyboard.set_active(None))

        self.coord_label = QLabel("A1")
        self.formula_bar = QLineEdit()
        self.formula_bar.returnPressed.connect(self.handle_enter)

        top_bar = QHBoxLayout()
        top_bar.addWidget(self.coord_label)
        top_bar.addWidget(self.formula_bar, 1)

        self.table = QTableWidget(20, 10)
        self.table.setHorizontalHeaderLabels([chr(65 + i) for i in range(10)])
        self.table.setCurrentCell(0, 0)
        self.table.currentCellChanged.connect(self.on_cell_changed)
        self.table.itemChanged.connect(self.on_item_changed)

        self.keyboard = PyramidKeyboard()
        self.keyboard.key_pressed.connect(self.insert_character)
        self.hid_status = QLabel("HID: waiting for a matching device")
        self.hid_status.setWordWrap(True)

        controls = QGridLayout()
        controls.setSpacing(4)
        for row, keys in enumerate((
            ("Bksp", "Clear", "Enter", "Tab"),
            ("←", "↑", "↓", "→"),
        )):
            for col, key in enumerate(keys):
                button = QPushButton(key)
                button.setFocusPolicy(Qt.NoFocus)
                button.clicked.connect(lambda checked=False, k=key: self.handle_virtual_key(k))
                controls.addWidget(button, row, col)

        keyboard_panel = QWidget()
        keyboard_layout = QVBoxLayout(keyboard_panel)
        keyboard_layout.addWidget(self.keyboard)
        keyboard_layout.addLayout(controls)
        keyboard_layout.addWidget(self.hid_status)
        keyboard_layout.addStretch()
        keyboard_panel.setMinimumWidth(300)

        sheet_panel = QWidget()
        sheet_layout = QVBoxLayout(sheet_panel)
        sheet_layout.addLayout(top_bar)
        sheet_layout.addWidget(self.table)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(keyboard_panel)
        splitter.addWidget(sheet_panel)
        splitter.setSizes([350, 750])
        self.setCentralWidget(splitter)

        self.keyboard.key_pressed.connect(lambda _: self.formula_bar.setFocus())
        self.hid_report_received.connect(self.on_hid_report)
        self.hid_status_changed.connect(self.hid_status.setText)
        QApplication.instance().installEventFilter(self)
        self.start_hid_listener()

    def current_coord(self):
        row, col = self.table.currentRow(), self.table.currentColumn()
        return f"{chr(65 + max(col, 0))}{max(row, 0) + 1}"

    def on_cell_changed(self, row, col, *_):
        self.coord_label.setText(f"{chr(65 + col)}{row + 1}")
        item = self.table.item(row, col)
        self.formula_bar.setText(item.text() if item else "")

    def on_item_changed(self, item):
        if item.row() == self.table.currentRow() and item.column() == self.table.currentColumn():
            self.formula_bar.setText(item.text())

    def commit_formula_bar(self):
        row, col = self.table.currentRow(), self.table.currentColumn()
        if row >= 0 and col >= 0:
            self.set_cell_text(row, col, self.formula_bar.text())

    def set_cell_text(self, row, col, text):
        item = self.table.item(row, col)
        if item is None:
            item = QTableWidgetItem()
            self.table.setItem(row, col, item)
        item.setText(text)
        self.formula_bar.setText(text)

    def insert_character(self, character):
        self.formula_bar.insert(character)
        self.commit_formula_bar()
        self.formula_bar.setFocus()

    def handle_virtual_key(self, key):
        row, col = self.table.currentRow(), self.table.currentColumn()
        if row < 0 or col < 0:
            return

        moves = {"←": (0, -1), "→": (0, 1), "↑": (-1, 0), "↓": (1, 0)}
        if key in moves:
            dr, dc = moves[key]
            self.table.setCurrentCell(
                max(0, min(self.table.rowCount() - 1, row + dr)),
                max(0, min(self.table.columnCount() - 1, col + dc)),
            )
        elif key == "Bksp":
            cursor = self.formula_bar.cursorPosition()
            if self.formula_bar.hasSelectedText():
                self.formula_bar.insert("")
            elif cursor > 0:
                self.formula_bar.setSelection(cursor - 1, 1)
                self.formula_bar.insert("")
            self.commit_formula_bar()
            self.formula_bar.setFocus()
        elif key == "Clear":
            self.formula_bar.clear()
            self.commit_formula_bar()
            self.formula_bar.setFocus()
        elif key == "Enter":
            self.handle_enter()
        elif key == "Tab":
            self.table.setCurrentCell(row, min(self.table.columnCount() - 1, col + 1))

    def handle_enter(self):
        self.commit_and_advance(
            self.table.currentRow(),
            self.table.currentColumn(),
            self.formula_bar.text(),
        )

    def commit_and_advance(self, row, col, text):
        if row < 0 or col < 0:
            return
        self.set_cell_text(row, col, self.evaluate(text))
        self.table.setCurrentCell(min(self.table.rowCount() - 1, row + 1), col)

    def evaluate(self, text):
        if not text.startswith("="):
            return text

        binary_ops = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.FloorDiv: operator.floordiv,
            ast.Mod: operator.mod,
            ast.Pow: operator.pow,
        }
        unary_ops = {ast.UAdd: operator.pos, ast.USub: operator.neg}

        def calculate(node):
            if isinstance(node, ast.Expression):
                return calculate(node.body)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                return node.value
            if isinstance(node, ast.BinOp) and type(node.op) in binary_ops:
                left, right = calculate(node.left), calculate(node.right)
                if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                    raise ValueError("Formula exponent is too large")
                result = binary_ops[type(node.op)](left, right)
                if isinstance(result, int) and result.bit_length() > 4096:
                    raise ValueError("Formula result is too large")
                return result
            if isinstance(node, ast.UnaryOp) and type(node.op) in unary_ops:
                return unary_ops[type(node.op)](calculate(node.operand))
            raise ValueError("Unsupported formula")

        try:
            return str(calculate(ast.parse(text[1:], mode="eval")))
        except (ArithmeticError, SyntaxError, ValueError, TypeError, OverflowError):
            return "#ERR"

    def eventFilter(self, watched, event):
        if event.type() == QEvent.KeyPress:
            if (
                event.key() in (Qt.Key_Return, Qt.Key_Enter)
                and (watched is self.table or self.table.isAncestorOf(watched))
            ):
                row, col = self.table.currentRow(), self.table.currentColumn()
                text = watched.text() if isinstance(watched, QLineEdit) else self.formula_bar.text()
                self.commit_and_advance(row, col, text)
                return True
            text = event.text()
            if text:
                self.keyboard.highlight_character(text)
                self._highlight_timer.start(500)
        elif event.type() == QEvent.KeyRelease and event.text():
            self._highlight_timer.start(500)
        return super().eventFilter(watched, event)

    def on_hid_report(self, value):
        if value in (16, 19):
            self.keyboard.set_active(None)
        elif value == 0:
            self.keyboard.set_active(0)
        elif 1 <= value <= 15:
            self.keyboard.set_active(value - 1)
        self._highlight_timer.start(500)

    def start_hid_listener(self, vid=None, pid=None, report_len=64, timeout_ms=500):
        """Listen for [0xAA, key_index] reports from a matching external HID device."""
        try:
            import hid
        except ImportError:
            self.hid_status_changed.emit("HID: install the optional 'hid' package to enable device reports")
            return

        def open_device():
            if vid is not None and pid is not None:
                device = hid.device()
                device.open(vid, pid)
                return device

            for info in hid.enumerate():
                description = " ".join((
                    info.get("product_string") or "",
                    info.get("manufacturer_string") or "",
                )).casefold()
                if any(name in description for name in ("circuitpython", "adafruit", "tinyusb", "pico")):
                    device = hid.device()
                    device.open_path(info["path"])
                    return device
            return None

        def listen():
            device = None
            try:
                device = open_device()
                if device is None:
                    self.hid_status_changed.emit("HID: no matching CircuitPython/Adafruit/Pico device found")
                    return
                self.hid_status_changed.emit("HID: listening")
                nonblocking = False
                while not self._hid_stop.is_set():
                    if nonblocking:
                        report = device.read(report_len)
                        if not report:
                            self._hid_stop.wait(0.05)
                    else:
                        try:
                            report = device.read(report_len, timeout_ms)
                        except TypeError:
                            device.set_nonblocking(True)
                            nonblocking = True
                            report = device.read(report_len)
                            if not report:
                                self._hid_stop.wait(0.05)
                    if report and len(report) >= 2 and report[0] == 0xAA:
                        self.hid_report_received.emit(int(report[1]))
            except Exception as error:
                if not self._hid_stop.is_set():
                    self.hid_status_changed.emit(f"HID: listener error: {error}")
            finally:
                if device is not None:
                    device.close()

        threading.Thread(target=listen, name="hid-listener", daemon=True).start()

    def closeEvent(self, event):
        self._hid_stop.set()
        QApplication.instance().removeEventFilter(self)
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = SheetWithKeyboard()
    win.show()
    sys.exit(app.exec())


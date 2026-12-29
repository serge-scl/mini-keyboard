import ast
import csv
import operator
import sys
import threading

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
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
                background:  #d1eeee;
                color: #1e1f22;
                border: 1px solid #aeb8b8;
                border-radius: 3px;
                min-width: 15px;
                min-height: 15px;
                font-weight: bold;
            }
            QLabel {
                background:  #d1eeee;
                color: #1e1f22;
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


class JoystickFrame(QWidget):
    """Display the two joystick indicators and their associated modifiers."""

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
            label.setAlignment(Qt.AlignCenter)
            layout.addWidget(label, row, column)

        self.left_indicator = self._indicator()
        self.right_indicator = self._indicator()
        layout.addWidget(self.left_indicator, 1, 1)
        layout.addWidget(self.right_indicator, 1, 4)

    def _indicator(self):
        indicator = QLabel("x")
        indicator.setAlignment(Qt.AlignCenter)
        indicator.setMinimumSize(26, 24)
        indicator.setStyleSheet("background:#d1eeee ; color: #1e1f22; border-radius: 3px;")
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
                "background: #e6c229; color: #b42318; border: 1px solid #c5a51f; border-radius: 3px;"
            )
        else:
            indicator.setText("x")
            indicator.setStyleSheet("background: #d1eeee; color: #1e1f22; border-radius: 3px;")


class SheetWithKeyboard(QMainWindow):
    hid_report_received = Signal(int)
    hid_status_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("""
            QMainWindow {
                background-color: rgba(30, 31, 34, 64);
            }
            QWidget#windowContent {
                background-color: rgba(30, 31, 34, 64);
            }
        """)
        self.setWindowTitle("Sheet + Pyramid Keyboard")
        self.resize(500, 780)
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
        self.formula_bar_container = QWidget()
        self.formula_bar_container.setLayout(top_bar)

        self.table = QTableWidget(40, 15)
        self.table.setHorizontalHeaderLabels([self.column_label(i) for i in range(15)])
        self.table.setCurrentCell(0, 0)
        self.table.currentCellChanged.connect(self.on_cell_changed)
        self.table.itemChanged.connect(self.on_item_changed)

        self.keyboard = PyramidKeyboard()
        self.keyboard.key_pressed.connect(self.insert_character)
        self.joysticks = JoystickFrame()
        self.hid_status = QLabel("HID: waiting for a matching device")
        self.hid_status.setWordWrap(True)

        self._build_spreadsheet_menus()

        content = QWidget()
        content.setObjectName("windowContent")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(8, 6, 8, 8)
        content_layout.setSpacing(6)
        content_layout.addWidget(self.formula_bar_container)
        content_layout.addWidget(self.table, 1)
        content_layout.addWidget(self.hid_status)
        content_layout.addWidget(self.keyboard, 0, Qt.AlignHCenter)
        content_layout.addWidget(self.joysticks, 0, Qt.AlignHCenter)
        self.setCentralWidget(content)

        self.keyboard.key_pressed.connect(lambda _: self.formula_bar.setFocus())
        self.hid_report_received.connect(self.on_hid_report)
        self.hid_status_changed.connect(self.hid_status.setText)
        QApplication.instance().installEventFilter(self)
        self.start_hid_listener()

    def _build_spreadsheet_menus(self):
        file_menu = self.menuBar().addMenu("File")
        edit_menu = self.menuBar().addMenu("Edit")
        view_menu = self.menuBar().addMenu("View")
        insert_menu = self.menuBar().addMenu("Insert")

        new_action = self._create_action(
            "New", self.new_sheet, QStyle.SP_FileIcon, QKeySequence.New
        )
        open_action = self._create_action(
            "Open CSV...", self.open_csv, QStyle.SP_DialogOpenButton, QKeySequence.Open
        )
        save_action = self._create_action(
            "Save CSV...", self.save_csv, QStyle.SP_DialogSaveButton, QKeySequence.Save
        )
        file_menu.addActions((new_action, open_action, save_action))
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close)

        cut_action = self._create_action("Cut", self.cut_cell, QStyle.SP_TrashIcon, QKeySequence.Cut)
        copy_action = self._create_action(
            "Copy", self.copy_cells, QStyle.SP_FileDialogContentsView, QKeySequence.Copy
        )
        paste_action = self._create_action(
            "Paste", self.paste_cells, QStyle.SP_DialogApplyButton, QKeySequence.Paste
        )
        edit_menu.addActions((cut_action, copy_action, paste_action))

        self.formula_bar_action = QAction("Formula Bar", self)
        self.formula_bar_action.setCheckable(True)
        self.formula_bar_action.setChecked(True)
        self.formula_bar_action.toggled.connect(self.formula_bar_container.setVisible)
        view_menu.addAction(self.formula_bar_action)

        insert_row_action = self._create_action(
            "Insert Row Above", self.insert_row, QStyle.SP_ArrowDown
        )
        insert_column_action = self._create_action(
            "Insert Column Left", self.insert_column, QStyle.SP_ArrowRight
        )
        insert_menu.addActions((insert_row_action, insert_column_action))

        toolbar = QToolBar("Spreadsheet")
        toolbar.setMovable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.addToolBar(toolbar)
        for action in (
            new_action,
            open_action,
            save_action,
            None,
            cut_action,
            copy_action,
            paste_action,
            None,
            insert_row_action,
            insert_column_action,
        ):
            if action is None:
                toolbar.addSeparator()
            else:
                toolbar.addAction(action)

    def _create_action(self, text, callback, icon, shortcut=None):
        action = QAction(self.style().standardIcon(icon), text, self)
        action.triggered.connect(callback)
        if shortcut is not None:
            action.setShortcut(shortcut)
        return action

    def current_coord(self):
        row, col = self.table.currentRow(), self.table.currentColumn()
        return f"{self.column_label(max(col, 0))}{max(row, 0) + 1}"

    @staticmethod
    def column_label(column):
        label = ""
        while column >= 0:
            label = chr(column % 26 + 65) + label
            column = column // 26 - 1
        return label

    def on_cell_changed(self, row, col, *_):
        self.coord_label.setText(f"{self.column_label(col)}{row + 1}")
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

    def new_sheet(self):
        self.table.clearContents()
        self.formula_bar.clear()
        self.table.setCurrentCell(0, 0)

    def open_csv(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Spreadsheet", "", "CSV files (*.csv);;All files (*)"
        )
        if not path:
            return
        try:
            with open(path, newline="", encoding="utf-8-sig") as file:
                rows = list(csv.reader(file))
            self.new_sheet()
            self.table.setRowCount(max(self.table.rowCount(), len(rows)))
            column_count = max((len(row) for row in rows), default=0)
            self.table.setColumnCount(max(self.table.columnCount(), column_count))
            self.table.setHorizontalHeaderLabels(
                [self.column_label(index) for index in range(self.table.columnCount())]
            )
            for row_index, row in enumerate(rows):
                for column_index, value in enumerate(row):
                    self.set_cell_text(row_index, column_index, value)
        except (OSError, csv.Error, UnicodeError) as error:
            QMessageBox.warning(self, "Open Spreadsheet", f"Could not open CSV file:\n{error}")

    def save_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Spreadsheet", "", "CSV files (*.csv);;All files (*)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                for row in range(self.table.rowCount()):
                    writer.writerow([
                        self.table.item(row, column).text()
                        if self.table.item(row, column) is not None
                        else ""
                        for column in range(self.table.columnCount())
                    ])
        except (OSError, csv.Error) as error:
            QMessageBox.warning(self, "Save Spreadsheet", f"Could not save CSV file:\n{error}")

    def copy_cells(self):
        selected_ranges = self.table.selectedRanges()
        if selected_ranges:
            selected = selected_ranges[0]
            top, bottom = selected.topRow(), selected.bottomRow()
            left, right = selected.leftColumn(), selected.rightColumn()
        else:
            top = bottom = self.table.currentRow()
            left = right = self.table.currentColumn()
        if top < 0 or left < 0:
            return
        text = "\n".join(
            "\t".join(
                self.table.item(row, column).text()
                if self.table.item(row, column) is not None
                else ""
                for column in range(left, right + 1)
            )
            for row in range(top, bottom + 1)
        )
        QApplication.clipboard().setText(text)

    def cut_cell(self):
        self.copy_cells()
        for item in self.table.selectedItems():
            item.setText("")
        if not self.table.selectedItems():
            row, column = self.table.currentRow(), self.table.currentColumn()
            if row >= 0 and column >= 0:
                self.set_cell_text(row, column, "")

    def paste_cells(self):
        row, column = self.table.currentRow(), self.table.currentColumn()
        if row < 0 or column < 0:
            return
        values = [line.split("\t") for line in QApplication.clipboard().text().splitlines()]
        if not values:
            return
        self.table.setRowCount(max(self.table.rowCount(), row + len(values)))
        column_count = max(len(line) for line in values)
        self.table.setColumnCount(max(self.table.columnCount(), column + column_count))
        for row_offset, line in enumerate(values):
            for column_offset, value in enumerate(line):
                self.set_cell_text(row + row_offset, column + column_offset, value)

    def insert_row(self):
        row = max(self.table.currentRow(), 0)
        self.table.insertRow(row)

    def insert_column(self):
        column = max(self.table.currentColumn(), 0)
        self.table.insertColumn(column)
        self.table.setHorizontalHeaderLabels(
            [self.column_label(index) for index in range(self.table.columnCount())]
        )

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
            side = self._joystick_side_for_key(event.key())
            if side == "left":
                self.joysticks.set_left(True)
            elif side == "right":
                self.joysticks.set_right(True)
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
        elif event.type() == QEvent.KeyRelease:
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
        if key in (Qt.Key_Backspace, Qt.Key_Control, Qt.Key_Delete, Qt.Key_Shift):
            return "left"
        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space, Qt.Key_Alt):
            return "right"
        return None

    def on_hid_report(self, value):
        if value in (16, 19):
            self.keyboard.set_active(None)
            self.joysticks.set_left(False)
            self.joysticks.set_right(False)
        elif value == 0:
            self.keyboard.set_active(0)
        elif 1 <= value <= 15:
            self.keyboard.set_active(value - 1)
        elif value == 17:
            self.joysticks.set_left(True)
        elif value == 18:
            self.joysticks.set_right(True)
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


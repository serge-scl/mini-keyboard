import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QPushButton, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget
)

KEYBOARD_ROWS = [
    [("1", 1), ("2", 1), ("3", 1), ("4", 1), ("5", 1), ("6", 1), ("7", 1), ("8", 1), ("9", 1), ("0", 1), ("-", 1), ("=", 1), ("Bksp", 2)],
    [("Tab", 2), ("Q", 1), ("W", 1), ("E", 1), ("R", 1), ("T", 1), ("Y", 1), ("U", 1), ("I", 1), ("O", 1), ("P", 1), ("+", 1), ("*", 1), ("/", 1)],
    [("A", 1), ("S", 1), ("D", 1), ("F", 1), ("G", 1), ("H", 1), ("J", 1), ("K", 1), ("L", 1), (":", 1), ("(", 1), (")", 1), ("Enter", 2)],
    [("Z", 1), ("X", 1), ("C", 1), ("V", 1), ("B", 1), ("N", 1), ("M", 1), (".", 1), ("Clear", 2), ("←", 1), ("↑", 1), ("↓", 1), ("→", 1)],
]


class KeyboardWidget(QWidget):
    def __init__(self, on_key_pressed):
        super().__init__()
        self.on_key_pressed = on_key_pressed
        self.buttons = {}
        layout = QGridLayout(self)
        layout.setSpacing(4)

        for r_idx, row in enumerate(KEYBOARD_ROWS):
            c_idx = 0
            for label, span in row:
                btn = QPushButton(label)
                btn.setFocusPolicy(Qt.NoFocus)  # Не забираем фокус у таблицы
                btn.setMinimumHeight(38)
                btn.clicked.connect(lambda _, k=label: self.on_key_pressed(k))
                layout.addWidget(btn, r_idx, c_idx, 1, span)
                self.buttons[label.upper()] = btn
                c_idx += span

        self.setStyleSheet("""
            QPushButton { background: #2b2d30; color: #f0f0f0; border-radius: 5px; font-weight: bold; }
            QPushButton:pressed, QPushButton[active="true"] { background: #3b82f6; color: white; }
        """)

    def set_highlight(self, key_name: str, active: bool):
        btn = self.buttons.get(key_name.upper())
        if btn:
            btn.setProperty("active", active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)


class SheetWithKeyboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sheet + Keyboard Layout")
        self.resize(1000, 680)

        self.coord_label = QLabel("A1")
        self.formula_bar = QLineEdit()
        self.formula_bar.returnPressed.connect(self.commit_formula_bar)

        top_bar = QHBoxLayout()
        top_bar.addWidget(self.coord_label)
        top_bar.addWidget(self.formula_bar)

        self.table = QTableWidget(20, 10)
        self.table.setHorizontalHeaderLabels([chr(65 + i) for i in range(10)])
        self.table.setCurrentCell(0, 0)
        self.table.currentCellChanged.connect(self.on_cell_changed)
        self.table.itemChanged.connect(self.on_item_changed)

        self.keyboard = KeyboardWidget(self.handle_virtual_key)

        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(self.table)
        splitter.addWidget(self.keyboard)
        splitter.setSizes([430, 200])

        container = QWidget()
        root = QVBoxLayout(container)
        root.addLayout(top_bar)
        root.addWidget(splitter)
        self.setCentralWidget(container)

    def current_coord(self) -> str:
        r, c = self.table.currentRow(), self.table.currentColumn()
        return f"{chr(65 + max(c, 0))}{max(r, 0) + 1}"

    def on_cell_changed(self, row, col, *_):
        self.coord_label.setText(f"{chr(65 + col)}{row + 1}")
        item = self.table.item(row, col)
        self.formula_bar.setText(item.text() if item else "")

    def on_item_changed(self, item):
        if item.row() == self.table.currentRow() and item.column() == self.table.currentColumn():
            self.formula_bar.setText(item.text())

    def commit_formula_bar(self):
        r, c = self.table.currentRow(), self.table.currentColumn()
        self.set_cell_text(r, c, self.formula_bar.text())

    def set_cell_text(self, r, c, text):
        item = self.table.item(r, c)
        if not item:
            item = QTableWidgetItem()
            self.table.setItem(r, c, item)
        item.setText(text)
        self.formula_bar.setText(text)

    def handle_virtual_key(self, key: str):
        r, c = self.table.currentRow(), self.table.currentColumn()
        if r < 0 or c < 0:
            return
        cur_text = self.table.item(r, c).text() if self.table.item(r, c) else ""

        moves = {"←": (0, -1), "→": (0, 1), "↑": (-1, 0), "↓": (1, 0)}
        if key in moves:
            dr, dc = moves[key]
            nr = max(0, min(self.table.rowCount() - 1, r + dr))
            nc = max(0, min(self.table.columnCount() - 1, c + dc))
            self.table.setCurrentCell(nr, nc)
        elif key == "Bksp":
            self.set_cell_text(r, c, cur_text[:-1])
        elif key == "Clear":
            self.set_cell_text(r, c, "")
        elif key == "Enter":
            self.set_cell_text(r, c, self.evaluate(cur_text))
            self.table.setCurrentCell(min(self.table.rowCount() - 1, r + 1), c)
        elif key == "Tab":
            self.table.setCurrentCell(r, min(self.table.columnCount() - 1, c + 1))
        else:
            self.set_cell_text(r, c, cur_text + key)

    def evaluate(self, text: str) -> str:
        if not text.startswith("="):
            return text
        try:
            return str(eval(text[1:], {"__builtins__": {}}, {}))
        except Exception:
            return "#ERR"

    def keyPressEvent(self, event):
        if event.text():
            self.keyboard.set_highlight(event.text(), True)
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.text():
            self.keyboard.set_highlight(event.text(), False)
        super().keyReleaseEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = SheetWithKeyboard()
    win.show()
    sys.exit(app.exec())


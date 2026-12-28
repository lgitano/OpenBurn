"""
OpenBurn - Left Creation & Color Palette Toolbar
Provides LightBurn-style tool selection (Select, Line, Rectangle, Ellipse,
Polygon, Text), polygon corner configuration, boolean geometry triggers,
active layer color swatches, and quick item deletion.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QButtonGroup, QSpinBox, QLabel, QFrame
)
from PySide6.QtCore import Signal

LAYER_PALETTE = [
    ("#000000", "00"),
    ("#0000ff", "01"),
    ("#ff0000", "02"),
    ("#00aa00", "03"),
    ("#ff8800", "04"),
]


class LeftToolbarWidget(QWidget):
    """Vertical toolbar for vector drawing tools, booleans, and layer color assignment."""

    tool_changed = Signal(str)       # "select", "line", "rect", "ellipse", "polygon", "text"
    color_changed = Signal(str)      # "#rrggbb"
    boolean_requested = Signal(str)  # "union", "diff", "inter"
    delete_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedWidth(56)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)

        tools = [
            ("↖", "select", "Select / Move (Esc)"),
            ("╱", "line", "Draw Lines / Polyline (Right-click to finish)"),
            ("▭", "rect", "Draw Rectangle (Hold Shift for Square)"),
            ("◯", "ellipse", "Draw Ellipse (Hold Shift for Circle)"),
            ("A", "text", "Create Vector Text"),
            ("⬡", "polygon", "Draw Polygon (Hold Shift for Regular)"),
        ]

        for icon, key, tip in tools:
            btn = QPushButton(icon)
            btn.setCheckable(True)
            btn.setToolTip(tip)
            btn.setFixedSize(46, 36)
            btn.setStyleSheet("""
                QPushButton { font-size: 16px; font-weight: bold; padding: 0px; }
                QPushButton:checked { background-color: #007acc; color: white; border: 1px solid #4fc3f7; }
            """)
            if key == "select":
                btn.setChecked(True)
            btn.clicked.connect(lambda _, k=key: self.tool_changed.emit(k))
            self.btn_group.addButton(btn)
            layout.addWidget(btn)


        # Polygon side count selector
        lbl = QLabel("Ecken:")
        lbl.setStyleSheet("font-size: 10px; color: #aaa;")
        self.sides_spin = QSpinBox()
        self.sides_spin.setRange(3, 24)
        self.sides_spin.setValue(6)
        self.sides_spin.setToolTip("Number of sides for the Polygon tool")
        layout.addWidget(lbl)
        layout.addWidget(self.sides_spin)

        # Boolean operations (Union, Subtract, Intersect)
        bool_line = QFrame()
        bool_line.setFrameShape(QFrame.HLine)
        layout.addWidget(bool_line)

        for sym, op, tip in [
            ("∪", "union", "Boolean Union (Select 2+ shapes)"),
            ("−", "diff", "Boolean Subtract A - B (Select 2+ shapes)"),
            ("∩", "inter", "Boolean Intersect (Select 2+ shapes)"),
        ]:
            b_btn = QPushButton(sym)
            b_btn.setToolTip(tip)
            b_btn.setFixedSize(46, 36)
            b_btn.setStyleSheet("font-size: 16px; font-weight: bold; padding: 0px;")
            b_btn.clicked.connect(lambda _, o=op: self.boolean_requested.emit(o))
            layout.addWidget(b_btn)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        layout.addWidget(line)

        # Quick layer color palette
        self.active_color = "#000000"
        self.color_group = QButtonGroup(self)
        self.color_group.setExclusive(True)

        for hex_c, code in LAYER_PALETTE:
            c_btn = QPushButton(code)
            c_btn.setCheckable(True)
            c_btn.setFixedSize(46, 26)
            txt_c = "#ffffff" if hex_c in ("#000000", "#0000ff") else "#000000"
            c_btn.setStyleSheet(f"""
                QPushButton {{ background-color: {hex_c}; color: {txt_c}; font-weight: bold; font-size: 10px; padding: 0px; }}
                QPushButton:checked {{ border: 2px solid #ffffff; }}
            """)
            if hex_c == "#000000":
                c_btn.setChecked(True)
            c_btn.clicked.connect(lambda _, c=hex_c: self._select_color(c))
            self.color_group.addButton(c_btn)
            layout.addWidget(c_btn)

        layout.addStretch()

        del_btn = QPushButton("🗑")
        del_btn.setToolTip("Delete selected items (Del)")
        del_btn.setFixedSize(46, 36)
        del_btn.clicked.connect(self.delete_requested.emit)
        layout.addWidget(del_btn)

    def _select_color(self, hex_c: str) -> None:
        self.active_color = hex_c
        self.color_changed.emit(hex_c)

    def reset_to_select(self) -> None:
        self.btn_group.buttons()[0].setChecked(True)
        self.tool_changed.emit("select")


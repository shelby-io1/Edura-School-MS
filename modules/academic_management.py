"""
Academic Management Module for School Management System.
Redesigned with ModernCard containers, period schedule timetable grid, and curriculum tools.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QStackedWidget
)
from PySide6.QtGui import QFont
from PySide6.QtCore import Qt, Signal
import core.theme as theme
from core.widgets import ModernCard, PageHeader
from modules.timetable_module import TimetableView


class AcademicManagementView(QWidget):
    back_requested = Signal()
    navigate_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        theme.apply_page_background(self)
        self.main_lay = QVBoxLayout(self)
        self.main_lay.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget()
        self.main_lay.addWidget(self.stack)

        self.hub_widget = self.create_hub_view()
        self.stack.addWidget(self.hub_widget)

        self.timetable_widget = TimetableView()
        self.stack.addWidget(self.timetable_widget)

        self.stack.setCurrentIndex(0)

    def set_sub_view(self, sub_route: str):
        sub = sub_route.lower().strip()
        if sub in ("hub", "overview", ""):
            self.stack.setCurrentIndex(0)
        elif sub in ("timetable", "schedule"):
            self.open_timetable()

    def open_timetable(self):
        already_active = self.timetable_is_active()
        self.stack.setCurrentIndex(1)
        if not already_active:
            self.timetable_widget.refresh()

    def timetable_is_active(self) -> bool:
        return self.stack.currentWidget() is self.timetable_widget

    def create_hub_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(24)

        header = PageHeader(
            "Academic Management Center",
            "Curriculum schedules, daily class timetables, examination calendars, and terms"
        )
        layout.addWidget(header)

        # Academic Tool Tiles
        grid_lay = QHBoxLayout()
        grid_lay.setSpacing(20)

        c1 = self.create_hub_tile(
            "Class Timetable",
            "Configure Monday to Friday period-wise subject allocations.",
            "🗓️", theme.PRIMARY, self.open_timetable
        )
        c3 = self.create_hub_tile(
            "Term Results",
            "Review student assessment performance and print term report cards.",
            "📊", "#8B5CF6", lambda: self.navigate_requested.emit("results")
        )
        c4 = self.create_hub_tile(
            "Syllabus Progress",
            "Track curriculum chapter checklists and lecture topic coverage.",
            "📖", theme.WARNING, lambda: self.navigate_requested.emit("syllabus")
        )

        grid_lay.addWidget(c1)
        grid_lay.addWidget(c3)
        grid_lay.addWidget(c4)
        layout.addLayout(grid_lay)

        layout.addStretch()
        return widget

    def create_hub_tile(self, title: str, desc: str, icon: str, color_hex: str, callback) -> ModernCard:
        card = ModernCard()
        card.setFixedHeight(210)
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(22, 22, 22, 22)
        card_lay.setSpacing(10)

        icon_box = QFrame()
        icon_box.setFixedSize(44, 44)
        icon_box.setStyleSheet(f"""
            QFrame {{
                background-color: {color_hex}15;
                border: 1px solid {color_hex}33;
                border-radius: 10px;
            }}
        """)
        i_lay = QVBoxLayout(icon_box)
        i_lay.setContentsMargins(0, 0, 0, 0)
        i_lbl = QLabel(icon)
        i_lbl.setAlignment(Qt.AlignCenter)
        i_lbl.setFont(QFont("Segoe UI Emoji", 18))
        i_lay.addWidget(i_lbl)
        card_lay.addWidget(icon_box)

        lbl_t = QLabel(title)
        lbl_t.setFont(theme.font_h2())
        lbl_t.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 700;")
        card_lay.addWidget(lbl_t)

        lbl_d = QLabel(desc)
        lbl_d.setFont(theme.font_small())
        lbl_d.setStyleSheet(f"color: {theme.TEXT_SECONDARY};")
        lbl_d.setWordWrap(True)
        card_lay.addWidget(lbl_d)

        card_lay.addStretch()

        btn = theme.create_outline_button(f"Manage {title} →")
        btn.setFixedHeight(32)
        btn.clicked.connect(callback)
        card_lay.addWidget(btn)

        return card

"""Help Center with school-specific contact details and developer information."""
from html import escape

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QScrollArea,
)
from PySide6.QtCore import Qt, Signal

import core.theme as theme
import core.database as db
from core.widgets import ModernCard, PageHeader, StatusBadge


class HelpView(QWidget):
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._contact_values = {}
        self.init_ui()
        self.refresh_data()

    def init_ui(self):
        theme.apply_page_background(self)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(32, 24, 32, 28)
        layout.setSpacing(20)

        layout.addWidget(PageHeader(
            "Help & Support",
            "Quick guidance, data backup information, developer details, and school contacts",
        ))

        cards = QGridLayout()
        cards.setHorizontalSpacing(18)
        cards.setVerticalSpacing(18)
        cards.addWidget(self._guide_card(), 0, 0)
        cards.addWidget(self._backup_card(), 0, 1)
        cards.addWidget(self._developer_card(), 1, 0)
        cards.addWidget(self._campus_contact_card(), 1, 1)
        cards.setColumnStretch(0, 1)
        cards.setColumnStretch(1, 1)
        layout.addLayout(cards)
        layout.addStretch(1)

        scroll.setWidget(container)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)

    @staticmethod
    def _card(title, badge, badge_variant):
        card = ModernCard()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(14)
        title_row = QHBoxLayout()
        heading = QLabel(title)
        heading.setFont(theme.font_h2())
        heading.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 700;")
        title_row.addWidget(heading)
        title_row.addStretch(1)
        title_row.addWidget(StatusBadge(badge, badge_variant))
        layout.addLayout(title_row)
        return card, layout

    @staticmethod
    def _body(text):
        label = QLabel(text)
        label.setFont(theme.font_regular())
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; line-height: 1.5;")
        return label

    def _guide_card(self):
        card, layout = self._card("Using Edura", "QUICK GUIDE", "info")
        layout.addWidget(self._body(
            "<b>Students:</b> admissions, class rosters, attendance, and ID cards.<br>"
            "<b>Faculty & Staff:</b> staff records, attendance, course allocation, and payroll.<br>"
            "<b>Academics:</b> weekly timetable, quizzes, homework, syllabus, and results.<br>"
            "<b>Finance:</b> fee vouchers and payments, billing policy, payroll, and financial reports.<br>"
            "<b>System & Settings:</b> school profile, academic terms, finance settings, and help."
        ))
        return card

    def _backup_card(self):
        card, layout = self._card("School Data & Backups", "LOCAL DATABASE", "success")
        layout.addWidget(self._body(
            "Edura stores school records in the local <b>school.db</b> SQLite database. "
            "To create a backup, close Edura first, then copy <b>school.db</b> to a secure "
            "backup location. To restore, place the backup in the Edura project folder "
            "while the app is closed. Keep backups private and verify them periodically."
        ))
        return card

    def _developer_card(self):
        card, layout = self._card("Developer Information", "EDURA", "primary")
        rows = (
            ("Application", "Edura — Unified School Management System"),
            ("Developer", "Shahid Zahoor Khan"),
            ("Phone", "+923008307918"),
            ("Email", "shahikhan2022@gmail.com"),
            ("Technology", "Python · PySide6 · Qt · SQLite"),
        )
        for label, value in rows:
            layout.addWidget(self._detail_row(label, value))
        return card

    def _campus_contact_card(self):
        card, layout = self._card("Campus Technical Assistance", "SCHOOL CONTACT", "info")
        for key, label in (
            ("name", "School"),
            ("email", "Email"),
            ("phone", "Phone"),
            ("address", "Address"),
        ):
            row = self._detail_row(label, "Not set in IT Settings")
            layout.addWidget(row)
            self._contact_values[key] = row.value_label
        return card

    @staticmethod
    def _detail_row(label_text, value_text):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        label = QLabel(label_text)
        label.setMinimumWidth(100)
        label.setFont(theme.font_bold())
        label.setStyleSheet(f"color: {theme.TEXT_SECONDARY};")
        value = QLabel(value_text)
        value.setWordWrap(True)
        value.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        value.setStyleSheet(f"color: {theme.TEXT_PRIMARY};")
        layout.addWidget(label)
        layout.addWidget(value, 1)
        row.value_label = value
        return row

    def set_sub_view(self, _sub_route=""):
        self.refresh_data()

    def refresh_data(self):
        if not self._contact_values:
            return
        values = {
            "name": db.get_app_data("systemName", "EXCELLENCE SCHOOL SYSTEM"),
            "email": db.get_app_data("schoolEmail", ""),
            "phone": db.get_app_data("schoolPhone", ""),
            "address": db.get_app_data("schoolAddress", ""),
        }
        for key, value_label in self._contact_values.items():
            value = str(values.get(key) or "").strip()
            display = escape(value).replace("\r\n", "\n").replace("\n", "<br>")
            value_label.setText(display if value else "Not set in IT Settings")

"""
Reusable ID-card panel embedded in student and faculty 360° profiles.

The panel shows the official front/back card, current photo state, and allows
exporting or printing the single card without leaving the profile.
"""
import os
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget
)

import core.theme as theme
from core.widgets import ModernCard, StatusBadge
from modules.faculty_card_module import StaffCardPreview
from modules.faculty_card_render import (
    render_staff_cards_to_pdf, render_staff_cards_to_printer, staff_palette,
)
from modules.id_card_module import CardPreview
from modules.id_card_render import (
    is_landscape_class, load_branding, render_cards_to_pdf,
    render_cards_to_printer,
)

_DEPARTMENT_VARIANTS = {
    "teaching": "primary",
    "administration": "info",
    "security": "success",
    "support": "warning",
    "general": "neutral",
}


class ProfileIDCardPanel(QWidget):
    """Front/back card preview with single-card export actions."""

    def __init__(self, mode: str, parent=None):
        super().__init__(parent)
        if mode not in ("student", "staff"):
            raise ValueError("mode must be 'student' or 'staff'")
        self.mode = mode
        self.record = None
        self.side = "front"
        self.branding = load_branding()

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 14, 0, 0)
        root.setSpacing(16)

        card = ModernCard()
        body = QHBoxLayout(card)
        body.setContentsMargins(20, 18, 20, 18)
        body.setSpacing(24)

        left = QVBoxLayout()
        left.setSpacing(10)
        title = QLabel("Official Identity Card")
        title.setFont(theme.font_bold())
        title.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-size: 15px;")
        left.addWidget(title)
        subtitle = QLabel(
            "The current card generated from this student's institutional record."
            if mode == "student"
            else "The current card generated from this staff member's institutional record."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 12px; background: transparent;"
        )
        left.addWidget(subtitle)

        self.preview = CardPreview() if mode == "student" else StaffCardPreview()
        self.preview.setFixedHeight(430)
        left.addWidget(self.preview)
        left.addStretch()
        body.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(10)

        details_lbl = QLabel("CARD DETAILS")
        details_lbl.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-weight: 700; font-size: 10px;"
            " letter-spacing: 0.8px; background: transparent;"
        )
        right.addWidget(details_lbl)

        self.badge_format = StatusBadge("PORTRAIT", "primary")
        self.badge_kind = StatusBadge("CLASS —", "primary")
        self.badge_status = StatusBadge("ACTIVE", "success")
        self.badge_photo = StatusBadge("NO PHOTO", "neutral")
        badges = [self.badge_kind, self.badge_status, self.badge_photo]
        if mode == "student":
            badges.insert(0, self.badge_format)
        for badge in badges:
            badge_row = QHBoxLayout()
            badge_row.addWidget(badge)
            badge_row.addStretch()
            right.addLayout(badge_row)

        side_lbl = QLabel("CARD SIDE")
        side_lbl.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-weight: 700; font-size: 10px;"
            " letter-spacing: 0.8px; background: transparent; padding-top: 4px;"
        )
        right.addWidget(side_lbl)

        side_row = QHBoxLayout()
        side_row.setSpacing(8)
        self.btn_front = QPushButton("Front")
        self.btn_back = QPushButton("Back")
        for button in (self.btn_front, self.btn_back):
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(30)
            button.setMinimumWidth(64)
        self.btn_front.clicked.connect(lambda: self._set_side("front"))
        self.btn_back.clicked.connect(lambda: self._set_side("back"))
        side_row.addWidget(self.btn_front)
        side_row.addWidget(self.btn_back)
        side_row.addStretch()
        right.addLayout(side_row)

        self.btn_pdf = theme.create_secondary_button("Export Card PDF")
        self.btn_pdf.clicked.connect(self.export_pdf)
        right.addWidget(self.btn_pdf)
        self.btn_print = theme.create_primary_button("Print Card")
        self.btn_print.clicked.connect(self.print_card)
        right.addWidget(self.btn_print)

        hint = QLabel("Exports include both the front and back of the card.")
        hint.setWordWrap(True)
        hint.setFont(theme.font_small())
        hint.setStyleSheet(
            f"color: {theme.TEXT_TERTIARY}; font-size: 10.5px; background: transparent;"
        )
        right.addWidget(hint)
        right.addStretch()

        right_wrap = QWidget()
        right_wrap.setLayout(right)
        right_wrap.setFixedWidth(270)
        body.addWidget(right_wrap)

        root.addWidget(card)
        self._style_toggle(self.btn_front, True)
        self._style_toggle(self.btn_back, False)
        self._update_actions()

    # --------------------------------------------------------------- State

    def set_record(self, record, branding=None):
        self.record = record
        self.branding = branding or load_branding()
        self.side = "front"
        self.btn_front.setChecked(True)
        self.btn_back.setChecked(False)
        self._style_toggle(self.btn_front, True)
        self._style_toggle(self.btn_back, False)
        self._sync_preview()
        self._update_badges()
        self._update_actions()

    def refresh_branding(self):
        self.branding = load_branding()
        self._sync_preview()

    def _style_toggle(self, button: QPushButton, active: bool):
        if active:
            bg, fg, border = theme.PRIMARY, "#FFFFFF", theme.PRIMARY
        else:
            bg, fg, border = theme.SURFACE, theme.TEXT_SECONDARY, theme.BORDER_COLOR
        button.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {border};
                border-radius: 7px;
                padding: 0 13px;
                font-size: 11.5px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                border-color: {theme.PRIMARY};
                color: {fg if active else theme.PRIMARY};
            }}
        """)

    def _set_side(self, side: str):
        self.side = side
        self.btn_front.setChecked(side == "front")
        self.btn_back.setChecked(side == "back")
        self._style_toggle(self.btn_front, side == "front")
        self._style_toggle(self.btn_back, side == "back")
        self._sync_preview()

    def _sync_preview(self):
        if self.mode == "student":
            landscape = (
                is_landscape_class(self.record.class_name)
                if self.record is not None else True
            )
            self.preview.set_state(
                self.record, self.branding, self.side, landscape
            )
        else:
            self.preview.set_state(self.record, self.branding, self.side)
        if self.mode == "student":
            self.badge_format.setVisible(self.record is not None)
        self.badge_kind.setVisible(self.record is not None)
        self.badge_status.setVisible(self.record is not None)
        self.badge_photo.setVisible(self.record is not None)

    def _update_badges(self):
        record = self.record
        if record is None:
            return

        if self.mode == "student":
            landscape = is_landscape_class(record.class_name)
            self.badge_format.setText("LANDSCAPE" if landscape else "PORTRAIT")
            self.badge_format.set_variant("info" if landscape else "primary")
            self.badge_kind.setText(f"CLASS {record.class_name}")
            self.badge_kind.set_variant("primary")
            status = (record.status or "ENROLLED").upper()
            self.badge_status.setText(status)
            self.badge_status.set_variant(
                "success" if status == "ENROLLED"
                else ("warning" if status == "TRANSFERRED" else "neutral")
            )
        else:
            palette = staff_palette(record.staff_type, record.designation)
            self.badge_kind.setText(palette.label.upper())
            self.badge_kind.set_variant(
                _DEPARTMENT_VARIANTS.get(palette.key, "neutral")
            )
            status = (record.status or "ACTIVE").upper()
            self.badge_status.setText(status)
            self.badge_status.set_variant(
                "success" if status == "ACTIVE"
                else ("warning" if status in ("ON LEAVE", "LEAVE") else "neutral")
            )

        has_photo = bool(record.photo_path and os.path.isfile(record.photo_path))
        self.badge_photo.setText("PHOTO ON FILE" if has_photo else "NO PHOTO")
        self.badge_photo.set_variant("success" if has_photo else "neutral")

    def _update_actions(self):
        has_record = self.record is not None
        self.btn_pdf.setEnabled(has_record)
        self.btn_print.setEnabled(has_record)

    # ------------------------------------------------------------- Exports

    def export_pdf(self):
        if self.record is None:
            return
        if self.mode == "student":
            stem = f"Student_ID_Card_{self.record.admission_no}"
        else:
            stem = f"Faculty_ID_Card_{self.record.staff_id}"
        default_name = f"{stem}_{date.today().strftime('%Y%m%d')}.pdf"
        start_dir = os.path.join(os.path.expanduser("~"), default_name)
        path, _ = QFileDialog.getSaveFileName(
            self, "Export ID Card", start_dir, "PDF Files (*.pdf)"
        )
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"

        try:
            if self.mode == "student":
                pages = render_cards_to_pdf(path, [self.record], self.branding)
            else:
                pages = render_staff_cards_to_pdf(path, [self.record], self.branding)
        except Exception as exc:
            QMessageBox.critical(
                self, "PDF Export Failed", f"The card could not be created:\n{exc}"
            )
            return

        QMessageBox.information(
            self,
            "Export Complete",
            f"Exported the front and back card ({pages:,} pages) to:\n\n{path}",
        )

    def print_card(self):
        if self.record is None:
            return

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageOrientation(QPageLayout.Orientation.Portrait)
        printer.setFullPage(True)
        printer.setResolution(600)
        try:
            printer.setDocName(
                "Student ID Card" if self.mode == "student" else "Faculty ID Card"
            )
        except Exception:
            pass

        dialog = QPrintDialog(printer, self)
        dialog.setWindowTitle("Print ID Card")
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        # Keep our own sheet margins even if the dialog changed the page setup.
        printer.setFullPage(True)
        try:
            if self.mode == "student":
                render_cards_to_printer(printer, [self.record], self.branding)
            else:
                render_staff_cards_to_printer(printer, [self.record], self.branding)
        except Exception as exc:
            QMessageBox.critical(
                self, "Print Failed", f"The card could not be printed:\n{exc}"
            )

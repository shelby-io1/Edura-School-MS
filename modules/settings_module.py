"""
Settings & IT Support Module for School Management System.
Features unified Save Settings action ensuring changes are only saved and applied on explicit confirmation.
"""
import os
import shutil
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
    QFileDialog, QFormLayout, QScrollArea, QCheckBox, QDoubleSpinBox, QDialog,
    QSpinBox, QCalendarWidget, QTextEdit, QFrame, QRadioButton, QButtonGroup,
)
from PySide6.QtGui import QPixmap, QColor, QPalette, QTextCharFormat
from PySide6.QtCore import Qt, Signal, QDate
from datetime import date
import uuid
import re
import core.theme as theme
import core.database as db
from core.widgets import ModernCard, PageHeader, FormSectionHeader
from modules.logo_crop_dialog import LogoCropDialog

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSET_FOLDERS = {
    "stamp": PROJECT_ROOT / "assets" / "stamps",
    "signature": PROJECT_ROOT / "assets" / "signatures",
}
IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


class InstitutionAssetEditor(QWidget):
    """Manage multiple official stamps or signatures and choose the default.

    Images stay pending until Save Settings is clicked; the settings view then
    copies them into the managed asset folders and stores the library in the DB.
    """

    def __init__(self, kind: str, title: str, description: str,
                 thumbnail_size=(56, 56), parent=None):
        super().__init__(parent)
        if kind not in ("stamp", "signature"):
            raise ValueError("kind must be 'stamp' or 'signature'")
        self.kind = kind
        self.thumbnail_size = thumbnail_size
        self._items = []
        self._default_id = ""
        self._button_group = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(10)
        title_lbl = QLabel(title)
        title_lbl.setFont(theme.font_bold())
        title_lbl.setStyleSheet(
            f"color: {theme.TEXT_PRIMARY}; font-size: 13px; background: transparent;"
        )
        header.addWidget(title_lbl)
        header.addStretch()
        self.btn_add = theme.create_outline_button(f"+ Add {kind.title()}s")
        self.btn_add.setFixedHeight(34)
        self.btn_add.clicked.connect(self.add_files)
        header.addWidget(self.btn_add)
        root.addLayout(header)

        description_lbl = QLabel(description)
        description_lbl.setWordWrap(True)
        description_lbl.setFont(theme.font_small())
        description_lbl.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 11.5px; background: transparent;"
        )
        root.addWidget(description_lbl)

        self.rows_container = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(8)
        root.addWidget(self.rows_container)

        self.status_lbl = QLabel("")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet(
            f"color: {theme.TEXT_TERTIARY}; font-size: 11px; background: transparent;"
        )
        root.addWidget(self.status_lbl)
        self._rebuild_rows()

    # ------------------------------------------------------------ Public API

    def set_items(self, items, default_id: str = ""):
        self._items = [
            {
                "id": str(item.get("id") or uuid.uuid4().hex),
                "name": str(item.get("name") or "Untitled"),
                "path": str(item.get("path") or ""),
                "source": "",
            }
            for item in (items or [])
            if item.get("path")
        ]
        self._default_id = str(default_id or "")
        if not any(item["id"] == self._default_id for item in self._items):
            self._default_id = self._items[0]["id"] if self._items else ""
        self.status_lbl.setText("")
        self._rebuild_rows()

    def asset_items(self):
        return list(self._items)

    def default_id(self) -> str:
        return self._default_id

    def add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, f"Select {self.kind.title()} Image", "", IMAGE_FILTER
        )
        if not paths:
            return
        added, skipped = 0, 0
        for path in paths:
            if QPixmap(path).isNull():
                skipped += 1
                continue
            self._items.append({
                "id": uuid.uuid4().hex,
                "name": Path(path).stem.replace("_", " ").strip() or "Untitled",
                "path": "",
                "source": path,
            })
            added += 1
        if added and not self._default_id:
            self._default_id = self._items[0]["id"]
        self._rebuild_rows()
        if skipped:
            self.status_lbl.setText(
                f"{skipped} file(s) could not be read and were skipped. Use PNG, JPG, BMP, or WEBP."
            )
            self.status_lbl.setStyleSheet(
                f"color: {theme.DANGER}; font-size: 11px; background: transparent;"
            )
        elif added:
            self.status_lbl.setText(
                f"Added {added} {self.kind}(s). Save Settings to apply."
            )
            self.status_lbl.setStyleSheet(
                f"color: {theme.TEXT_TERTIARY}; font-size: 11px; background: transparent;"
            )

    # -------------------------------------------------------------- Internal

    def _rebuild_rows(self):
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self._button_group = QButtonGroup(self)
        self._button_group.setExclusive(True)

        if not self._items:
            empty = QLabel(
                f"No {self.kind}s uploaded yet. Add the images the school uses on official documents."
            )
            empty.setWordWrap(True)
            empty.setStyleSheet(
                f"color: {theme.TEXT_TERTIARY}; font-size: 11.5px; background: transparent; "
                f"border: 1px dashed {theme.BORDER_COLOR}; border-radius: 8px; padding: 14px;"
            )
            self.rows_layout.addWidget(empty)
            return

        for entry in self._items:
            self.rows_layout.addWidget(self._build_row(entry))

    def _build_row(self, entry) -> QWidget:
        row = QFrame()
        row.setStyleSheet(
            f"QFrame {{ background-color: {theme.SURFACE_MUTED}; "
            f"border: 1px solid {theme.BORDER_COLOR}; border-radius: 9px; }}"
        )
        layout = QHBoxLayout(row)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        thumb = QLabel()
        thumb.setFixedSize(*self.thumbnail_size)
        thumb.setAlignment(Qt.AlignCenter)
        thumb.setStyleSheet(
            f"background-color: white; border: 1px solid {theme.BORDER_COLOR}; "
            f"border-radius: 6px;"
        )
        image_path = entry.get("source") or entry.get("path") or ""
        pixmap = QPixmap(image_path) if image_path else QPixmap()
        if not pixmap.isNull():
            thumb.setPixmap(pixmap.scaled(
                self.thumbnail_size[0] - 6, self.thumbnail_size[1] - 6,
                Qt.KeepAspectRatio, Qt.SmoothTransformation,
            ))
        else:
            thumb.setText("?")
            thumb.setStyleSheet(
                f"color: {theme.DANGER}; background-color: white; "
                f"border: 1px solid {theme.DANGER}; border-radius: 6px;"
            )
        layout.addWidget(thumb)

        name_edit = QLineEdit(entry["name"])
        name_edit.setPlaceholderText(f"e.g. Principal {self.kind.title()}")
        name_edit.setFixedHeight(34)

        def update_name(text, asset_id=entry["id"]):
            for item in self._items:
                if item["id"] == asset_id:
                    item["name"] = text
                    break

        name_edit.textChanged.connect(update_name)
        layout.addWidget(name_edit, 1)

        radio = QRadioButton("Default")
        radio.setStyleSheet(f"QRadioButton {{ color: {theme.TEXT_SECONDARY}; font-size: 11.5px; }}")
        radio.blockSignals(True)
        radio.setChecked(entry["id"] == self._default_id)
        radio.blockSignals(False)
        radio.toggled.connect(
            lambda checked, asset_id=entry["id"]: self._set_default(asset_id, checked)
        )
        self._button_group.addButton(radio)
        layout.addWidget(radio)

        remove = theme.create_ghost_button("Remove")
        remove.setFixedHeight(34)
        remove.clicked.connect(
            lambda _checked=False, asset_id=entry["id"]: self._remove_item(asset_id)
        )
        layout.addWidget(remove)
        return row

    def _set_default(self, asset_id: str, checked: bool):
        if checked:
            self._default_id = asset_id

    def _remove_item(self, asset_id: str):
        self._items = [item for item in self._items if item["id"] != asset_id]
        if self._default_id == asset_id:
            self._default_id = self._items[0]["id"] if self._items else ""
        self._rebuild_rows()
        self.status_lbl.setText("Removed. Save Settings to apply the change.")
        self.status_lbl.setStyleSheet(
            f"color: {theme.TEXT_TERTIARY}; font-size: 11px; background: transparent;"
        )



class OptionalTermDateField(QWidget):
    """Date picker that stays empty until the admin explicitly chooses a day."""

    def __init__(self, value="", parent=None):
        super().__init__(parent)
        self._value = ""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.display = QLineEdit()
        self.display.setReadOnly(True)
        self.display.setPlaceholderText("Select date")
        self.display.setFixedHeight(36)
        layout.addWidget(self.display, 1)
        self.choose_button = theme.create_outline_button("Choose")
        self.choose_button.setFixedWidth(96)
        self.choose_button.setFixedHeight(36)
        # The theme's default vertical padding exceeds this compact control's
        # height; reduce it so the rounded border is drawn completely.
        self.choose_button.setStyleSheet(
            self.choose_button.styleSheet() + " QPushButton { padding: 4px 12px; }"
        )
        self.choose_button.clicked.connect(self._choose_date)
        layout.addWidget(self.choose_button)
        self.set_date(value)

    def set_date(self, value):
        parsed = QDate.fromString(str(value or ""), "yyyy-MM-dd")
        self._value = parsed.toString("yyyy-MM-dd") if parsed.isValid() else ""
        self.display.setText(parsed.toString("dd MMM yyyy") if parsed.isValid() else "")

    def date_value(self):
        return self._value

    def _choose_date(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Choose Term Date")
        dialog.setModal(True)
        dialog.setMinimumWidth(440)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 20, 20, 18)
        layout.setSpacing(10)
        heading = QLabel("Choose Term Date")
        heading.setFont(theme.font_h2())
        heading.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 700;")
        layout.addWidget(heading)
        calendar = QCalendarWidget()
        calendar.setGridVisible(True)
        calendar.setStyleSheet(
            f"QCalendarWidget QTableView::item:selected {{ "
            f"background-color: {theme.PRIMARY}; color: white; "
            f"border: 2px solid {theme.PRIMARY_DARK}; border-radius: 7px; }}"
        )
        calendar_palette = calendar.palette()
        calendar_palette.setColor(QPalette.Highlight, QColor(theme.PRIMARY))
        calendar_palette.setColor(QPalette.HighlightedText, QColor("white"))
        calendar.setPalette(calendar_palette)
        current = QDate.fromString(self._value, "yyyy-MM-dd")
        calendar.setSelectedDate(current if current.isValid() else QDate.currentDate())
        has_explicit_date = bool(current.isValid())
        marked_date = current if current.isValid() else QDate()

        def mark_calendar_date(day):
            nonlocal marked_date
            if marked_date.isValid():
                calendar.setDateTextFormat(marked_date, QTextCharFormat())
            marked_date = day
            marked_format = QTextCharFormat()
            marked_format.setBackground(QColor(theme.PRIMARY))
            marked_format.setForeground(QColor("white"))
            marked_format.setFontWeight(700)
            calendar.setDateTextFormat(day, marked_format)

        if has_explicit_date:
            mark_calendar_date(current)
        selected_date = QLabel()
        selected_date.setMinimumHeight(38)
        selected_date.setAlignment(Qt.AlignCenter)
        selected_date.setStyleSheet(
            f"color: {theme.PRIMARY_DARK}; background: {theme.PRIMARY_LIGHT}; "
            f"border: 1px solid {theme.BORDER_COLOR}; border-radius: 8px; font-weight: 600;"
        )

        def show_selected_date(day):
            if has_explicit_date:
                selected_date.setText(f"Selected date: {day.toString('dddd, dd MMMM yyyy')}")
            else:
                selected_date.setText("Click a day to select a date")

        show_selected_date(calendar.selectedDate())
        def choose_day(day):
            nonlocal has_explicit_date
            has_explicit_date = True
            mark_calendar_date(day)
            show_selected_date(day)
            select.setEnabled(True)

        calendar.clicked.connect(choose_day)
        layout.addWidget(selected_date)
        layout.addWidget(calendar)
        buttons = QHBoxLayout()
        clear = theme.create_ghost_button("Clear date")
        clear.clicked.connect(lambda: (self.set_date(""), dialog.reject()))
        buttons.addWidget(clear)
        buttons.addStretch()
        cancel = theme.create_outline_button("Cancel")
        cancel.clicked.connect(dialog.reject)
        buttons.addWidget(cancel)
        select = theme.create_primary_button("Use Selected Date")
        select.setEnabled(has_explicit_date)
        select.clicked.connect(dialog.accept)
        buttons.addWidget(select)
        layout.addLayout(buttons)
        if dialog.exec() == QDialog.Accepted:
            self.set_date(calendar.selectedDate().toString("yyyy-MM-dd"))


class SettingsView(QWidget):
    settings_updated = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        self.load_settings()

    def init_ui(self):
        theme.apply_page_background(self)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = QWidget()
        lay = QVBoxLayout(container)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(20)

        header = PageHeader(
            "IT Support & System Configuration",
            "Manage the school profile, academic calendar, finance settings, and administrator access"
        )
        lay.addWidget(header)

        # 1. Admin Security Card
        sec_card = ModernCard()
        sec_lay = QVBoxLayout(sec_card)
        sec_lay.setContentsMargins(28, 24, 28, 24)
        sec_lay.setSpacing(16)

        sec_lay.addWidget(FormSectionHeader(
            "Security & Access", "🔐",
            "Update master administrative username and password for singular authority login"
        ))

        form_sec = QFormLayout()
        form_sec.setSpacing(14)

        self.admin_user_input = QLineEdit()
        self.admin_user_input.setFixedHeight(38)
        self.admin_user_input.setPlaceholderText("Master Administrator Username")
        form_sec.addRow("Admin Username*:", self.admin_user_input)

        self.admin_pass_input = QLineEdit()
        self.admin_pass_input.setEchoMode(QLineEdit.Password)
        self.admin_pass_input.setFixedHeight(38)
        self.admin_pass_input.setPlaceholderText("Enter new secure password")
        form_sec.addRow("New Password*:", self.admin_pass_input)

        self.admin_confirm_input = QLineEdit()
        self.admin_confirm_input.setEchoMode(QLineEdit.Password)
        self.admin_confirm_input.setFixedHeight(38)
        self.admin_confirm_input.setPlaceholderText("Re-type password to confirm")
        form_sec.addRow("Confirm Password*:", self.admin_confirm_input)

        sec_lay.addLayout(form_sec)
        lay.addWidget(sec_card)

        # 2. Institutional Branding Card
        ident_card = ModernCard()
        ident_lay = QVBoxLayout(ident_card)
        ident_lay.setContentsMargins(28, 24, 28, 24)
        ident_lay.setSpacing(16)

        ident_lay.addWidget(FormSectionHeader(
            "School Profile & Contact Details", "🏫",
            "School name, contact information, and portal branding"
        ))

        form_ident = QFormLayout()
        form_ident.setSpacing(14)

        self.school_name_input = QLineEdit()
        self.school_name_input.setFixedHeight(38)
        self.school_name_input.setPlaceholderText("e.g. EXCELLENCE SCHOOL SYSTEM")
        form_ident.addRow("School Name*:", self.school_name_input)

        self.school_principal_input = QLineEdit()
        self.school_principal_input.setFixedHeight(38)
        self.school_principal_input.setPlaceholderText("Principal's full name")
        form_ident.addRow("School Principal:", self.school_principal_input)

        self.school_email_input = QLineEdit()
        self.school_email_input.setFixedHeight(38)
        self.school_email_input.setPlaceholderText("e.g. info@school.edu.pk")
        form_ident.addRow("School Email:", self.school_email_input)

        self.school_phone_input = QLineEdit()
        self.school_phone_input.setFixedHeight(38)
        self.school_phone_input.setPlaceholderText("e.g. +92 300 1234567")
        form_ident.addRow("School Phone:", self.school_phone_input)

        self.school_address_input = QTextEdit()
        self.school_address_input.setFixedHeight(70)
        self.school_address_input.setPlaceholderText("Street, city, and postal address")
        form_ident.addRow("School Address:", self.school_address_input)


        logo_box = QHBoxLayout()
        logo_box.setSpacing(10)
        self.logo_preview = QLabel("No logo")
        self.logo_preview.setFixedSize(72, 72)
        self.logo_preview.setAlignment(Qt.AlignCenter)
        self.logo_preview.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; background: {theme.SURFACE_MUTED}; "
            f"border: 1px solid {theme.BORDER_COLOR}; border-radius: 36px;"
        )
        logo_box.addWidget(self.logo_preview)
        self.logo_path_input = QLineEdit()
        self.logo_path_input.setPlaceholderText("Choose and crop a logo image")
        self.logo_path_input.setReadOnly(True)
        self.logo_path_input.setFixedHeight(38)
        btn_browse = theme.create_outline_button("Browse...")
        btn_browse.setFixedHeight(38)
        btn_browse.clicked.connect(self.browse_logo)
        logo_box.addWidget(self.logo_path_input)
        logo_box.addWidget(btn_browse)
        form_ident.addRow("School Logo Image:", logo_box)

        ident_lay.addLayout(form_ident)
        lay.addWidget(ident_card)

        lay.addWidget(FormSectionHeader(
            "Official Stamps & Signatures", "\U0001f58b\ufe0f",
            "Upload the school's own stamp and signature images once; official documents fetch the selected defaults automatically"
        ))
        self._build_asset_settings(lay)

        lay.addWidget(FormSectionHeader(
            "Academic Settings", "\U0001f393",
            "Academic year progression rules, term names, and date ranges"
        ))

        # 3. Academic Progression Policy Card (Approach C)
        policy_card = ModernCard()
        pol_lay = QVBoxLayout(policy_card)
        pol_lay.setContentsMargins(28, 24, 28, 24)
        pol_lay.setSpacing(16)

        pol_lay.addWidget(FormSectionHeader(
            "Academic Progression & Auto-Promotion Policy (Approach C)", "🎓",
            "Autonomous student grade advancement, passing percentage thresholds, and session rollover rules"
        ))

        form_pol = QFormLayout()
        form_pol.setSpacing(14)

        self.auto_promo_check = QCheckBox("Enable Autonomous Year-End Progression upon Final Exam Submission")
        self.auto_promo_check.setFont(theme.font_bold())
        self.auto_promo_check.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-size: 13px;")
        form_pol.addRow("Progression Automation:", self.auto_promo_check)

        self.min_passing_spin = QDoubleSpinBox()
        self.min_passing_spin.setRange(33.0, 90.0)
        self.min_passing_spin.setSingleStep(1.0)
        self.min_passing_spin.setSuffix("% Cumulative")
        self.min_passing_spin.setFixedHeight(38)
        form_pol.addRow("Overall Passing Benchmark*:", self.min_passing_spin)

        self.min_subject_spin = QDoubleSpinBox()
        self.min_subject_spin.setRange(25.0, 75.0)
        self.min_subject_spin.setSingleStep(1.0)
        self.min_subject_spin.setSuffix("% Minimum per Subject")
        self.min_subject_spin.setFixedHeight(38)
        form_pol.addRow("Subject Passing Minimum*:", self.min_subject_spin)

        self.auto_alumni_check = QCheckBox("Automatically transition passing Class 10 graduates to ALUMNI status")
        self.auto_alumni_check.setFont(theme.font_regular())
        self.auto_alumni_check.setStyleSheet(f"color: {theme.TEXT_PRIMARY};")
        form_pol.addRow("Senior Graduation:", self.auto_alumni_check)

        self.academic_session_input = QLineEdit()
        self.academic_session_input.setFixedHeight(38)
        self.academic_session_input.setPlaceholderText("e.g. 2025-2026")
        form_pol.addRow("Academic Session Period*:", self.academic_session_input)

        pol_lay.addLayout(form_pol)
        lay.addWidget(policy_card)

        # 4. Academic term calendar used by the curriculum tracker.
        self._build_term_settings(lay)

        lay.addWidget(FormSectionHeader(
            "Finance & Billing", "\U0001f4b3",
            "Currency, standard fee rates, monthly due date, and payment details"
        ))
        self._build_finance_settings(lay)

        # 5. Form Action Footer Card (Single Authoritative Save)
        action_card = ModernCard()
        act_lay = QHBoxLayout(action_card)
        act_lay.setContentsMargins(24, 18, 24, 18)
        act_lay.setSpacing(14)

        self.btn_save = theme.create_primary_button("💾 Save Settings")
        self.btn_save.setFixedHeight(40)
        self.btn_save.setMinimumWidth(160)
        self.btn_save.clicked.connect(self.save_all_settings)
        act_lay.addWidget(self.btn_save)

        self.btn_reset = theme.create_outline_button("↺ Discard Changes")
        self.btn_reset.setFixedHeight(40)
        self.btn_reset.clicked.connect(self.load_settings)
        act_lay.addWidget(self.btn_reset)

        act_lay.addStretch()

        self.status_feedback_lbl = QLabel("")
        self.status_feedback_lbl.setFont(theme.font_small())
        self.status_feedback_lbl.setStyleSheet(f"color: {theme.TEXT_SECONDARY};")
        act_lay.addWidget(self.status_feedback_lbl)

        lay.addWidget(action_card)
        lay.addStretch()

        scroll.setWidget(container)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)

    def _build_asset_settings(self, parent_layout):
        card = ModernCard()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 24, 28, 24)
        card_layout.setSpacing(16)

        self.stamp_editor = InstitutionAssetEditor(
            "stamp", "School Stamps",
            "Upload one or more official school stamps. The item marked Default is used "
            "automatically on ID cards and report cards. Transparent PNG images work best.",
            thumbnail_size=(58, 58),
        )
        card_layout.addWidget(self.stamp_editor)

        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setFrameShadow(QFrame.Plain)
        divider.setStyleSheet(
            f"background-color: {theme.BORDER_COLOR}; max-height: 1px; border: none;"
        )
        card_layout.addWidget(divider)

        self.signature_editor = InstitutionAssetEditor(
            "signature", "Authorized Signatures",
            "Upload the signatures authorized to sign school documents (for example the "
            "Principal). The item marked Default is used automatically wherever a signature is required.",
            thumbnail_size=(104, 46),
        )
        card_layout.addWidget(self.signature_editor)

        hint = QLabel(
            "Only the default stamp and default signature are applied to documents. "
            "You can keep several on file and switch the default at any time."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(
            f"color: {theme.TEXT_TERTIARY}; font-size: 11px; background: transparent;"
        )
        card_layout.addWidget(hint)
        parent_layout.addWidget(card)

    def _build_finance_settings(self, parent_layout):
        card = ModernCard()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 24, 28, 24)
        card_layout.setSpacing(14)
        card_layout.addWidget(FormSectionHeader(
            "Finance Configuration", "\U0001f4b3",
            "These rates are used when issuing monthly student fee vouchers"
        ))

        form = QFormLayout()
        form.setSpacing(12)
        self.currency_combo = QComboBox()
        self.currency_combo.addItems(["PKR (Rs.)", "USD ($)"])
        self.currency_combo.setFixedHeight(38)
        form.addRow("Currency Standard:", self.currency_combo)

        self.fee_tuition_spin = QDoubleSpinBox()
        self.fee_tuition_spin.setRange(0, 100000)
        self.fee_tuition_spin.setFixedHeight(38)
        form.addRow("Standard Tuition Fee:", self.fee_tuition_spin)

        self.fee_itlab_spin = QDoubleSpinBox()
        self.fee_itlab_spin.setRange(0, 50000)
        self.fee_itlab_spin.setFixedHeight(38)
        form.addRow("IT & Computer Lab Fee:", self.fee_itlab_spin)

        self.fee_sports_spin = QDoubleSpinBox()
        self.fee_sports_spin.setRange(0, 50000)
        self.fee_sports_spin.setFixedHeight(38)
        form.addRow("Sports & Extra-Curricular:", self.fee_sports_spin)

        self.fee_utilities_spin = QDoubleSpinBox()
        self.fee_utilities_spin.setRange(0, 50000)
        self.fee_utilities_spin.setFixedHeight(38)
        form.addRow("Campus Maintenance & Utilities:", self.fee_utilities_spin)

        self.fee_late_spin = QDoubleSpinBox()
        self.fee_late_spin.setRange(0, 10000)
        self.fee_late_spin.setFixedHeight(38)
        form.addRow("Late Fee Fine:", self.fee_late_spin)

        self.fee_due_day_spin = QSpinBox()
        self.fee_due_day_spin.setRange(1, 28)
        self.fee_due_day_spin.setFixedHeight(38)
        form.addRow("Monthly Due Day:", self.fee_due_day_spin)

        self.fee_bank_input = QLineEdit()
        self.fee_bank_input.setFixedHeight(38)
        self.fee_bank_input.setPlaceholderText("Bank and account details for fee slips")
        form.addRow("Bank & Account Information:", self.fee_bank_input)
        card_layout.addLayout(form)
        self.currency_combo.currentIndexChanged.connect(self._update_finance_currency_prefixes)
        self._update_finance_currency_prefixes()
        parent_layout.addWidget(card)

    def _update_finance_currency_prefixes(self, *_args):
        prefix = "$ " if "USD" in self.currency_combo.currentText() else "PKR "
        for spin in (
            self.fee_tuition_spin, self.fee_itlab_spin, self.fee_sports_spin,
            self.fee_utilities_spin, self.fee_late_spin,
        ):
            spin.setPrefix(prefix)

    def _build_term_settings(self, parent_layout):
        card = ModernCard()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 24, 28, 24)
        card_layout.setSpacing(14)
        card_layout.addWidget(FormSectionHeader(
            "Academic Terms", "\U0001f4c5",
            "Set the terms and dates used to organize the real class syllabi"
        ))

        count_row = QHBoxLayout()
        count_row.addWidget(QLabel("Number of terms:"))
        self.term_count_spin = QSpinBox()
        self.term_count_spin.setRange(1, 12)
        self.term_count_spin.setValue(3)
        self.term_count_spin.setFixedHeight(36)
        count_row.addWidget(self.term_count_spin)
        count_row.addStretch()
        self.terms_session_label = QLabel("")
        self.terms_session_label.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-weight: 600;")
        count_row.addWidget(self.terms_session_label)
        card_layout.addLayout(count_row)

        headings = QHBoxLayout()
        headings.addWidget(QLabel("Term name"), 3)
        headings.addWidget(QLabel("Starts"), 2)
        headings.addWidget(QLabel("Ends"), 2)
        card_layout.addLayout(headings)

        self.term_rows_layout = QVBoxLayout()
        self.term_rows_layout.setSpacing(8)
        card_layout.addLayout(self.term_rows_layout)
        self._term_editors = []
        self._loaded_term_session = ""
        self.term_count_spin.valueChanged.connect(self._rebuild_term_rows)
        self.academic_session_input.editingFinished.connect(self._load_terms_for_session)

        footer = QHBoxLayout()
        self.term_status = QLabel("")
        self.term_status.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 11px;")
        footer.addWidget(self.term_status, 1)
        save_terms = theme.create_outline_button("Save Terms")
        save_terms.clicked.connect(self.save_academic_terms)
        footer.addWidget(save_terms)
        card_layout.addLayout(footer)
        parent_layout.addWidget(card)
        self._rebuild_term_rows()

    def _read_term_rows(self):
        rows = []
        for term_id, name_edit, start_edit, end_edit in self._term_editors:
            rows.append({
                "id": term_id,
                "name": name_edit.text().strip(),
                "start_date": start_edit.date_value(),
                "end_date": end_edit.date_value(),
            })
        return rows

    def _rebuild_term_rows(self, count=None):
        previous = self._read_term_rows() if self._term_editors else []
        count = int(count if count is not None else self.term_count_spin.value())
        while self.term_rows_layout.count():
            item = self.term_rows_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        self._term_editors = []
        for index in range(count):
            row = previous[index] if index < len(previous) else {
                "id": uuid.uuid4().hex,
                "name": f"Term {index + 1}",
                "start_date": "",
                "end_date": "",
            }
            row_widget = QWidget()
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(10)
            name_edit = QLineEdit(row.get("name", ""))
            name_edit.setPlaceholderText(f"Term {index + 1}")
            name_edit.setFixedHeight(36)
            row_layout.addWidget(name_edit, 3)
            date_edits = []
            for key in ("start_date", "end_date"):
                date_edit = OptionalTermDateField(row.get(key, ""))
                row_layout.addWidget(date_edit, 2)
                date_edits.append(date_edit)
            self.term_rows_layout.addWidget(row_widget)
            self._term_editors.append((row.get("id") or uuid.uuid4().hex, name_edit, *date_edits))

    def _load_terms_for_session(self):
        session = self.academic_session_input.text().strip()
        if not session or session == self._loaded_term_session:
            return
        self._load_term_rows(session)

    def _load_term_rows(self, session):
        terms = db.get_academic_terms(session)
        if not terms:
            terms = [
                {"id": uuid.uuid4().hex, "name": f"Term {i + 1}", "start_date": "", "end_date": ""}
                for i in range(3)
            ]
        self.term_count_spin.blockSignals(True)
        self.term_count_spin.setValue(len(terms))
        self.term_count_spin.blockSignals(False)
        self._loaded_term_session = session
        self.terms_session_label.setText(f"Terms for {session}")
        self._term_editors = []
        self._rebuild_term_rows()
        restored_editors = []
        for editor, term in zip(self._term_editors, terms):
            _term_id, name_edit, start_edit, end_edit = editor
            name_edit.setText(str(term.get("name", "")))
            for widget, key in ((start_edit, "start_date"), (end_edit, "end_date")):
                widget.set_date(str(term.get(key, "")))
            restored_editors.append((term.get("id") or uuid.uuid4().hex, name_edit, start_edit, end_edit))
        self._term_editors = restored_editors
        self.term_status.setText(f"Terms for {session} loaded. Set dates, then save.")

    def save_academic_terms(self):
        session = self.academic_session_input.text().strip()
        if not session:
            self.term_status.setText("Enter the academic session before saving terms.")
            self.term_status.setStyleSheet(f"color: {theme.DANGER}; font-size: 11px;")
            return
        terms = self._read_term_rows()
        previous_end = None
        for index, term in enumerate(terms, start=1):
            if not term["name"] or not term["start_date"] or not term["end_date"]:
                self.term_status.setText(f"Enter a name, start date and end date for Term {index}.")
                self.term_status.setStyleSheet(f"color: {theme.DANGER}; font-size: 11px;")
                return
            start = date.fromisoformat(term["start_date"])
            end = date.fromisoformat(term["end_date"])
            if end < start or (previous_end and start <= previous_end):
                self.term_status.setText("Term dates must be ordered and must not overlap.")
                self.term_status.setStyleSheet(f"color: {theme.DANGER}; font-size: 11px;")
                return
            previous_end = end
        start_year = date.fromisoformat(terms[0]["start_date"]).year
        session_range = re.fullmatch(r"(\d{4})[-/](\d{4})", session)
        if session_range and int(session_range.group(1)) != start_year:
            session = f"{start_year}-{start_year + 1}"
            self.academic_session_input.setText(session)
        db.save_academic_terms(session, terms)
        policy = db.get_progression_policy()
        policy["academic_session"] = session
        db.save_progression_policy(policy)
        self._loaded_term_session = session
        self.terms_session_label.setText(f"Terms for {session}")
        self.term_status.setText(f"{len(terms)} terms saved for academic year {session}.")
        self.term_status.setStyleSheet(f"color: {theme.SECONDARY_DARK}; font-size: 11px; font-weight: 700;")

    def load_settings(self):
        """Loads all settings from database into form inputs."""
        cur_user, cur_pass = db.get_master_admin_credentials()
        self.admin_user_input.setText(cur_user or "")
        self.admin_pass_input.setText(cur_pass or "")
        self.admin_confirm_input.setText(cur_pass or "")

        curr_name = db.get_app_data("systemName", "EXCELLENCE SCHOOL SYSTEM")
        self.school_name_input.setText(curr_name)
        self.school_principal_input.setText(db.get_app_data("schoolPrincipal", "") or "")
        self.school_email_input.setText(db.get_app_data("schoolEmail", "") or "")
        self.school_phone_input.setText(db.get_app_data("schoolPhone", "") or "")
        self.school_address_input.setPlainText(db.get_app_data("schoolAddress", "") or "")

        curr_curr = db.get_app_data("currencyName", "PKR")
        idx = self.currency_combo.findText("PKR (Rs.)" if curr_curr == "PKR" else "USD ($)")
        if idx >= 0:
            self.currency_combo.setCurrentIndex(idx)

        self.fee_tuition_spin.setValue(float(db.get_app_data("fee_tuition", "5000")))
        self.fee_itlab_spin.setValue(float(db.get_app_data("fee_itlab", "1000")))
        self.fee_sports_spin.setValue(float(db.get_app_data("fee_sports", "800")))
        self.fee_utilities_spin.setValue(float(db.get_app_data("fee_utilities", "700")))
        self.fee_late_spin.setValue(float(db.get_app_data("fee_lateFee", "200")))
        self.fee_due_day_spin.setValue(int(db.get_app_data("fee_dueDay", "10")))
        self.fee_bank_input.setText(
            db.get_app_data("fee_bankDetails", "HBL Campus Account - 0022-4455") or ""
        )

        curr_logo = db.get_app_data("logoPath", "")
        self.logo_path_input.setText(curr_logo or "")
        self.pending_logo_pixmap = None
        self._set_logo_preview(QPixmap(curr_logo) if curr_logo else QPixmap())

        self.stamp_editor.set_items(
            db.get_institution_assets("stamp"),
            db.get_app_data("default_stamp_id", "") or "",
        )
        self.signature_editor.set_items(
            db.get_institution_assets("signature"),
            db.get_app_data("default_signature_id", "") or "",
        )

        policy = db.get_progression_policy()
        self.auto_promo_check.setChecked(bool(policy.get("auto_promotion_enabled", True)))
        self.min_passing_spin.setValue(float(policy.get("min_passing_pct", 50.0)))
        self.min_subject_spin.setValue(float(policy.get("min_subject_pct", 40.0)))
        self.auto_alumni_check.setChecked(bool(policy.get("auto_graduate_alumni", True)))
        self.academic_session_input.setText(str(policy.get("academic_session", "2025-2026")))
        self._load_term_rows(self.academic_session_input.text().strip())

        self.status_feedback_lbl.setText("Current saved settings loaded.")
        self.status_feedback_lbl.setStyleSheet(f"color: {theme.TEXT_SECONDARY};")

    def refresh_data(self):
        self.load_settings()

    def browse_logo(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select School Logo", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if file_path:
            image = QPixmap(file_path)
            if image.isNull():
                self.status_feedback_lbl.setText("That image could not be opened.")
                self.status_feedback_lbl.setStyleSheet(f"color: {theme.DANGER}; font-weight: 700;")
                return
            dialog = LogoCropDialog(image, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.pending_logo_pixmap = dialog.cropped_pixmap()
                self.logo_path_input.setText(f"Cropped: {Path(file_path).name} (save settings to apply)")
                self._set_logo_preview(self.pending_logo_pixmap)
                self.status_feedback_lbl.setText("Crop selected. Save Settings to apply this logo.")
                self.status_feedback_lbl.setStyleSheet(f"color: {theme.TEXT_SECONDARY};")

    def _set_logo_preview(self, pixmap: QPixmap):
        if pixmap.isNull():
            self.logo_preview.setPixmap(QPixmap())
            self.logo_preview.setText("No logo")
            return
        self.logo_preview.setText("")
        self.logo_preview.setPixmap(theme.circular_pixmap(pixmap, 64))

    def _persist_pending_logo(self) -> str:
        current_path = db.get_app_data("logoPath", "") or ""
        if self.pending_logo_pixmap is None:
            return current_path

        target = Path(__file__).resolve().parent.parent / "assets" / "school_logo.png"
        temporary = target.with_name("school_logo.pending.png")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not self.pending_logo_pixmap.save(str(temporary), "PNG"):
            raise OSError("The cropped logo could not be saved.")
        temporary.replace(target)
        self.pending_logo_pixmap = None
        return str(target)

    def _persist_asset_library(self, editor: "InstitutionAssetEditor", kind: str):
        """Copy pending images into assets and persist the library in the DB."""
        folder = ASSET_FOLDERS[kind]
        folder.mkdir(parents=True, exist_ok=True)
        previous_items = db.get_institution_assets(kind)
        kept_paths = set()
        stored = []

        for item in editor.asset_items():
            source = item.get("source") or ""
            path = item.get("path") or ""
            if source:
                source_path = Path(source)
                if not source_path.is_file():
                    raise OSError(f"'{source_path.name}' is no longer available. Add the image again.")
                suffix = source_path.suffix.lower()
                if suffix not in SUPPORTED_IMAGE_SUFFIXES:
                    suffix = ".png"
                target = folder / f"{item['id']}{suffix}"
                shutil.copyfile(source_path, target)
                path = str(target)
                item["source"] = ""
                item["path"] = path
            if not path:
                continue
            kept_paths.add(os.path.normcase(os.path.abspath(path)))
            stored.append({
                "id": item["id"],
                "name": (item.get("name") or "Untitled").strip() or "Untitled",
                "path": path,
            })

        # Remove files that belonged to the previous library but were deleted.
        managed_root = folder.resolve()
        for old in previous_items:
            old_path = str(old.get("path") or "")
            if not old_path or os.path.normcase(os.path.abspath(old_path)) in kept_paths:
                continue
            try:
                old_file = Path(old_path).resolve()
                if managed_root in old_file.parents and old_file.is_file():
                    old_file.unlink()
            except OSError:
                pass

        db.save_institution_assets(kind, stored, editor.default_id())

    def save_all_settings(self):
        """Only saves and applies changes when explicitly triggered by the user."""
        user = self.admin_user_input.text().strip()
        pwd = self.admin_pass_input.text().strip()
        confirm = self.admin_confirm_input.text().strip()

        if not user:
            self.status_feedback_lbl.setText("❌ Admin username cannot be empty.")
            self.status_feedback_lbl.setStyleSheet(f"color: {theme.DANGER}; font-weight: 700;")
            return

        if not pwd:
            self.status_feedback_lbl.setText("❌ New password cannot be empty.")
            self.status_feedback_lbl.setStyleSheet(f"color: {theme.DANGER}; font-weight: 700;")
            return

        if pwd != confirm:
            self.status_feedback_lbl.setText("❌ Passwords do not match.")
            self.status_feedback_lbl.setStyleSheet(f"color: {theme.DANGER}; font-weight: 700;")
            return

        name = self.school_name_input.text().strip()
        if not name:
            self.status_feedback_lbl.setText("❌ School Name cannot be empty.")
            self.status_feedback_lbl.setStyleSheet(f"color: {theme.DANGER}; font-weight: 700;")
            return

        try:
            logo_path = self._persist_pending_logo()
            self._persist_asset_library(self.stamp_editor, "stamp")
            self._persist_asset_library(self.signature_editor, "signature")
        except OSError as exc:
            self.status_feedback_lbl.setText(str(exc))
            self.status_feedback_lbl.setStyleSheet(f"color: {theme.DANGER}; font-weight: 700;")
            return

        # 1. Save Admin Credentials
        db.update_master_admin(user, pwd)

        # 2. Save School Identity & Branding
        db.save_app_data("systemName", name)
        db.save_app_data("schoolPrincipal", self.school_principal_input.text().strip())
        db.save_app_data("schoolEmail", self.school_email_input.text().strip())
        db.save_app_data("schoolPhone", self.school_phone_input.text().strip())
        db.save_app_data("schoolAddress", self.school_address_input.toPlainText().strip())
        db.save_app_data("logoPath", logo_path)
        self.logo_path_input.setText(logo_path)
        self._set_logo_preview(QPixmap(logo_path) if logo_path else QPixmap())
        cur = "PKR" if "PKR" in self.currency_combo.currentText() else "USD"
        db.save_app_data("currencyName", cur)
        db.save_app_data("fee_tuition", str(self.fee_tuition_spin.value()))
        db.save_app_data("fee_itlab", str(self.fee_itlab_spin.value()))
        db.save_app_data("fee_sports", str(self.fee_sports_spin.value()))
        db.save_app_data("fee_utilities", str(self.fee_utilities_spin.value()))
        db.save_app_data("fee_lateFee", str(self.fee_late_spin.value()))
        db.save_app_data("fee_dueDay", str(self.fee_due_day_spin.value()))
        db.save_app_data("fee_bankDetails", self.fee_bank_input.text().strip())

        # 3. Save Academic Progression Policy (Approach C)
        policy = {
            "auto_promotion_enabled": self.auto_promo_check.isChecked(),
            "min_passing_pct": self.min_passing_spin.value(),
            "min_subject_pct": self.min_subject_spin.value(),
            "auto_graduate_alumni": self.auto_alumni_check.isChecked(),
            "academic_session": self.academic_session_input.text().strip() or "2025-2026"
        }
        db.save_progression_policy(policy)

        # 4. Apply changes across application shell
        self.settings_updated.emit()
        self.status_feedback_lbl.setText("All settings and progression policies saved successfully.")
        self.status_feedback_lbl.setStyleSheet(f"color: {theme.SECONDARY_DARK}; font-weight: 700;")

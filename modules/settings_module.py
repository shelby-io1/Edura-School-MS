"""
Settings & IT Support Module for School Management System.
Features unified Save Settings action ensuring changes are only saved and applied on explicit confirmation.
"""
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
    QFileDialog, QFormLayout, QScrollArea, QCheckBox, QDoubleSpinBox, QDialog,
    QSpinBox, QCalendarWidget,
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
            "Master administrator credentials, institutional branding, system currency, and portal identity"
        )
        lay.addWidget(header)

        # 1. Admin Security Card
        sec_card = ModernCard()
        sec_lay = QVBoxLayout(sec_card)
        sec_lay.setContentsMargins(28, 24, 28, 24)
        sec_lay.setSpacing(16)

        sec_lay.addWidget(FormSectionHeader(
            "Administrator Security Credentials", "🔐",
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
            "School Identity & Visual Branding", "🏫",
            "Portal branding, system currency standard, and institutional emblem logo"
        ))

        form_ident = QFormLayout()
        form_ident.setSpacing(14)

        self.school_name_input = QLineEdit()
        self.school_name_input.setFixedHeight(38)
        self.school_name_input.setPlaceholderText("e.g. EXCELLENCE SCHOOL SYSTEM")
        form_ident.addRow("School Name*:", self.school_name_input)

        self.currency_combo = QComboBox()
        self.currency_combo.addItems(["PKR (Rs.)", "USD ($)"])
        self.currency_combo.setFixedHeight(38)
        form_ident.addRow("Currency Standard:", self.currency_combo)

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

    def _build_term_settings(self, parent_layout):
        card = ModernCard()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 24, 28, 24)
        card_layout.setSpacing(14)
        card_layout.addWidget(FormSectionHeader(
            "Academic Terms", "ðŸ“…",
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

        curr_curr = db.get_app_data("currencyName", "PKR")
        idx = self.currency_combo.findText("PKR (Rs.)" if curr_curr == "PKR" else "USD ($)")
        if idx >= 0:
            self.currency_combo.setCurrentIndex(idx)

        curr_logo = db.get_app_data("logoPath", "")
        self.logo_path_input.setText(curr_logo or "")
        self.pending_logo_pixmap = None
        self._set_logo_preview(QPixmap(curr_logo) if curr_logo else QPixmap())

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
        except OSError as exc:
            self.status_feedback_lbl.setText(str(exc))
            self.status_feedback_lbl.setStyleSheet(f"color: {theme.DANGER}; font-weight: 700;")
            return

        # 1. Save Admin Credentials
        db.update_master_admin(user, pwd)

        # 2. Save School Identity & Branding
        db.save_app_data("systemName", name)
        db.save_app_data("logoPath", logo_path)
        self.logo_path_input.setText(logo_path)
        self._set_logo_preview(QPixmap(logo_path) if logo_path else QPixmap())
        cur = "PKR" if "PKR" in self.currency_combo.currentText() else "USD"
        db.save_app_data("currencyName", cur)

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

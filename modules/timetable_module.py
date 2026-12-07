"""
Weekly timetable module for the school management system.

Week-based schedules with per-class bell schedules, history locking, week types,
and explicit copy-forward support.
"""
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QDate, QTime, Qt, QTimer
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDateEdit, QDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QRadioButton, QStackedWidget, QTableWidget, QTableWidgetItem, QTimeEdit, QVBoxLayout, QWidget

import core.database as db
import core.theme as theme
from core.widgets import ModernCard, PageHeader, StatusBadge


WEEK_TYPE_LABELS = {
    "normal": "Normal",
    "holiday": "Holiday",
    "exam": "Exam Week",
    "event": "Event",
}


def week_range_label(week_start: str) -> str:
    start = date.fromisoformat(week_start)
    end = start + timedelta(days=4)
    if start.month == end.month:
        return f"{start.day:02d}\u2013{end.day:02d} {end.strftime('%b %Y')}"
    return f"{start.strftime('%d %b')} \u2013 {end.strftime('%d %b %Y')}"


def week_heading(week_start: str) -> str:
    d = date.fromisoformat(week_start)
    return f"Week {d.isocalendar()[1]:02d} \u00b7 {week_range_label(week_start)}"


def short_week_heading(week_start: str) -> str:
    return f"Week {date.fromisoformat(week_start).isocalendar()[1]:02d}"


def time_from_string(value: str) -> QTime:
    parsed = QTime.fromString(str(value), "HH:mm")
    return parsed if parsed.isValid() else QTime(8, 30)


def set_badge(badge: StatusBadge, text: str, variant: str) -> None:
    badge.setText(text)
    badge.set_variant(variant)


class CopyTimetableDialog(QDialog):
    """Choose a subject or weekday to copy for the selected class."""

    def __init__(self, source_week: str, target_week: str, class_name: str,
                 parent=None):
        super().__init__(parent)
        self.source_week = source_week
        self.current_class = class_name
        self.target_week = target_week
        self.scope = "subject"
        self.subject = ""
        self.day_index = 0
        self.setWindowTitle("Copy Timetable")
        self.setModal(True)
        self.setMinimumWidth(540)
        self.setStyleSheet(f"QDialog {{ background-color: {theme.BACKGROUND}; }}")
        self._build_ui()
        self._refresh_summary()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("Copy Timetable")
        title.setFont(theme.font_h2())
        title.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800;")
        layout.addWidget(title)

        source_card = QFrame()
        source_card.setStyleSheet(
            f"QFrame {{ background-color: {theme.PRIMARY_LIGHT}; "
            f"border: 1px solid {theme.BORDER_COLOR}; border-radius: 10px; }}"
        )
        source_layout = QVBoxLayout(source_card)
        source_layout.setContentsMargins(14, 10, 14, 10)
        source_layout.setSpacing(3)
        source_caption = QLabel("COPYING FROM")
        source_caption.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 10px; font-weight: 700; "
            "letter-spacing: 0.7px; background: transparent; border: none;"
        )
        source_layout.addWidget(source_caption)
        source = QLabel(week_heading(self.source_week))
        source.setFont(theme.font_bold())
        source.setStyleSheet(
            f"color: {theme.PRIMARY_DARK}; font-size: 13px; background: transparent; border: none;"
        )
        source_layout.addWidget(source)
        layout.addWidget(source_card)

        target_row = QHBoxLayout()
        target_row.setSpacing(10)
        target_lbl = QLabel("COPY TO WEEK")
        target_lbl.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 10px; font-weight: 700; "
            "letter-spacing: 0.7px;"
        )
        target_row.addWidget(target_lbl)
        self.target_date = QDateEdit()
        self.target_date.setCalendarPopup(True)
        self.target_date.setDisplayFormat("dd MMM yyyy")
        self.target_date.setFixedWidth(150)
        self.target_date.setMinimumHeight(38)
        self.target_date.setStyleSheet(f"""
            QDateEdit {{
                background-color: {theme.SURFACE};
                color: {theme.TEXT_PRIMARY};
                border: 1px solid {theme.BORDER_COLOR};
                border-radius: 8px;
                padding: 6px 30px 6px 10px;
                font-size: 13px;
            }}
            QDateEdit:hover {{ border-color: {theme.TEXT_TERTIARY}; }}
            QDateEdit:focus {{ border: 1.5px solid {theme.PRIMARY}; }}
            QDateEdit::drop-down {{
                subcontrol-origin: padding; subcontrol-position: top right;
                width: 28px; border: none;
            }}
            QDateEdit::down-arrow {{
                image: url("{theme.CHEVRON_DOWN_PATH}"); width: 11px; height: 11px;
            }}
            QCalendarWidget QWidget {{ background-color: {theme.SURFACE}; color: {theme.TEXT_PRIMARY}; }}
            QCalendarWidget QToolButton {{
                color: {theme.TEXT_PRIMARY}; background-color: {theme.SURFACE};
                border: none; border-radius: 5px; padding: 5px;
            }}
            QCalendarWidget QToolButton:hover {{ background-color: {theme.PRIMARY_LIGHT}; color: {theme.PRIMARY}; }}
            QCalendarWidget QAbstractItemView {{
                background-color: {theme.SURFACE}; color: {theme.TEXT_PRIMARY};
                selection-background-color: {theme.PRIMARY}; selection-color: #FFFFFF;
                outline: none;
            }}
        """)
        self.target_date.setMinimumDate(
            QDate.fromString(db.current_school_week_start(), "yyyy-MM-dd")
        )
        self.target_date.setDate(QDate.fromString(self.target_week, "yyyy-MM-dd"))
        self.target_date.dateChanged.connect(self._on_target_changed)
        target_row.addWidget(self.target_date)
        target_row.addStretch()
        layout.addLayout(target_row)

        scope_box = QFrame()
        scope_box.setStyleSheet(
            f"QFrame {{ background-color: {theme.SURFACE}; "
            f"border: 1px solid {theme.BORDER_COLOR}; border-radius: 8px; }}"
        )
        scope_lay = QVBoxLayout(scope_box)
        scope_lay.setContentsMargins(14, 12, 14, 12)
        scope_lay.setSpacing(9)
        scope_title = QLabel("COPY SCOPE")
        scope_title.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-weight: 700; font-size: 10px; "
            "letter-spacing: 0.7px; background: transparent; border: none;"
        )
        scope_lay.addWidget(scope_title)
        self.radio_week = QRadioButton(f"Copy the whole week for Class {self.current_class}")
        self.radio_subject = QRadioButton("Copy a subject across the week")
        self.radio_day = QRadioButton("Copy this class’s schedule for one day")
        radio_style = f"""
            QRadioButton {{ color: {theme.TEXT_PRIMARY}; spacing: 5px; }}
            QRadioButton:checked {{ color: {theme.PRIMARY}; font-weight: 700; }}
            QRadioButton::indicator {{
                width: 15px; height: 15px;
                border: 2px solid #94A3B8; border-radius: 8px; background: white;
            }}
            QRadioButton::indicator:checked {{
                border-color: {theme.PRIMARY}; background-color: {theme.PRIMARY};
            }}
        """
        self.radio_week.setStyleSheet(radio_style)
        self.radio_subject.setStyleSheet(radio_style)
        self.radio_day.setStyleSheet(radio_style)
        self.radio_subject.setChecked(True)
        self.scope_group = QButtonGroup(self)
        self.scope_group.addButton(self.radio_week)
        self.scope_group.addButton(self.radio_subject)
        self.scope_group.addButton(self.radio_day)
        self.radio_week.toggled.connect(self._on_scope_changed)
        self.radio_subject.toggled.connect(self._on_scope_changed)
        self.radio_day.toggled.connect(self._on_scope_changed)
        scope_lay.addWidget(self.radio_week)
        scope_lay.addWidget(self.radio_subject)
        self.subject_combo = QComboBox()
        slots = db.get_timetable_slots(self.source_week, self.current_class)
        subjects = sorted({
            str(slot.get("subject", "")).strip()
            for slot in slots.values() if str(slot.get("subject", "")).strip()
        }, key=str.casefold)
        self.subject_combo.addItems(subjects)
        self.subject_combo.setEnabled(bool(subjects))
        self.subject_combo.currentTextChanged.connect(self._refresh_summary)
        scope_lay.addWidget(self.subject_combo)
        scope_lay.addWidget(self.radio_day)
        self.day_combo = QComboBox()
        self.day_combo.addItems(db.TIMETABLE_DAYS)
        self.day_combo.setEnabled(False)
        self.day_combo.currentIndexChanged.connect(self._refresh_summary)
        scope_lay.addWidget(self.day_combo)
        self.replacement_note = QLabel("")
        self.replacement_note.setWordWrap(True)
        self.replacement_note.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 11px; "
            f"background-color: {theme.SURFACE_MUTED}; border: none; "
            "border-radius: 6px; padding: 8px 10px;"
        )
        scope_lay.addWidget(self.replacement_note)
        layout.addWidget(scope_box)

        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        self.summary.setFont(theme.font_small())
        self.summary.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 11.5px; background: transparent;"
        )
        layout.addWidget(self.summary)

        self.warning = QLabel("")
        self.warning.setWordWrap(True)
        self.warning.setFont(theme.font_small())
        self.warning.setStyleSheet(
            f"color: {theme.DANGER}; font-size: 11.5px; background: {theme.DANGER_LIGHT}; "
            f"border: 1px solid {theme.DANGER_LIGHT}; border-radius: 8px; padding: 9px 11px;"
        )
        self.warning.setVisible(False)
        layout.addWidget(self.warning)

        buttons = QHBoxLayout()
        buttons.addStretch()
        btn_cancel = theme.create_outline_button("Cancel")
        btn_cancel.clicked.connect(self.reject)
        buttons.addWidget(btn_cancel)
        self.btn_copy = theme.create_primary_button("Copy Selected Entries")
        self.btn_copy.clicked.connect(self._on_copy)
        buttons.addWidget(self.btn_copy)
        layout.addLayout(buttons)

    def _on_target_changed(self, qdate: QDate):
        d = date.fromisoformat(qdate.toString("yyyy-MM-dd"))
        monday = d - timedelta(days=d.weekday())
        monday_str = monday.isoformat()
        if qdate.toString("yyyy-MM-dd") != monday_str:
            self.target_date.blockSignals(True)
            self.target_date.setDate(QDate.fromString(monday_str, "yyyy-MM-dd"))
            self.target_date.blockSignals(False)
        self._refresh_summary()

    def _target_monday(self) -> str:
        d = date.fromisoformat(self.target_date.date().toString("yyyy-MM-dd"))
        return (d - timedelta(days=d.weekday())).isoformat()

    def _on_scope_changed(self, _checked=False):
        subject_mode = self.radio_subject.isChecked()
        day_mode = self.radio_day.isChecked()
        self.subject_combo.setEnabled(subject_mode)
        self.day_combo.setEnabled(day_mode)
        self._refresh_summary()

    def _refresh_summary(self):
        target = self._target_monday()
        scope = (
            "week" if self.radio_week.isChecked()
            else "subject" if self.radio_subject.isChecked() else "day"
        )
        if scope == "week":
            slots = db.get_timetable_slots(self.source_week, self.current_class)
            count = sum(1 for slot in slots.values() if slot.get("subject", "").strip())
            description = f"Class {self.current_class} for the whole week"
            replacement_text = (
                "The entire destination timetable for this class will be replaced, "
                "including all subjects and days."
            )
        elif scope == "subject":
            subject = self.subject_combo.currentText()
            count = sum(
                1 for slot in db.get_timetable_slots(self.source_week, self.current_class).values()
                if slot.get("subject", "").strip() == subject
            ) if subject else 0
            description = f"{subject} ({self.current_class}) across the week"
            replacement_text = (
                "Matching subject entries in the destination will be replaced. "
                "Other subjects and days will stay unchanged."
            )
        else:
            day_index = self.day_combo.currentIndex()
            count = sum(
                1 for (day, _period), slot in db.get_timetable_slots(
                    self.source_week, self.current_class
                ).items() if day == day_index and slot.get("subject", "").strip()
            )
            description = f"Class {self.current_class} on {self.day_combo.currentText()}"
            replacement_text = (
                "This class’s entries on the selected day will be replaced. "
                "Entries for other days will stay unchanged."
            )
        self.replacement_note.setText(replacement_text)

        if target == self.source_week:
            self.summary.setText(
                "The target week is the same as the source week. Choose a different week."
            )
            self.btn_copy.setEnabled(False)
        else:
            text = (
                f"Preview: {count} lesson{'s' if count != 1 else ''} for {description} "
                f"from {week_heading(self.source_week)} to {week_heading(target)}."
            ) if count else f"No lessons found for {description} in the source week."
            self.summary.setText(text)
            self.btn_copy.setEnabled(count > 0)

        target_meta = db.get_timetable_week(target)
        if target_meta and target_meta.get("week_type") == "holiday":
            self.warning.setText(
                "The target week is marked as a Holiday. You will be asked to change it to Normal."
            )
            self.warning.setVisible(True)
        else:
            self.warning.setVisible(False)

    def _on_copy(self):
        target = self._target_monday()
        if target == self.source_week:
            return
        self.target_week = target
        self.scope = (
            "week" if self.radio_week.isChecked()
            else "subject" if self.radio_subject.isChecked() else "day"
        )
        self.subject = self.subject_combo.currentText()
        self.day_index = self.day_combo.currentIndex()
        self.accept()


class BrowseWeeksDialog(QDialog):
    """Compact archive of every week that has a timetable record."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected_week: Optional[str] = None
        self.setWindowTitle("Browse Saved Weeks")
        self.setModal(True)
        self.resize(760, 500)
        self.setStyleSheet(f"QDialog {{ background-color: {theme.BACKGROUND}; }}")
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Saved Weeks")
        title.setFont(theme.font_h2())
        title.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800;")
        layout.addWidget(title)

        subtitle = QLabel("Every week with a timetable record, newest first.")
        subtitle.setFont(theme.font_small())
        subtitle.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; background: transparent;")
        layout.addWidget(subtitle)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Week", "Dates", "Type", "Classes", "Last updated"]
        )
        theme.format_table(self.table, 42)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 92)
        self.table.setColumnWidth(2, 120)
        self.table.setColumnWidth(3, 82)
        self.table.setColumnWidth(4, 150)
        self.table.doubleClicked.connect(lambda _: self._accept_selected())
        layout.addWidget(self.table, 1)

        weeks = db.get_saved_timetable_weeks()
        self.table.setRowCount(len(weeks))
        for row, meta in enumerate(weeks):
            week_item = QTableWidgetItem(short_week_heading(meta["week_start"]))
            week_item.setData(Qt.UserRole, meta["week_start"])
            week_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 0, week_item)

            dates = QTableWidgetItem(week_range_label(meta["week_start"]))
            self.table.setItem(row, 1, dates)

            type_label = WEEK_TYPE_LABELS.get(meta.get("week_type", "normal"), "Normal")
            if meta.get("label"):
                type_label = f"{type_label} \u2014 {meta['label']}"
            type_item = QTableWidgetItem(type_label)
            type_item.setToolTip(type_label)
            type_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 2, type_item)

            classes = QTableWidgetItem(str(int(meta.get("class_count") or 0)))
            classes.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 3, classes)

            updated = str(meta.get("updated_at") or "").replace("T", " ")[:16]
            updated_item = QTableWidgetItem(updated)
            updated_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 4, updated_item)

        if weeks:
            self.table.selectRow(0)
        else:
            self.table.setRowCount(1)
            empty = QTableWidgetItem("No saved weeks yet.")
            empty.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(0, 0, empty)
            self.table.setSpan(0, 0, 1, 5)

        buttons = QHBoxLayout()
        buttons.addStretch()
        btn_cancel = theme.create_outline_button("Cancel")
        btn_cancel.clicked.connect(self.reject)
        buttons.addWidget(btn_cancel)
        self.btn_open = theme.create_primary_button("Open Week")
        self.btn_open.clicked.connect(self._accept_selected)
        self.btn_open.setEnabled(bool(weeks))
        buttons.addWidget(self.btn_open)
        layout.addLayout(buttons)

    def _accept_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        item = self.table.item(row, 0)
        if not item:
            return
        week = item.data(Qt.UserRole)
        if week:
            self.selected_week = str(week)
            self.accept()


class WeekSettingsDialog(QDialog):
    """Whole-school week label and type."""

    def __init__(self, meta: Dict, parent=None):
        super().__init__(parent)
        self.meta = meta
        self.setWindowTitle("Week Settings")
        self.setModal(True)
        self.setMinimumWidth(480)
        self.setStyleSheet(f"QDialog {{ background-color: {theme.BACKGROUND}; }}")
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Week Settings")
        title.setFont(theme.font_h2())
        title.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800;")
        layout.addWidget(title)

        subtitle = QLabel("These settings apply to the whole school week.")
        subtitle.setFont(theme.font_small())
        subtitle.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; background: transparent;")
        layout.addWidget(subtitle)

        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.addWidget(self._label("Week type"), 0, 0)
        self.type_combo = QComboBox()
        for key in ("normal", "holiday", "exam", "event"):
            self.type_combo.addItem(WEEK_TYPE_LABELS[key], key)
        current = self.meta.get("week_type", "normal")
        index = self.type_combo.findData(current)
        self.type_combo.setCurrentIndex(index if index >= 0 else 0)
        self.type_combo.currentIndexChanged.connect(self._update_hint)
        form.addWidget(self.type_combo, 0, 1)

        form.addWidget(self._label("Label"), 1, 0)
        self.label_input = QLineEdit(self.meta.get("label", ""))
        self.label_input.setPlaceholderText("e.g. Mid-Term Exams, Sports Week")
        form.addWidget(self.label_input, 1, 1)

        form.addWidget(self._label("Note"), 2, 0)
        self.note_input = QLineEdit(self.meta.get("note", ""))
        self.note_input.setPlaceholderText("Optional note shown with the week")
        form.addWidget(self.note_input, 2, 1)
        layout.addLayout(form)

        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setFont(theme.font_small())
        self.hint.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 11.5px; background: transparent;"
        )
        layout.addWidget(self.hint)
        self._update_hint()

        buttons = QHBoxLayout()
        buttons.addStretch()
        btn_cancel = theme.create_outline_button("Cancel")
        btn_cancel.clicked.connect(self.reject)
        buttons.addWidget(btn_cancel)
        btn_save = theme.create_primary_button("Save Settings")
        btn_save.clicked.connect(self.accept)
        buttons.addWidget(btn_save)
        layout.addLayout(buttons)

    def _label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setFont(theme.font_bold())
        label.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 12px;")
        return label

    def _update_hint(self):
        week_type = self.type_combo.currentData()
        if week_type == "holiday":
            self.hint.setText(
                "Holiday weeks show no timetable grid. Any saved timetable data is kept "
                "but hidden until the week is changed back to Normal."
            )
        elif week_type == "exam":
            self.hint.setText(
                "Exam weeks use the normal editor, so you can replace periods with exam "
                "blocks and fill each class's papers independently."
            )
        elif week_type == "event":
            self.hint.setText(
                "Event weeks keep the regular editor and display the label above the timetable."
            )
        else:
            self.hint.setText(
                "Normal weeks use the class timetable. Empty weeks stay blank until a "
                "schedule is created or copied."
            )

    def values(self) -> Tuple[str, str, str]:
        return (
            str(self.type_combo.currentData() or "normal"),
            self.label_input.text().strip(),
            self.note_input.text().strip(),
        )


class ClassPickerDialog(QDialog):
    """Choose additional classes that should receive the same bell structure."""

    def __init__(self, current_class: str, selected: Optional[List[str]] = None,
                 parent=None):
        super().__init__(parent)
        self.current_class = current_class
        self.selected = set(selected or [])
        self.selected_classes: List[str] = []
        self.setWindowTitle("Apply Structure to Classes")
        self.setModal(True)
        self.setMinimumWidth(430)
        self.setStyleSheet(f"QDialog {{ background-color: {theme.BACKGROUND}; }}")
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Apply Structure to Classes")
        title.setFont(theme.font_h2())
        title.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800;")
        layout.addWidget(title)

        subtitle = QLabel(
            "Only the bell schedule (periods, breaks and times) is copied. "
            "Subject cells stay with each class."
        )
        subtitle.setWordWrap(True)
        subtitle.setFont(theme.font_small())
        subtitle.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 11.5px; background: transparent;"
        )
        layout.addWidget(subtitle)

        choose_row = QHBoxLayout()
        btn_all = theme.create_ghost_button("Select all")
        btn_all.clicked.connect(lambda: self._set_all(True))
        choose_row.addWidget(btn_all)
        btn_none = theme.create_ghost_button("Clear")
        btn_none.clicked.connect(lambda: self._set_all(False))
        choose_row.addWidget(btn_none)
        choose_row.addStretch()
        layout.addLayout(choose_row)

        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(8)
        self.checks: Dict[str, QCheckBox] = {}
        classes = [c for c in db.TIMETABLE_CLASSES if c != self.current_class]
        for i, cls in enumerate(classes):
            check = QCheckBox(f"Class {cls}")
            check.setChecked(cls in self.selected)
            self.checks[cls] = check
            grid.addWidget(check, i // 2, i % 2)
        layout.addLayout(grid)

        buttons = QHBoxLayout()
        buttons.addStretch()
        btn_cancel = theme.create_outline_button("Cancel")
        btn_cancel.clicked.connect(self.reject)
        buttons.addWidget(btn_cancel)
        btn_apply = theme.create_primary_button("Use These Classes")
        btn_apply.clicked.connect(self._on_accept)
        buttons.addWidget(btn_apply)
        layout.addLayout(buttons)

    def _set_all(self, checked: bool):
        for check in self.checks.values():
            check.setChecked(checked)

    def _on_accept(self):
        self.selected_classes = [
            cls for cls, check in self.checks.items() if check.isChecked()
        ]
        self.accept()


class PeriodSetupDialog(QDialog):
    """Edits one class's weekly bell schedule, including break rows."""

    def __init__(self, week_start: str, class_name: str, periods: List[Dict],
                 parent=None):
        super().__init__(parent)
        self.week_start = week_start
        self.class_name = class_name
        self.original_periods = [dict(p) for p in periods]
        self.rows = [dict(p) for p in periods]
        self.apply_classes: List[str] = []
        self.result_periods: List[Dict] = []
        self.setWindowTitle("Period Setup")
        self.setModal(True)
        self.resize(980, 620)
        self.setStyleSheet(f"QDialog {{ background-color: {theme.BACKGROUND}; }}")
        self._build_ui()
        self._rebuild_table()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)

        title = QLabel(f"Period Setup \u2014 Class {self.class_name}")
        title.setFont(theme.font_h2())
        title.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800;")
        layout.addWidget(title)

        subtitle = QLabel(
            f"Bell schedule for {week_heading(self.week_start)}. "
            "Add break rows wherever this class needs them."
        )
        subtitle.setWordWrap(True)
        subtitle.setFont(theme.font_small())
        subtitle.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 11.5px; background: transparent;"
        )
        layout.addWidget(subtitle)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        btn_add_lesson = theme.create_primary_button("+ Add Lesson")
        btn_add_lesson.clicked.connect(self._add_lesson)
        toolbar.addWidget(btn_add_lesson)
        btn_add_break = theme.create_outline_button("+ Add Break")
        btn_add_break.clicked.connect(self._add_break)
        toolbar.addWidget(btn_add_break)
        btn_reset = theme.create_ghost_button("Reset to Default")
        btn_reset.clicked.connect(self._reset_default)
        toolbar.addWidget(btn_reset)
        toolbar.addStretch()
        self.apply_label = QLabel("")
        self.apply_label.setFont(theme.font_small())
        self.apply_label.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 11px; background: transparent;"
        )
        toolbar.addWidget(self.apply_label)
        btn_apply_classes = theme.create_outline_button("Apply to Other Classes\u2026")
        btn_apply_classes.clicked.connect(self._choose_classes)
        toolbar.addWidget(btn_apply_classes)
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Order", "Period / Break", "Type", "Starts", "Ends", "Remove"]
        )
        theme.format_table(self.table, 46)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 88)
        self.table.setColumnWidth(2, 136)
        self.table.setColumnWidth(3, 116)
        self.table.setColumnWidth(4, 116)
        self.table.setColumnWidth(5, 76)
        layout.addWidget(self.table, 1)

        note = QLabel(
            "Removing a lesson or converting it to a break deletes its subject cells "
            "for this class."
        )
        note.setFont(theme.font_small())
        note.setStyleSheet(
            f"color: {theme.TEXT_TERTIARY}; font-size: 10.5px; background: transparent;"
        )
        layout.addWidget(note)

        buttons = QHBoxLayout()
        buttons.addStretch()
        btn_cancel = theme.create_outline_button("Cancel")
        btn_cancel.clicked.connect(self.reject)
        buttons.addWidget(btn_cancel)
        btn_save = theme.create_primary_button("Save Structure")
        btn_save.clicked.connect(self._on_save)
        buttons.addWidget(btn_save)
        layout.addLayout(buttons)

    def _rebuild_table(self):
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.rows))
        for row, period in enumerate(self.rows):
            up_btn = theme.create_table_button("\u2191", "outline")
            up_btn.setFixedWidth(30)
            up_btn.setEnabled(row > 0)
            up_btn.clicked.connect(lambda _, r=row: self._move_row(r, -1))
            down_btn = theme.create_table_button("\u2193", "outline")
            down_btn.setFixedWidth(30)
            down_btn.setEnabled(row < len(self.rows) - 1)
            down_btn.clicked.connect(lambda _, r=row: self._move_row(r, 1))
            self.table.setCellWidget(row, 0, theme.create_cell_widget(up_btn, down_btn))

            label_item = QTableWidgetItem(period.get("label", ""))
            self.table.setItem(row, 1, label_item)

            type_combo = theme.create_table_combobox(["Lesson", "Break"])
            type_combo.setMinimumWidth(118)
            type_combo.setFixedHeight(34)
            type_combo.setCurrentIndex(
                0 if period.get("kind", "lesson") != "break" else 1
            )
            self.table.setCellWidget(row, 2, theme.create_cell_widget(type_combo))

            start_edit = QTimeEdit()
            start_edit.setDisplayFormat("HH:mm")
            start_edit.setTime(time_from_string(period.get("start_time", "08:30")))
            start_edit.setMinimumWidth(96)
            start_edit.setFixedHeight(34)
            start_edit.setStyleSheet(f"""
                QTimeEdit {{
                    background-color: {theme.SURFACE}; color: {theme.TEXT_PRIMARY};
                    border: 1px solid {theme.BORDER_COLOR}; border-radius: 6px;
                    padding: 4px 22px 4px 8px; font-size: 12px;
                }}
                QTimeEdit:hover {{ border-color: {theme.TEXT_TERTIARY}; }}
                QTimeEdit:focus {{ border: 1.5px solid {theme.PRIMARY}; }}
                QTimeEdit::up-button, QTimeEdit::down-button {{
                    width: 18px; border: none; background: {theme.SURFACE_MUTED};
                }}
                QTimeEdit::up-button {{ border-top-right-radius: 5px; }}
                QTimeEdit::down-button {{ border-bottom-right-radius: 5px; }}
            """)
            self.table.setCellWidget(row, 3, theme.create_cell_widget(start_edit))

            end_edit = QTimeEdit()
            end_edit.setDisplayFormat("HH:mm")
            end_edit.setTime(time_from_string(period.get("end_time", "09:15")))
            end_edit.setMinimumWidth(96)
            end_edit.setFixedHeight(34)
            end_edit.setStyleSheet(f"""
                QTimeEdit {{
                    background-color: {theme.SURFACE}; color: {theme.TEXT_PRIMARY};
                    border: 1px solid {theme.BORDER_COLOR}; border-radius: 6px;
                    padding: 4px 22px 4px 8px; font-size: 12px;
                }}
                QTimeEdit:hover {{ border-color: {theme.TEXT_TERTIARY}; }}
                QTimeEdit:focus {{ border: 1.5px solid {theme.PRIMARY}; }}
                QTimeEdit::up-button, QTimeEdit::down-button {{
                    width: 18px; border: none; background: {theme.SURFACE_MUTED};
                }}
                QTimeEdit::up-button {{ border-top-right-radius: 5px; }}
                QTimeEdit::down-button {{ border-bottom-right-radius: 5px; }}
            """)
            self.table.setCellWidget(row, 4, theme.create_cell_widget(end_edit))

            remove_btn = theme.create_table_button("\u2715", "danger")
            remove_btn.setFixedWidth(44)
            remove_btn.clicked.connect(lambda _, r=row: self._delete_row(r))
            self.table.setCellWidget(row, 5, theme.create_cell_widget(remove_btn))

        if self.apply_classes:
            names = ", ".join(f"Class {c}" for c in self.apply_classes)
            self.apply_label.setText(f"Also applying to: {names}")
        else:
            self.apply_label.setText("Applying to this class only")

    def _widget(self, row: int, column: int, widget_type):
        wrapper = self.table.cellWidget(row, column)
        if wrapper:
            return wrapper.findChild(widget_type)
        return None

    def _collect_rows(self):
        collected = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 1)
            combo = self._widget(row, 2, QComboBox)
            start = self._widget(row, 3, QTimeEdit)
            end = self._widget(row, 4, QTimeEdit)
            original = self.rows[row] if row < len(self.rows) else {}
            collected.append({
                "period_id": original.get("period_id", f"p{row + 1}"),
                "label": (item.text() if item else "").strip(),
                "kind": "break" if (combo and combo.currentText() == "Break") else "lesson",
                "start_time": start.time().toString("HH:mm") if start else "08:30",
                "end_time": end.time().toString("HH:mm") if end else "09:15",
            })
        self.rows = collected

    def _next_id(self, kind: str) -> str:
        prefix = "p" if kind == "lesson" else "b"
        used = {r["period_id"] for r in self.rows}
        index = 1
        while f"{prefix}{index}" in used:
            index += 1
        return f"{prefix}{index}"

    def _last_end_time(self) -> QTime:
        if not self.rows:
            return QTime(8, 30)
        return time_from_string(self.rows[-1].get("end_time", "08:30"))

    def _add_lesson(self):
        self._collect_rows()
        start = self._last_end_time()
        end = start.addSecs(45 * 60)
        lesson_count = sum(1 for row in self.rows if row.get("kind") != "break") + 1
        self.rows.append({
            "period_id": self._next_id("lesson"),
            "label": f"Period {lesson_count}",
            "kind": "lesson",
            "start_time": start.toString("HH:mm"),
            "end_time": end.toString("HH:mm"),
        })
        self._rebuild_table()

    def _add_break(self):
        self._collect_rows()
        start = self._last_end_time()
        end = start.addSecs(15 * 60)
        self.rows.append({
            "period_id": self._next_id("break"),
            "label": "Break",
            "kind": "break",
            "start_time": start.toString("HH:mm"),
            "end_time": end.toString("HH:mm"),
        })
        self._rebuild_table()

    def _move_row(self, index: int, direction: int):
        self._collect_rows()
        target = index + direction
        if target < 0 or target >= len(self.rows):
            return
        self.rows[index], self.rows[target] = self.rows[target], self.rows[index]
        self._rebuild_table()

    def _delete_row(self, index: int):
        self._collect_rows()
        if index < 0 or index >= len(self.rows):
            return
        row = self.rows[index]
        label = row.get("label") or "this period"
        count = db.get_timetable_slot_count(
            self.week_start, self.class_name, row["period_id"]
        )
        if count:
            answer = QMessageBox.question(
                self,
                "Remove Period",
                f"{label} has {count} subject cell{'s' if count != 1 else ''}. "
                "Removing it will delete those cells. Continue?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        self.rows.pop(index)
        self._rebuild_table()

    def _reset_default(self):
        answer = QMessageBox.question(
            self,
            "Reset Bell Schedule",
            "Reset this week's period structure to the standard bell schedule?\n\n"
            "Subject cells for periods that keep the same id are preserved.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.rows = db.default_timetable_periods()
        self._rebuild_table()

    def _choose_classes(self):
        dialog = ClassPickerDialog(self.class_name, self.apply_classes, self)
        if dialog.exec() == QDialog.Accepted:
            self.apply_classes = dialog.selected_classes
            self._rebuild_table()

    def _validate(self) -> bool:
        if not self.rows:
            QMessageBox.warning(self, "Period Setup", "Add at least one lesson period.")
            return False
        if not any(row["kind"] != "break" for row in self.rows):
            QMessageBox.warning(self, "Period Setup", "At least one lesson is required.")
            return False

        spans = []
        for row in self.rows:
            if not row["label"]:
                QMessageBox.warning(
                    self, "Period Setup", "Every period needs a label."
                )
                return False
            start = QTime.fromString(row["start_time"], "HH:mm")
            end = QTime.fromString(row["end_time"], "HH:mm")
            if not start.isValid() or not end.isValid() or start >= end:
                QMessageBox.warning(
                    self, "Period Setup",
                    f"Check the times for {row['label']}: the end time must be after the start."
                )
                return False
            spans.append((start.msecsSinceStartOfDay(), end.msecsSinceStartOfDay(), row["label"]))

        spans.sort()
        for previous, current in zip(spans, spans[1:]):
            if current[0] < previous[1]:
                QMessageBox.warning(
                    self, "Period Setup",
                    f"These periods overlap: {previous[2]} and {current[2]}."
                )
                return False
        return True

    def _on_save(self):
        self._collect_rows()
        if not self._validate():
            return

        original_kinds = {
            p["period_id"]: p.get("kind", "lesson") for p in self.original_periods
        }
        converted = [
            row for row in self.rows
            if original_kinds.get(row["period_id"]) == "lesson"
            and row["kind"] == "break"
        ]
        if converted:
            total = sum(
                db.get_timetable_slot_count(
                    self.week_start, self.class_name, row["period_id"]
                )
                for row in converted
            )
            if total:
                answer = QMessageBox.question(
                    self,
                    "Convert to Break",
                    f"{total} subject cell{'s' if total != 1 else ''} will be removed "
                    "because those periods become breaks. Continue?",
                    QMessageBox.Yes | QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    return

        if self.apply_classes:
            answer = QMessageBox.question(
                self,
                "Apply to Other Classes",
                "This bell schedule will also replace the structure for "
                f"{len(self.apply_classes)} other class(es). Subject cells in periods "
                "that are removed or become breaks will be deleted there too. Continue?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return

        self.result_periods = [dict(row) for row in self.rows]
        self.accept()


class TimetableView(QWidget):
    """Week-based timetable editor for all classes."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.week_start = db.current_school_week_start()
        self.current_class = "1"
        self.week_meta: Dict = {}
        self.week_type = "normal"
        self.periods: List[Dict] = []
        self.slots: Dict[Tuple[int, str], Dict] = {}
        self.display_periods: List[Dict] = []
        self.display_slots: Dict[Tuple[int, str], Dict] = {}
        self.locked = False
        self.dirty = False
        self.unlocked_weeks = set()
        self._building = False
        self._syncing_jump = False
        self._ready = False
        self.banner_state = ""
        self.empty_state = ""
        self._init_ui()
        self._load_week()
        self._ready = True

    # ------------------------------------------------------------------ UI

    def _init_ui(self):
        theme.apply_page_background(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(14)

        header = PageHeader(
            "Weekly Class Timetable Manager",
            "Plan, publish and carry class schedules forward week by week"
        )
        self.btn_save = theme.create_primary_button("Save")
        self.btn_save.setFixedHeight(38)
        self.btn_save.clicked.connect(self._save_week)
        header.add_action(self.btn_save)

        self.btn_copy = theme.create_secondary_button("Copy")
        self.btn_copy.setFixedHeight(38)
        self.btn_copy.clicked.connect(self._open_copy_dialog)
        header.add_action(self.btn_copy)

        self.btn_periods = theme.create_outline_button("Period Setup")
        self.btn_periods.setFixedHeight(38)
        self.btn_periods.clicked.connect(self._open_period_setup)
        header.add_action(self.btn_periods)

        self.btn_week_settings = theme.create_outline_button("Week Settings")
        self.btn_week_settings.setFixedHeight(38)
        self.btn_week_settings.clicked.connect(self._open_week_settings)
        header.add_action(self.btn_week_settings)
        layout.addWidget(header)

        layout.addWidget(self._build_navigator())

        self.banner = QFrame()
        self.banner.setObjectName("timetableBanner")
        banner_lay = QHBoxLayout(self.banner)
        banner_lay.setContentsMargins(14, 10, 14, 10)
        banner_lay.setSpacing(10)
        self.banner_label = QLabel("")
        self.banner_label.setWordWrap(True)
        self.banner_label.setSizePolicy(
            self.banner_label.sizePolicy().horizontalPolicy(),
            self.banner_label.sizePolicy().verticalPolicy(),
        )
        banner_lay.addWidget(self.banner_label, 1)
        self.banner_primary = theme.create_outline_button("")
        self.banner_primary.setFixedHeight(30)
        self.banner_primary.clicked.connect(self._on_banner_primary)
        banner_lay.addWidget(self.banner_primary)
        self.banner.setVisible(False)
        layout.addWidget(self.banner)

        self.feedback_label = QLabel("")
        self.feedback_label.setFont(theme.font_small())
        self.feedback_label.setStyleSheet(
            f"color: {theme.SECONDARY}; font-size: 11.5px; background: transparent;"
        )
        self.feedback_label.setVisible(False)
        layout.addWidget(self.feedback_label)

        table_card = ModernCard()
        card_lay = QVBoxLayout(table_card)
        card_lay.setContentsMargins(16, 16, 16, 14)
        card_lay.setSpacing(10)

        self.table_stack = QStackedWidget()
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["Weekday", "Period 1", "Period 2", "Period 3", "Period 4", "Period 5"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(True)
        self.table.setAlternatingRowColors(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setMinimumHeight(380)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.verticalHeader().setDefaultSectionSize(52)
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.Fixed)
        for column in range(1, self.table.columnCount()):
            header_view.setSectionResizeMode(column, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 132)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {theme.SURFACE};
                gridline-color: {theme.BORDER_COLOR};
                border: 1px solid {theme.BORDER_COLOR};
                border-radius: 8px;
            }}
            QTableWidget::item {{
                padding: 4px;
            }}
            QTableWidget::item:selected {{
                background-color: {theme.PRIMARY_LIGHT};
                color: {theme.PRIMARY_DARK};
            }}
            QHeaderView::section {{
                background-color: {theme.SURFACE_MUTED};
                color: {theme.TEXT_SECONDARY};
                font-weight: 700;
                font-size: 11px;
                border: none;
                border-right: 1px solid {theme.BORDER_COLOR};
                border-bottom: 1px solid {theme.BORDER_COLOR};
                padding: 8px 4px;
            }}
        """)
        self.table_stack.addWidget(self.table)
        self.table_stack.addWidget(self._build_empty_widget())
        card_lay.addWidget(self.table_stack, 1)

        self.footer_hint = QLabel("")
        self.footer_hint.setFont(theme.font_small())
        self.footer_hint.setStyleSheet(
            f"color: {theme.TEXT_TERTIARY}; font-size: 10.5px; background: transparent;"
        )
        card_lay.addWidget(self.footer_hint)
        layout.addWidget(table_card, 1)

    def _build_navigator(self) -> ModernCard:
        card = ModernCard()
        outer = QVBoxLayout(card)
        outer.setContentsMargins(18, 12, 18, 12)
        outer.setSpacing(8)

        row_one = QHBoxLayout()
        row_one.setSpacing(8)
        self.btn_prev = theme.create_outline_button("\u2039 Previous Week")
        self.btn_prev.setFixedHeight(34)
        self.btn_prev.clicked.connect(lambda: self._shift_week(-7))
        row_one.addWidget(self.btn_prev)

        self.lbl_week = QLabel("")
        self.lbl_week.setAlignment(Qt.AlignCenter)
        self.lbl_week.setFont(theme.font_bold())
        self.lbl_week.setStyleSheet(
            f"color: {theme.PRIMARY}; font-size: 14px; background: transparent;"
        )
        row_one.addWidget(self.lbl_week, 1)

        self.btn_next = theme.create_outline_button("Next Week \u203a")
        self.btn_next.setFixedHeight(34)
        self.btn_next.clicked.connect(lambda: self._shift_week(7))
        row_one.addWidget(self.btn_next)

        self.btn_this = theme.create_secondary_button("This Week")
        self.btn_this.setFixedHeight(34)
        self.btn_this.clicked.connect(self._go_this_week)
        row_one.addWidget(self.btn_this)
        outer.addLayout(row_one)

        row_two = QHBoxLayout()
        row_two.setSpacing(8)
        class_lbl = QLabel("Class Grade:")
        class_lbl.setFont(theme.font_bold())
        row_two.addWidget(class_lbl)
        self.class_combo = QComboBox()
        self.class_combo.addItems([f"Class {i}" for i in range(1, 11)])
        self.class_combo.setFixedWidth(116)
        self.class_combo.currentIndexChanged.connect(self._on_class_changed)
        row_two.addWidget(self.class_combo)
        row_two.addSpacing(14)

        jump_lbl = QLabel("Jump to:")
        jump_lbl.setFont(theme.font_bold())
        row_two.addWidget(jump_lbl)
        self.jump_date = QDateEdit()
        self.jump_date.setCalendarPopup(True)
        self.jump_date.setDisplayFormat("dd MMM yyyy")
        self.jump_date.setFixedWidth(132)
        self.jump_date.dateChanged.connect(self._on_jump_changed)
        row_two.addWidget(self.jump_date)

        self.btn_browse = theme.create_outline_button("Browse Weeks")
        self.btn_browse.setFixedHeight(34)
        self.btn_browse.clicked.connect(self._browse_weeks)
        row_two.addWidget(self.btn_browse)
        row_two.addStretch()

        self.badge_week = StatusBadge("CURRENT WEEK", "primary")
        self.badge_type = StatusBadge("NORMAL", "neutral")
        self.badge_data = StatusBadge("SAVED", "success")
        row_two.addWidget(self.badge_week)
        row_two.addWidget(self.badge_type)
        row_two.addWidget(self.badge_data)
        outer.addLayout(row_two)
        return card

    def _build_empty_widget(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignCenter)

        self.empty_icon = QLabel("\U0001f5d3\ufe0f")
        self.empty_icon.setAlignment(Qt.AlignCenter)
        self.empty_icon.setFont(QFont("Segoe UI Emoji", 32))
        layout.addWidget(self.empty_icon)

        self.empty_title = QLabel("")
        self.empty_title.setAlignment(Qt.AlignCenter)
        self.empty_title.setFont(theme.font_h2())
        self.empty_title.setStyleSheet(
            f"color: {theme.TEXT_PRIMARY}; font-weight: 800; background: transparent;"
        )
        layout.addWidget(self.empty_title)

        self.empty_msg = QLabel("")
        self.empty_msg.setAlignment(Qt.AlignCenter)
        self.empty_msg.setWordWrap(True)
        self.empty_msg.setMaximumWidth(560)
        self.empty_msg.setFont(theme.font_regular())
        self.empty_msg.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-size: 12px; background: transparent;"
        )
        layout.addWidget(self.empty_msg)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch()
        self.empty_primary = theme.create_primary_button("Continue")
        self.empty_primary.clicked.connect(self._on_empty_primary)
        buttons.addWidget(self.empty_primary)
        self.empty_secondary = theme.create_outline_button("")
        self.empty_secondary.clicked.connect(self._on_empty_secondary)
        buttons.addWidget(self.empty_secondary)
        buttons.addStretch()
        layout.addLayout(buttons)
        return widget

    # -------------------------------------------------------------- loading

    def refresh(self):
        self._load_week()

    @property
    def editable(self) -> bool:
        return (
            not self.locked
            and self.week_type != "holiday"
            and bool(self.display_periods)
        )

    def _load_week(self):
        self.week_meta = db.get_timetable_week(self.week_start) or {
            "week_start": self.week_start,
            "week_type": "normal",
            "label": "",
            "note": "",
            "updated_at": "",
        }
        self.week_type = str(self.week_meta.get("week_type", "normal"))
        self.periods = db.get_timetable_periods(self.week_start, self.current_class)
        self.slots = db.get_timetable_slots(self.week_start, self.current_class)
        self.display_periods = list(self.periods)
        current_week = db.current_school_week_start()
        if not self.display_periods and self.week_start >= current_week:
            # Show the normal day/time grid without copying or persisting any lessons.
            self.display_periods = db.default_timetable_periods()
        self.display_slots = dict(self.slots)

        self.locked = (
            self.week_start < current_week
            and self.week_start not in self.unlocked_weeks
        )

        self.dirty = False
        self._sync_nav_controls()
        self._update_badges()
        self._update_banner()
        self._update_actions()

        if self.week_type == "holiday":
            self._show_holiday_state()
        elif not self.display_periods:
            self._show_empty_state()
        else:
            self._render_grid()

    def _sync_nav_controls(self):
        self.lbl_week.setText(week_heading(self.week_start))
        current_week = db.current_school_week_start()
        if self.week_start < current_week:
            week_color = theme.DANGER
        elif self.week_start > current_week:
            week_color = theme.SECONDARY_DARK
        else:
            week_color = theme.PRIMARY
        self.lbl_week.setStyleSheet(
            f"color: {week_color}; font-size: 14px; font-weight: 700; "
            "background: transparent;"
        )
        self._syncing_jump = True
        self.jump_date.setDate(QDate.fromString(self.week_start, "yyyy-MM-dd"))
        self._syncing_jump = False
        self.btn_this.setEnabled(self.week_start != db.current_school_week_start())

    def _update_badges(self):
        current_week = db.current_school_week_start()
        if self.week_start == current_week:
            set_badge(self.badge_week, "CURRENT WEEK", "primary")
        elif self.week_start > current_week:
            set_badge(self.badge_week, "FUTURE WEEK", "success")
        else:
            label = "PAST \u00b7 UNLOCKED" if self.week_start in self.unlocked_weeks else "PAST \u00b7 LOCKED"
            set_badge(self.badge_week, label, "danger")

        if self.week_type == "holiday":
            set_badge(self.badge_type, "HOLIDAY", "warning")
        elif self.week_type == "exam":
            set_badge(self.badge_type, "EXAM WEEK", "danger")
        elif self.week_type == "event":
            set_badge(self.badge_type, "EVENT", "info")
        else:
            set_badge(self.badge_type, "NORMAL", "neutral")

        if self.week_type == "holiday":
            set_badge(self.badge_data, "NO CLASSES", "neutral")
        elif self.dirty:
            set_badge(self.badge_data, "UNSAVED", "warning")
        elif self.periods:
            set_badge(self.badge_data, "SAVED", "success")
        else:
            set_badge(self.badge_data, "EMPTY", "neutral")

    def _update_banner(self):
        self.banner_state = ""
        self.banner_primary.setVisible(False)
        self.banner.setVisible(False)

        if self.locked:
            self._show_banner(
                "locked",
                "This week is in the past and is locked. "
                "Unlock it to change historical records.",
                "#F8FAFC", theme.BORDER_COLOR, theme.TEXT_SECONDARY,
                "Unlock to Edit",
            )
        elif self.week_type == "holiday":
            label = self.week_meta.get("label", "")
            text = "Holiday week"
            if label:
                text += f" \u00b7 {label}"
            text += ". No classes are scheduled."
            note = self.week_meta.get("note", "")
            if note:
                text += f" {note}"
            self._show_banner(
                "holiday", text,
                "#F5F3FF", "#DDD6FE", "#6D28D9",
                "Week Settings",
            )
        elif self.week_type == "exam":
            label = self.week_meta.get("label", "")
            text = "Exam week"
            if label:
                text += f" \u00b7 {label}"
            text += ". Exam periods and papers can differ by class."
            note = self.week_meta.get("note", "")
            if note:
                text += f" {note}"
            self._show_banner(
                "exam", text,
                "#FFFBEB", "#FDE68A", "#B45309",
                "Week Settings",
            )
        elif self.week_type == "event":
            label = self.week_meta.get("label", "")
            text = "Event week"
            if label:
                text += f" \u00b7 {label}"
            text += "."
            note = self.week_meta.get("note", "")
            if note:
                text += f" {note}"
            self._show_banner(
                "event", text,
                "#EFF6FF", "#BFDBFE", "#1D4ED8",
                "Week Settings",
            )

    def _show_banner(self, state: str, text: str, bg: str, border: str,
                     fg: str, primary: str):
        self.banner_state = state
        self.banner_label.setText(text)
        self.banner.setStyleSheet(f"""
            QFrame#timetableBanner {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
            QFrame#timetableBanner QLabel {{
                color: {fg};
                background: transparent;
                font-weight: 600;
                font-size: 12px;
            }}
        """)
        self.banner_primary.setText(primary)
        self.banner_primary.setVisible(bool(primary))
        self.banner.setVisible(True)

    def _update_actions(self):
        self.btn_save.setEnabled(self.editable)
        self.btn_copy.setEnabled(
            bool(self.periods) and self.week_type != "holiday"
        )
        self.btn_periods.setEnabled(self.editable)
        self.btn_week_settings.setEnabled(not self.locked)

        if self.locked:
            self.btn_save.setToolTip("Unlock this past week before editing.")
        elif self.week_type == "holiday":
            self.btn_save.setToolTip("Holiday weeks have no timetable grid.")
        else:
            self.btn_save.setToolTip("Save this class's timetable for the selected week.")

    # --------------------------------------------------------------- render

    def _render_grid(self):
        self._building = True
        self.table.clearContents()
        self.table.clearSpans()
        self.table.setRowCount(len(db.TIMETABLE_DAYS))
        self.table.setColumnCount(len(self.display_periods) + 1)
        self.table.setHorizontalHeaderLabels(["Weekday"] + [
            f"{period.get('label', '')}\n{period.get('start_time', '')} \u2013 "
            f"{period.get('end_time', '')}"
            for period in self.display_periods
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        for column in range(1, self.table.columnCount()):
            self.table.horizontalHeader().setSectionResizeMode(column, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 132)

        for day, day_name in enumerate(db.TIMETABLE_DAYS):
            self.table.setRowHeight(day, 58)
            day_item = QTableWidgetItem(day_name)
            day_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            day_item.setTextAlignment(Qt.AlignCenter)
            day_item.setBackground(QColor("#F8FAFC"))
            day_item.setForeground(QColor(theme.TEXT_SECONDARY))
            day_item.setFont(theme.font_bold())
            self.table.setItem(day, 0, day_item)

        for column, period in enumerate(self.display_periods, start=1):
            kind = str(period.get("kind", "lesson"))
            if kind == "break":
                for day in range(len(db.TIMETABLE_DAYS)):
                    break_item = QTableWidgetItem("BREAK")
                    break_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                    break_item.setTextAlignment(Qt.AlignCenter)
                    break_item.setBackground(QColor(theme.SURFACE_MUTED))
                    break_item.setForeground(QColor(theme.TEXT_SECONDARY))
                    break_item.setFont(theme.font_bold())
                    self.table.setItem(day, column, break_item)
                continue

            for day in range(len(db.TIMETABLE_DAYS)):
                slot = self.display_slots.get((day, str(period["period_id"])), {})
                subject = str(slot.get("subject", ""))
                item = QTableWidgetItem(subject)
                item.setTextAlignment(Qt.AlignCenter)
                flags = Qt.ItemIsEnabled | Qt.ItemIsSelectable
                if self.editable:
                    flags |= Qt.ItemIsEditable
                    item.setToolTip("Double-click to edit the subject")
                else:
                    item.setToolTip("Past week \u2014 unlock to edit")
                item.setFlags(flags)
                if self.locked:
                    item.setBackground(QColor("#F8FAFC"))
                self.table.setItem(day, column, item)

        if self.editable:
            self.table.setEditTriggers(
                QAbstractItemView.DoubleClicked
                | QAbstractItemView.EditKeyPressed
                | QAbstractItemView.AnyKeyPressed
            )
        else:
            self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)

        self._building = False
        self.table_stack.setCurrentIndex(0)
        self.footer_hint.setVisible(True)
        if self.editable:
            self.footer_hint.setText(
                "Double-click any subject cell to edit it. "
                "Use Period Setup to add, remove or move breaks."
            )
        else:
            self.footer_hint.setText(
                "Past week \u2014 unlock it to make changes. You can still copy it forward."
            )

    def _show_empty_state(self):
        holiday = self.week_type == "holiday"
        if holiday:
            self._show_holiday_state()
            return
        self.empty_state = "locked_empty" if self.locked else "empty"
        self.empty_icon.setText("\U0001f5d3\ufe0f")
        self.empty_title.setText("No timetable saved")
        if self.locked:
            message = (
                "This past week has no timetable record. Unlock it if you need to "
                "reconstruct the historical schedule."
            )
            self.empty_primary.setText("Unlock to Edit")
            self.empty_secondary.setVisible(False)
        else:
            message = (
                f"Class {self.current_class} has no timetable for this week. "
                "Start with the standard bell schedule, or browse a saved week to copy."
            )
            self.empty_primary.setText("Use Default Schedule")
            latest = db.get_latest_timetable_week_for_class(
                self.current_class, self.week_start
            )
            if latest:
                self.empty_secondary.setText(
                    f"Copy {short_week_heading(latest)} Here"
                )
                self.empty_secondary.setVisible(True)
            else:
                self.empty_secondary.setText("Browse Saved Weeks")
                self.empty_secondary.setVisible(True)
        self.empty_msg.setText(message)
        self._building = True
        self.table.clearContents()
        self.table.clearSpans()
        self.table.setRowCount(0)
        self._building = False
        self.table_stack.setCurrentIndex(1)
        self.footer_hint.setVisible(False)

    def _show_holiday_state(self):
        self.empty_state = "holiday_locked" if self.locked else "holiday"
        self.empty_icon.setText("\U0001f334")
        self.empty_title.setText("Holiday Week")
        label = self.week_meta.get("label", "")
        note = self.week_meta.get("note", "")
        message = "No classes are scheduled"
        if label:
            message += f" for {label}"
        message += "."
        if note:
            message += f" {note}"
        has_data = bool(db.get_timetable_classes_for_week(self.week_start))
        if has_data:
            message += (
                " The existing timetable data is preserved but hidden; change the "
                "week back to Normal to see it."
            )
        self.empty_msg.setText(message)
        if self.locked:
            self.empty_primary.setText("Unlock to Edit")
        else:
            self.empty_primary.setText("Week Settings")
        self.empty_secondary.setVisible(False)
        self._building = True
        self.table.clearContents()
        self.table.clearSpans()
        self.table.setRowCount(0)
        self._building = False
        self.table_stack.setCurrentIndex(1)
        self.footer_hint.setVisible(False)

    # -------------------------------------------------------------- actions

    def _on_item_changed(self, item: QTableWidgetItem):
        if self._building or not self.editable:
            return
        if self.table.column(item) == 0:
            return
        if not self.dirty:
            self.dirty = True
            self._update_badges()
            self._update_actions()
            self.footer_hint.setText(
                "Unsaved changes \u2014 press Save to publish this timetable."
            )

    def _save_week(self, silent: bool = False) -> bool:
        if not self.editable:
            return False
        slots: Dict[Tuple[int, str], Dict] = {}
        for column, period in enumerate(self.display_periods, start=1):
            if str(period.get("kind", "lesson")) == "break":
                continue
            period_id = str(period["period_id"])
            for day in range(len(db.TIMETABLE_DAYS)):
                item = self.table.item(day, column)
                subject = item.text().strip() if item else ""
                if not subject:
                    continue
                previous = self.display_slots.get((day, period_id), {})
                slots[(day, period_id)] = {
                    "subject": subject,
                    "staff_id": str(previous.get("staff_id", "")),
                }
        try:
            if not self.periods:
                db.replace_timetable_periods(
                    self.week_start, self.current_class, self.display_periods
                )
            db.save_timetable_slots(self.week_start, self.current_class, slots)
        except Exception as exc:
            if not silent:
                QMessageBox.warning(
                    self, "Save Timetable", f"Could not save the timetable:\n{exc}"
                )
            return False
        self.slots = slots
        self.display_slots = dict(slots)
        self.dirty = False
        if silent:
            self._update_badges()
            self._update_actions()
        else:
            self._load_week()
            self._flash(f"Class {self.current_class} timetable saved.")
        return True

    def _start_default(self):
        answer = QMessageBox.question(
            self,
            "Use Default Schedule",
            f"Create the standard Monday\u2013Friday timetable for Class "
            f"{self.current_class}?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        periods = db.default_timetable_periods()
        db.replace_timetable_periods(self.week_start, self.current_class, periods)
        db.save_timetable_slots(
            self.week_start,
            self.current_class,
            db.default_timetable_slots(periods),
        )
        self._load_week()
        self._flash("Default timetable created. Review the subjects and save any edits.")

    def _open_copy_dialog(self):
        if not self.periods or self.week_type == "holiday":
            return
        if self.dirty and not self._confirm_dirty():
            return
        source = self.week_start
        source_date = date.fromisoformat(source)
        candidate = (source_date + timedelta(days=7)).isoformat()
        current = db.current_school_week_start()
        default_target = candidate if candidate >= current else current

        dialog = CopyTimetableDialog(source, default_target, self.current_class, self)
        if dialog.exec() != QDialog.Accepted:
            return

        target = dialog.target_week
        scope = dialog.scope
        target_meta = db.get_timetable_week(target)
        if target_meta and target_meta.get("week_type") == "holiday":
            answer = QMessageBox.question(
                self,
                "Holiday Target",
                f"{week_heading(target)} is marked as a Holiday. "
                "Change it to Normal and copy the timetable?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
            db.save_timetable_week_meta(target, "normal", "", "")

        target_slots = db.get_timetable_slots(target, self.current_class)
        if scope == "week":
            has_target_data = db.timetable_week_has_data(target, self.current_class)
            selection_name = f"the full schedule for Class {self.current_class}"
        elif scope == "subject":
            subject = dialog.subject
            has_target_data = any(
                slot.get("subject", "").strip() == subject
                for slot in target_slots.values()
            )
            selection_name = f"{subject} in Class {self.current_class}"
        else:
            day_index = dialog.day_index
            has_target_data = any(day == day_index for day, _period in target_slots)
            selection_name = f"Class {self.current_class} on {db.TIMETABLE_DAYS[day_index]}"
        if has_target_data:
            if scope == "week":
                copy_summary = (
                    f"Copy the whole timetable for Class {self.current_class} from "
                    f"{week_heading(source)} to {week_heading(target)}?"
                )
                replacement_summary = (
                    "The entire destination timetable for this class will be replaced, "
                    "including all subjects and days."
                )
            elif scope == "subject":
                copy_summary = (
                    f"Copy {dialog.subject} from {week_heading(source)} to "
                    f"{week_heading(target)} for Class {self.current_class}?"
                )
                replacement_summary = (
                    "Existing matching subject entries in the destination will be replaced. "
                    "Other subjects and days will stay unchanged."
                )
            else:
                day_name = db.TIMETABLE_DAYS[dialog.day_index]
                copy_summary = (
                    f"Copy Class {self.current_class}’s {day_name} schedule from "
                    f"{week_heading(source)} to {week_heading(target)}?"
                )
                replacement_summary = (
                    "The existing schedule for this class on that day will be replaced. "
                    "Other days will stay unchanged."
                )
            answer = QMessageBox.question(
                self,
                "Confirm Timetable Copy",
                f"{copy_summary}\n\n{week_heading(target)} already has entries for "
                f"{selection_name}. {replacement_summary}",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return

        if scope == "week":
            result = db.copy_timetable_week(source, target, "class", self.current_class)
        else:
            result = db.copy_timetable_selection(
                source, target, self.current_class, scope,
                subject=dialog.subject, day_index=dialog.day_index,
            )
        self._navigate_to_week(target)
        count = len(result["copied"])
        if count:
            if scope == "week":
                selection = f"the whole timetable for Class {self.current_class}"
            elif scope == "subject":
                selection = f"{dialog.subject} for Class {self.current_class}"
            else:
                selection = f"Class {self.current_class} on {db.TIMETABLE_DAYS[dialog.day_index]}"
            self._flash(
                f"Copied {selection} from {short_week_heading(source)} "
                f"into {short_week_heading(target)}."
            )
        else:
            self._flash("No matching timetable entries were found to copy.")

    def _open_period_setup(self):
        if not self.editable:
            return
        dialog = PeriodSetupDialog(
            self.week_start, self.current_class, self.display_periods, self
        )
        if dialog.exec() != QDialog.Accepted:
            return
        db.replace_timetable_periods(
            self.week_start, self.current_class, dialog.result_periods
        )
        applied = []
        if dialog.apply_classes:
            applied = db.apply_timetable_structure(
                self.week_start,
                self.current_class,
                self.week_start,
                dialog.apply_classes,
            )
        self._load_week()
        text = f"Class {self.current_class} bell schedule updated."
        if applied:
            text += f" Structure applied to {len(applied)} other class(es)."
        self._flash(text)

    def _open_week_settings(self):
        if self.locked:
            return
        meta = db.get_timetable_week(self.week_start) or {
            "week_start": self.week_start,
            "week_type": "normal",
            "label": "",
            "note": "",
        }
        dialog = WeekSettingsDialog(meta, self)
        if dialog.exec() != QDialog.Accepted:
            return
        week_type, label, note = dialog.values()
        if week_type in ("exam", "event") and not label:
            label = WEEK_TYPE_LABELS[week_type]
        if week_type == "holiday":
            has_data = bool(db.get_timetable_classes_for_week(self.week_start))
            if has_data:
                answer = QMessageBox.question(
                    self,
                    "Mark as Holiday",
                    "This week already has timetable data. It will be kept but hidden "
                    "while the week is a Holiday. Continue?",
                    QMessageBox.Yes | QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    return
        db.save_timetable_week_meta(self.week_start, week_type, label, note)
        self._load_week()
        self._flash(f"Week settings saved \u2014 {WEEK_TYPE_LABELS.get(week_type, week_type)}.")

    def _unlock_week(self):
        answer = QMessageBox.warning(
            self,
            "Unlock Past Week",
            "This week is in the past. Editing it will change historical timetable "
            "records for the whole school.\n\nUnlock it for this session?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.unlocked_weeks.add(self.week_start)
        self._load_week()
        self._flash("Past week unlocked. It will lock again when you leave this week.")

    def _relock_week(self):
        if self.dirty and not self._confirm_dirty():
            return
        self.unlocked_weeks.discard(self.week_start)
        self._load_week()
        self._flash("Week locked again.")

    def _browse_weeks(self):
        if self.dirty and not self._confirm_dirty():
            return
        dialog = BrowseWeeksDialog(self)
        if dialog.exec() == QDialog.Accepted and dialog.selected_week:
            self._navigate_to_week(dialog.selected_week)

    def _confirm_dirty(self) -> bool:
        if not self.dirty:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Unsaved Changes")
        box.setText("Save your timetable changes before leaving this week?")
        save_btn = box.addButton("Save", QMessageBox.AcceptRole)
        discard_btn = box.addButton("Discard", QMessageBox.DestructiveRole)
        box.addButton(QMessageBox.Cancel)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_btn:
            return self._save_week()
        if clicked is discard_btn:
            self.dirty = False
            return True
        return False

    def prepare_to_leave(self) -> bool:
        """Ask before discarding edits when the user leaves the timetable page."""
        return self._confirm_dirty()

    # ----------------------------------------------------------- navigation

    def _shift_week(self, days: int):
        target = (date.fromisoformat(self.week_start) + timedelta(days=days)).isoformat()
        self._navigate_to_week(target)

    def _go_this_week(self):
        self._navigate_to_week(db.current_school_week_start())

    def _navigate_to_week(self, week_start: str) -> bool:
        if week_start == self.week_start:
            self._load_week()
            return True
        if self.dirty and not self._confirm_dirty():
            self._sync_nav_controls()
            return False
        if self.week_start in self.unlocked_weeks:
            self.unlocked_weeks.discard(self.week_start)
        self.week_start = week_start
        self._load_week()
        return True

    def _on_jump_changed(self, qdate: QDate):
        if self._syncing_jump:
            return
        chosen = date.fromisoformat(qdate.toString("yyyy-MM-dd"))
        monday = (chosen - timedelta(days=chosen.weekday())).isoformat()
        if monday != self.week_start:
            if not self._navigate_to_week(monday):
                return
        self._sync_nav_controls()

    def _on_class_changed(self, _index: int):
        new_class = self.class_combo.currentText().replace("Class ", "").strip()
        if new_class == self.current_class:
            return
        if self.dirty and not self._confirm_dirty():
            self.class_combo.blockSignals(True)
            self.class_combo.setCurrentText(f"Class {self.current_class}")
            self.class_combo.blockSignals(False)
            return
        self.current_class = new_class
        self._load_week()

    # ------------------------------------------------------ banner/empty UI

    def _on_banner_primary(self):
        if self.banner_state == "locked":
            self._unlock_week()
        elif self.banner_state in ("holiday", "exam", "event"):
            self._open_week_settings()

    def _on_empty_primary(self):
        if self.empty_state in ("locked_empty", "holiday_locked"):
            self._unlock_week()
        elif self.empty_state == "holiday":
            self._open_week_settings()
        else:
            self._start_default()

    def _on_empty_secondary(self):
        latest = db.get_latest_timetable_week_for_class(
            self.current_class, self.week_start
        )
        if latest:
            answer = QMessageBox.question(
                self,
                "Copy Latest Timetable",
                f"Copy {week_heading(latest)} into this week for Class "
                f"{self.current_class}?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
            db.copy_timetable_week(
                latest, self.week_start, "class", self.current_class
            )
            self._load_week()
            self._flash(f"Copied {short_week_heading(latest)} into this week.")
        else:
            self._browse_weeks()

    # -------------------------------------------------------------- feedback

    def _flash(self, message: str):
        self.feedback_label.setText(message)
        self.feedback_label.setStyleSheet(
            f"color: {theme.SECONDARY}; font-size: 11.5px; background: transparent;"
        )
        self.feedback_label.setVisible(True)
        QTimer.singleShot(4000, self.feedback_label.hide)

    def hideEvent(self, event):
        self.unlocked_weeks.clear()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if self._ready:
            self._load_week()

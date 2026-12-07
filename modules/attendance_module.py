"""
Attendance Module for School Management System.
Redesigned with date navigators, attendance statistics, and modern table cells.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QComboBox, QMessageBox, QRadioButton, QButtonGroup,
)
from PySide6.QtCore import Qt, Signal
import core.theme as theme
import core.database as db
from core.widgets import ModernCard, PageHeader, PaginationBar
from datetime import date, timedelta


class AttendanceView(QWidget):
    back_requested = Signal()

    def __init__(self, parent=None, register_type: str = "students"):
        super().__init__(parent)
        self.is_staff_register = register_type.lower() == "staff"
        self.current_date = date.today()
        self.attendance_records = []
        self.attendance_status = {}
        self.status_radios = {}
        self.init_ui()

    def init_ui(self):
        theme.apply_page_background(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(18)

        # Header Bar
        header = PageHeader(
            "Daily Staff Attendance Register" if self.is_staff_register else "Daily Student Attendance Register",
            "Mark each staff member Present, Absent, or on Leave" if self.is_staff_register
            else "Mark each student Present, Absent, or on Leave by class"
        )
        btn_all_present = theme.create_outline_button("✓ Mark All Present")
        btn_all_present.setFixedHeight(38)
        btn_all_present.clicked.connect(self.mark_all_present)
        header.add_action(btn_all_present)

        btn_save = theme.create_primary_button("💾 Save Register")
        btn_save.setFixedHeight(38)
        btn_save.clicked.connect(self.save_attendance)
        header.add_action(btn_save)

        layout.addWidget(header)

        # Controls & Navigation Card
        ctrl_card = ModernCard()
        ctrl_lay = QHBoxLayout(ctrl_card)
        ctrl_lay.setContentsMargins(20, 12, 20, 12)
        ctrl_lay.setSpacing(14)

        cls_lbl = QLabel("Class Grade:")
        cls_lbl.setFont(theme.font_bold())
        self.class_label = cls_lbl
        if not self.is_staff_register:
            ctrl_lay.addWidget(cls_lbl)

        self.class_selector = QComboBox()
        self.class_selector.addItems([f"Class {i}" for i in range(1, 11)])
        self.class_selector.currentIndexChanged.connect(self.load_attendance)
        if not self.is_staff_register:
            ctrl_lay.addWidget(self.class_selector)

        ctrl_lay.addSpacing(10)

        # Date Navigation
        btn_prev = theme.create_outline_button("◀ Prev")
        btn_prev.setFixedHeight(34)
        btn_prev.clicked.connect(self.prev_day)
        ctrl_lay.addWidget(btn_prev)

        self.date_lbl = QLabel(self.current_date.strftime("%A, %d %B %Y"))
        self.date_lbl.setFont(theme.font_bold())
        self.date_lbl.setStyleSheet(f"color: {theme.PRIMARY}; padding: 0 10px; font-size: 13px;")
        ctrl_lay.addWidget(self.date_lbl)

        btn_next = theme.create_outline_button("Next ▶")
        btn_next.setFixedHeight(34)
        btn_next.clicked.connect(self.next_day)
        ctrl_lay.addWidget(btn_next)

        btn_today = theme.create_secondary_button("Today")
        btn_today.setFixedHeight(34)
        btn_today.clicked.connect(self.goto_today)
        ctrl_lay.addWidget(btn_today)

        ctrl_lay.addStretch()

        # Stats Badge
        self.stats_lbl = QLabel("Present: 0 | Absent: 0")
        self.stats_lbl.setFont(theme.font_small())
        self.stats_lbl.setStyleSheet(f"""
            background-color: {theme.SURFACE_MUTED};
            color: {theme.TEXT_PRIMARY};
            border-radius: 6px;
            padding: 6px 12px;
            font-weight: 700;
        """)
        ctrl_lay.addWidget(self.stats_lbl)

        layout.addWidget(ctrl_card)

        # Attendance Table Card
        table_card = ModernCard()
        t_lay = QVBoxLayout(table_card)
        t_lay.setContentsMargins(16, 16, 16, 16)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Admission #", "Student Full Name", "Father Name", "Present | Absent | Leave"])
        theme.format_table(self.table, 46)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)

        a_hdr = self.table.horizontalHeader()
        a_hdr.setSectionResizeMode(0, QHeaderView.Interactive)
        a_hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        a_hdr.setSectionResizeMode(2, QHeaderView.Interactive)
        a_hdr.setSectionResizeMode(3, QHeaderView.Interactive)
        self.table.setColumnWidth(0, 125)
        self.table.setColumnWidth(2, 180)
        self.table.setColumnWidth(3, 340)
        t_lay.addWidget(self.table)

        self.attendance_pager = PaginationBar(50, "records")
        self.attendance_pager.page_changed.connect(self._render_attendance_page)
        t_lay.addWidget(self.attendance_pager)

        layout.addWidget(table_card)

        self.load_attendance()

    def prev_day(self):
        self.current_date -= timedelta(days=1)
        self.update_date_label()
        self.load_attendance()

    def next_day(self):
        self.current_date += timedelta(days=1)
        self.update_date_label()
        self.load_attendance()

    def goto_today(self):
        self.current_date = date.today()
        self.update_date_label()
        self.load_attendance()

    def update_date_label(self):
        self.date_lbl.setText(self.current_date.strftime("%A, %d %B %Y"))

    def load_attendance(self, *_args):
        date_str = self.current_date.isoformat()
        if self.is_staff_register:
            self.attendance_records = [
                staff for staff in db.get_all_staff()
                if str(staff.status).upper() == "ACTIVE"
            ]
            existing_att = db.get_staff_attendance_for_date(date_str)
            self.table.setHorizontalHeaderLabels(
                ["Staff ID", "Staff Name", "Department", "Present | Absent | Leave"]
            )
            self.attendance_pager.item_label = "staff members"
        else:
            cls = self.class_selector.currentText().replace("Class ", "")
            self.attendance_records = [
                student for student in db.get_all_students()
                if student.class_name == cls and str(student.status).upper() == "ENROLLED"
            ]
            existing_att = db.get_attendance_for_class(date_str, cls)
            self.table.setHorizontalHeaderLabels(
                ["Admission #", "Student Full Name", "Father Name", "Present | Absent | Leave"]
            )
            self.attendance_pager.item_label = "students"

        self.attendance_status = {}
        for record in self.attendance_records:
            record_id = record.staff_id if self.is_staff_register else record.admission_no
            status = existing_att.get(record_id, "UNMARKED")
            self.attendance_status[record_id] = str(status).upper()

        self.attendance_pager.reset()
        self._render_attendance_page()

    def _render_attendance_page(self, _page=None):
        records = self.attendance_records
        self.attendance_pager.set_total(len(records))
        page_size = self.attendance_pager.page_size
        start = self.attendance_pager.page * page_size
        page_rows = records[start:start + page_size]

        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(len(page_rows))
        self.status_radios = {}

        for row, record in enumerate(page_rows):
            record_id = record.staff_id if self.is_staff_register else record.admission_no
            full_name = record.get_full_name()
            secondary = record.staff_type if self.is_staff_register else record.father_name
            item_adm = QTableWidgetItem(record_id)
            item_adm.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 0, item_adm)
            self.table.setItem(row, 1, QTableWidgetItem(full_name))
            self.table.setItem(row, 2, QTableWidgetItem(secondary))

            status = self.attendance_status.get(record_id, "UNMARKED")
            cell = QWidget()
            options_lay = QHBoxLayout(cell)
            options_lay.setContentsMargins(8, 0, 4, 0)
            options_lay.setSpacing(12)
            group = QButtonGroup(cell)
            group.setExclusive(True)
            radios = {}
            selected_status = "PRESENT" if status == "LATE" else status
            for label, value in (("Present", "PRESENT"), ("Absent", "ABSENT"), ("Leave", "LEAVE")):
                radio = QRadioButton(label)
                radio.setStyleSheet(
                    f"QRadioButton {{ color: {theme.TEXT_PRIMARY}; spacing: 5px; }}"
                    f"QRadioButton:checked {{ color: {theme.PRIMARY}; font-weight: 700; }}"
                    f"QRadioButton::indicator {{ width: 15px; height: 15px; "
                    "border: 2px solid #94A3B8; border-radius: 8px; background: white; }"
                    f"QRadioButton::indicator:checked {{ border-color: {theme.PRIMARY}; "
                    f"background-color: {theme.PRIMARY}; }}"
                )
                radio.setChecked(selected_status == value)
                radio.toggled.connect(
                    lambda checked, rid=record_id, selected=value:
                    self._on_attendance_status_changed(rid, selected) if checked else None
                )
                group.addButton(radio)
                options_lay.addWidget(radio)
                radios[value] = radio

            options_lay.addStretch(1)
            self.status_radios[record_id] = radios
            self.table.setCellWidget(row, 3, cell)
        self.table.setUpdatesEnabled(True)
        self.update_stats()

    def _on_attendance_status_changed(self, record_id: str, status: str):
        self.attendance_status[record_id] = status
        self.update_stats()

    def update_stats(self):
        p_count = a_count = l_count = 0
        for status in self.attendance_status.values():
            if status in ("PRESENT", "LATE"):
                p_count += 1
            elif status == "ABSENT":
                a_count += 1
            elif status == "LEAVE":
                l_count += 1
        total = len(self.attendance_status)
        marked = sum(1 for status in self.attendance_status.values() if status != "UNMARKED")
        rate = (p_count / total * 100) if total > 0 else 0
        self.stats_lbl.setText(
            f"Marked: {marked}/{total}  |  Present: {p_count} "
            f"({rate:.1f}%)  |  Absent: {a_count}  |  Leave: {l_count}"
        )

    def mark_all_present(self):
        for record_id in self.attendance_status:
            self.attendance_status[record_id] = "PRESENT"
        for radios in self.status_radios.values():
            radios["PRESENT"].setChecked(True)
        self.update_stats()

    def save_attendance(self):
        date_str = self.current_date.isoformat()
        register_type = "staff" if self.is_staff_register else "students"
        db.save_attendance_register(date_str, register_type, self.attendance_status)
        count = sum(1 for status in self.attendance_status.values() if status != "UNMARKED")
        register_name = "staff" if self.is_staff_register else self.class_selector.currentText()

        QMessageBox.information(
            self, "Attendance Saved",
            f"Saved {count} marked {register_name} attendance records for {date_str}."
        )

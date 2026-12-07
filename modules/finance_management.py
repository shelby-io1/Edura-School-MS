"""
Finance & Payroll Module for School Management System.
Redesigned with ModernCard containers, StatusBadge chips, and financial KPI metrics.
"""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QTableWidget, QTableWidgetItem, QHeaderView, QComboBox, QDoubleSpinBox, QSpinBox, QLineEdit, QDialog, QFormLayout, QMessageBox, QStackedWidget, QDateEdit
from PySide6.QtGui import QFont
from PySide6.QtCore import Qt, Signal, QDate
import core.theme as theme
import core.database as db
from core.widgets import ModernCard, StatusBadge, MetricCard, PageHeader, PaginationBar
from datetime import date


class TransactionEntryDialog(QDialog):
    """Captures the details needed to record a payment already received or sent."""

    def __init__(self, title: str, amount: float, amount_label: str,
                 amount_editable: bool = True, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(12)
        self.amount_input = QDoubleSpinBox()
        self.amount_input.setRange(0.01, 1000000000)
        self.amount_input.setDecimals(2)
        self.amount_input.setValue(max(0.01, float(amount)))
        self.amount_input.setEnabled(amount_editable)
        form.addRow(amount_label, self.amount_input)

        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("dd MMM yyyy")
        self.date_input.setDate(QDate.currentDate())
        form.addRow("Transaction date:", self.date_input)

        self.method_input = QComboBox()
        self.method_input.addItems(["Cash", "Bank Transfer", "Cheque", "Online", "Other"])
        form.addRow("Payment method:", self.method_input)

        self.reference_input = QLineEdit()
        self.reference_input.setPlaceholderText("Receipt, cheque, or transfer reference (optional)")
        form.addRow("Reference:", self.reference_input)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = theme.create_outline_button("Cancel")
        cancel.clicked.connect(self.reject)
        save = theme.create_primary_button("Record Transaction")
        save.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def values(self):
        return (
            self.amount_input.value(),
            self.date_input.date().toString("yyyy-MM-dd"),
            self.method_input.currentText(),
            self.reference_input.text().strip(),
        )


class FinanceManagementView(QWidget):
    back_requested = Signal()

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

        self.ledger_widget = self.create_fee_ledger_view()
        self.stack.addWidget(self.ledger_widget)

        self.config_widget = self.create_fee_config_view()
        self.stack.addWidget(self.config_widget)

        self.payroll_widget = self.create_payroll_view()
        self.stack.addWidget(self.payroll_widget)

        self.pnl_widget = self.create_pnl_view()
        self.stack.addWidget(self.pnl_widget)

        self.stack.setCurrentIndex(0)

    def set_sub_view(self, sub_route: str):
        sub = sub_route.lower().strip()
        if sub in ("hub", "overview", ""):
            self.stack.setCurrentIndex(0)
        elif sub in ("ledger", "fees"):
            self.open_fee_ledger()
        elif sub in ("config", "rates", "structure"):
            self.open_fee_config()
        elif sub in ("payroll", "salaries"):
            self.open_payroll()
        elif sub in ("pnl", "surplus", "summary"):
            self.open_pnl()

    # --- 1. HUB VIEW ---
    def create_hub_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(24)

        header = PageHeader(
            "Finance & Institutional Accounts",
            "Student fee collection, billing rates, staff payroll disbursements, and institutional cash flow"
        )
        layout.addWidget(header)

        tiles_lay = QHBoxLayout()
        tiles_lay.setSpacing(20)

        c1 = self.create_fin_tile(
            "Student Fee Ledger",
            "Track monthly tuition dues, mark receipt payments, and generate challan slips.",
            "💳", theme.PRIMARY, self.open_fee_ledger
        )
        c2 = self.create_fin_tile(
            "Fee Structure Rates",
            "Configure standard tuition, computer lab, sports, and maintenance fees.",
            "⚙️", theme.SECONDARY, self.open_fee_config
        )
        c3 = self.create_fin_tile(
            "Staff Payroll Slips",
            "Disburse faculty salaries and generate official monthly salary slips.",
            "💵", "#8B5CF6", self.open_payroll
        )
        c4 = self.create_fin_tile(
            "Financial Dashboard",
            "Live institutional income vs expenditure and net operating surplus margins.",
            "📈", theme.WARNING, self.open_pnl
        )

        tiles_lay.addWidget(c1)
        tiles_lay.addWidget(c2)
        tiles_lay.addWidget(c3)
        tiles_lay.addWidget(c4)
        layout.addLayout(tiles_lay)

        layout.addStretch()
        return widget

    def create_fin_tile(self, title: str, desc: str, icon: str, color_hex: str, callback) -> ModernCard:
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

    # --- 2. FEE LEDGER VIEW ---
    def create_fee_ledger_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(18)

        bar_card = ModernCard()
        b_lay = QHBoxLayout(bar_card)
        b_lay.setContentsMargins(20, 12, 20, 12)
        b_lay.setSpacing(14)

        cls_lbl = QLabel("Class Grade:")
        cls_lbl.setFont(theme.font_bold())
        b_lay.addWidget(cls_lbl)

        self.ledger_class_selector = QComboBox()
        self.ledger_class_selector.addItems([f"Class {i}" for i in range(1, 11)])
        self.ledger_class_selector.currentIndexChanged.connect(self._on_ledger_class_changed)
        b_lay.addWidget(self.ledger_class_selector)

        month_lbl = QLabel("Billing Month:")
        month_lbl.setFont(theme.font_bold())
        b_lay.addWidget(month_lbl)
        self.ledger_month_edit = QDateEdit()
        self.ledger_month_edit.setCalendarPopup(True)
        self.ledger_month_edit.setDisplayFormat("MMMM yyyy")
        self.ledger_month_edit.setDate(QDate.currentDate())
        self.ledger_month_edit.dateChanged.connect(self._on_ledger_class_changed)
        b_lay.addWidget(self.ledger_month_edit)

        b_lay.addStretch()
        self.btn_issue_vouchers = theme.create_primary_button("Generate Monthly Vouchers")
        self.btn_issue_vouchers.clicked.connect(self.issue_monthly_vouchers)
        b_lay.addWidget(self.btn_issue_vouchers)
        layout.addWidget(bar_card)

        header = PageHeader(
            "Class Fee Collection Ledger",
            "Issued vouchers, recorded payments, and outstanding balances",
        )
        layout.addWidget(header)

        table_card = ModernCard()
        t_lay = QVBoxLayout(table_card)
        t_lay.setContentsMargins(16, 16, 16, 16)

        self.ledger_table = QTableWidget(0, 7)
        self.ledger_table.setHorizontalHeaderLabels([
            "Adm #", "Student Name", "Billed (PKR)", "Paid (PKR)",
            "Balance (PKR)", "Status", "Actions"
        ])
        theme.format_table(self.ledger_table, 46)
        self.ledger_table.setEditTriggers(QTableWidget.NoEditTriggers)

        l_hdr = self.ledger_table.horizontalHeader()
        l_hdr.setSectionResizeMode(0, QHeaderView.Interactive)
        l_hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        l_hdr.setSectionResizeMode(2, QHeaderView.Interactive)
        l_hdr.setSectionResizeMode(3, QHeaderView.Interactive)
        l_hdr.setSectionResizeMode(4, QHeaderView.Interactive)
        l_hdr.setSectionResizeMode(5, QHeaderView.Interactive)
        l_hdr.setSectionResizeMode(6, QHeaderView.Interactive)
        self.ledger_table.setColumnWidth(0, 125)
        for col in (2, 3, 4):
            self.ledger_table.setColumnWidth(col, 120)
        self.ledger_table.setColumnWidth(5, 125)
        self.ledger_table.setColumnWidth(6, 210)
        t_lay.addWidget(self.ledger_table)

        self.ledger_pager = PaginationBar(50, "students")
        self.ledger_pager.page_changed.connect(self._render_fee_ledger_page)
        t_lay.addWidget(self.ledger_pager)

        layout.addWidget(table_card)
        return widget

    def _on_ledger_class_changed(self, *_args):
        self.reload_fee_ledger(reset_page=True)

    def open_fee_ledger(self):
        self.reload_fee_ledger(reset_page=True)
        self.stack.setCurrentIndex(1)

    def reload_fee_ledger(self, reset_page=True):
        cls = self.ledger_class_selector.currentText().replace("Class ", "")
        self.ledger_month_key = self.ledger_month_edit.date().toString("yyyy_MM")
        self.ledger_records = db.get_fee_ledger_for_class_month(
            cls, self.ledger_month_key
        )

        if reset_page:
            self.ledger_pager.reset()
        self._render_fee_ledger_page()

    def _render_fee_ledger_page(self, _page=None):
        records = getattr(self, "ledger_records", [])
        self.ledger_pager.set_total(len(records))
        page_size = self.ledger_pager.page_size
        start = self.ledger_pager.page * page_size
        page_rows = records[start:start + page_size]

        self.ledger_table.setUpdatesEnabled(False)
        self.ledger_table.setRowCount(len(page_rows))
        for row, record in enumerate(page_rows):
            item_adm = QTableWidgetItem(record["admission_no"])
            item_adm.setTextAlignment(Qt.AlignCenter)
            self.ledger_table.setItem(row, 0, item_adm)
            self.ledger_table.setItem(row, 1, QTableWidgetItem(record["full_name"]))
            for col, key in ((2, "billed_amount"), (3, "paid_amount"), (4, "balance")):
                amount = record[key]
                value = "—" if col == 2 and record["voucher_id"] is None else f"Rs. {amount:,.2f}"
                self.ledger_table.setItem(row, col, QTableWidgetItem(value))

            badge = StatusBadge.from_status(record["status"])
            self.ledger_table.setCellWidget(row, 5, theme.create_cell_widget(badge))
            action_buttons = []
            if record["voucher_id"] is not None and record["balance"] > 0.005:
                btn_pay = theme.create_table_button("Record Payment", "primary")
                btn_pay.clicked.connect(
                    lambda _, r=dict(record): self.record_fee_payment_for(r)
                )
                action_buttons.append(btn_pay)
            if record["voucher_id"] is not None and record["paid_amount"] > 0:
                btn_history = theme.create_table_button("Payment History", "outline")
                btn_history.clicked.connect(
                    lambda _, r=dict(record): self.show_fee_payment_history(r)
                )
                action_buttons.append(btn_history)
            if not action_buttons:
                action_buttons.append(QLabel("Generate voucher to bill"))
            self.ledger_table.setCellWidget(
                row, 6, theme.create_cell_widget(*action_buttons)
            )
        self.ledger_table.setUpdatesEnabled(True)

    def issue_monthly_vouchers(self):
        cls = self.ledger_class_selector.currentText().replace("Class ", "")
        result = db.create_fee_vouchers_for_class(cls, self.ledger_month_key)
        self.reload_fee_ledger(reset_page=False)
        QMessageBox.information(
            self, "Monthly Vouchers",
            f"Created {result['created']} voucher(s) for Class {cls}. "
            f"{result['existing']} already existed and were left unchanged.",
        )

    def record_fee_payment_for(self, record: dict):
        dialog = TransactionEntryDialog(
            f"Record Fee Payment — {record['admission_no']}",
            record["balance"], "Payment amount (PKR):", parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        amount, paid_at, method, reference = dialog.values()
        try:
            db.record_fee_payment(
                record["voucher_id"], amount, paid_at, method, reference
            )
        except Exception as exc:
            QMessageBox.warning(self, "Payment Not Recorded", str(exc))
            return
        self.reload_fee_ledger(reset_page=False)

    def show_fee_payment_history(self, record: dict):
        payments = db.get_fee_payments(record["voucher_id"])
        details = "\n".join(
            f"{item['paid_at']} · Rs. {item['amount']:,.2f} · {item['method']}"
            + (f" · Ref: {item['reference']}" if item["reference"] else "")
            for item in payments
        ) or "No payment transactions recorded."
        QMessageBox.information(
            self, f"Payments — {record['admission_no']}", details
        )

    # --- 3. FEE CONFIG VIEW ---
    def create_fee_config_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(18)

        header = PageHeader("School Fee Structure & Rate Policies", "Define standard monthly tuition, lab, and sports rates")
        layout.addWidget(header)

        card = ModernCard()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(35, 30, 35, 30)

        form = QFormLayout()
        form.setSpacing(16)

        self.spin_tuition = QDoubleSpinBox()
        self.spin_tuition.setRange(0, 100000)
        form.addRow("Standard Tuition Fee (PKR):", self.spin_tuition)

        self.spin_itlab = QDoubleSpinBox()
        self.spin_itlab.setRange(0, 50000)
        form.addRow("IT & Computer Lab Fee (PKR):", self.spin_itlab)

        self.spin_sports = QDoubleSpinBox()
        self.spin_sports.setRange(0, 50000)
        form.addRow("Sports & Extra-Curricular (PKR):", self.spin_sports)

        self.spin_utilities = QDoubleSpinBox()
        self.spin_utilities.setRange(0, 50000)
        form.addRow("Campus Maintenance & Utilities (PKR):", self.spin_utilities)

        self.spin_late = QDoubleSpinBox()
        self.spin_late.setRange(0, 10000)
        form.addRow("Late Fee Fine (PKR):", self.spin_late)

        self.spin_due_day = QSpinBox()
        self.spin_due_day.setRange(1, 28)
        form.addRow("Monthly Due Day (Day of Month):", self.spin_due_day)

        self.input_bank = QLineEdit()
        form.addRow("Bank & Account Information:", self.input_bank)

        card_layout.addLayout(form)

        btn_save = theme.create_primary_button("Save Billing Policies")
        btn_save.setFixedHeight(42)
        btn_save.clicked.connect(self.save_fee_config)
        card_layout.addWidget(btn_save)

        layout.addWidget(card)
        return widget

    def open_fee_config(self):
        self.spin_tuition.setValue(float(db.get_app_data("fee_tuition", "5000")))
        self.spin_itlab.setValue(float(db.get_app_data("fee_itlab", "1000")))
        self.spin_sports.setValue(float(db.get_app_data("fee_sports", "800")))
        self.spin_utilities.setValue(float(db.get_app_data("fee_utilities", "700")))
        self.spin_late.setValue(float(db.get_app_data("fee_lateFee", "200")))
        self.spin_due_day.setValue(int(db.get_app_data("fee_dueDay", "10")))
        self.input_bank.setText(db.get_app_data("fee_bankDetails", "HBL Campus Account - 0022-4455"))
        self.stack.setCurrentIndex(2)

    def save_fee_config(self):
        db.save_app_data("fee_tuition", str(self.spin_tuition.value()))
        db.save_app_data("fee_itlab", str(self.spin_itlab.value()))
        db.save_app_data("fee_sports", str(self.spin_sports.value()))
        db.save_app_data("fee_utilities", str(self.spin_utilities.value()))
        db.save_app_data("fee_lateFee", str(self.spin_late.value()))
        db.save_app_data("fee_dueDay", str(self.spin_due_day.value()))
        db.save_app_data("fee_bankDetails", self.input_bank.text().strip())
        QMessageBox.information(self, "Settings Saved", "Fee structure configuration updated successfully!")
        self.stack.setCurrentIndex(0)

    # --- 4. STAFF PAYROLL VIEW ---
    def create_payroll_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(18)

        header = PageHeader(
            "Staff Payroll Disbursements",
            "Record salary payments with an amount, date, method, and transaction reference",
        )
        layout.addWidget(header)

        payroll_controls = ModernCard()
        controls_lay = QHBoxLayout(payroll_controls)
        controls_lay.setContentsMargins(20, 12, 20, 12)
        controls_lay.setSpacing(12)
        controls_lay.addWidget(QLabel("Pay Month:"))
        self.payroll_month_edit = QDateEdit()
        self.payroll_month_edit.setCalendarPopup(True)
        self.payroll_month_edit.setDisplayFormat("MMMM yyyy")
        self.payroll_month_edit.setDate(QDate.currentDate())
        self.payroll_month_edit.dateChanged.connect(self._on_payroll_month_changed)
        controls_lay.addWidget(self.payroll_month_edit)
        controls_lay.addStretch()
        self.btn_payroll_batch = theme.create_primary_button("Record Payroll Batch")
        self.btn_payroll_batch.clicked.connect(self.record_payroll_batch)
        controls_lay.addWidget(self.btn_payroll_batch)
        layout.addWidget(payroll_controls)

        table_card = ModernCard()
        t_lay = QVBoxLayout(table_card)
        t_lay.setContentsMargins(16, 16, 16, 16)

        self.payroll_table = QTableWidget(0, 6)
        self.payroll_table.setHorizontalHeaderLabels([
            "Staff ID", "Employee Name", "Department", "Salary (PKR)", "Disbursement Status", "Payslip"
        ])
        theme.format_table(self.payroll_table, 46)
        self.payroll_table.setEditTriggers(QTableWidget.NoEditTriggers)

        p_hdr = self.payroll_table.horizontalHeader()
        p_hdr.setSectionResizeMode(0, QHeaderView.Interactive)
        p_hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        p_hdr.setSectionResizeMode(2, QHeaderView.Interactive)
        p_hdr.setSectionResizeMode(3, QHeaderView.Interactive)
        p_hdr.setSectionResizeMode(4, QHeaderView.Interactive)
        p_hdr.setSectionResizeMode(5, QHeaderView.Interactive)
        self.payroll_table.setColumnWidth(0, 90)
        self.payroll_table.setColumnWidth(2, 160)
        self.payroll_table.setColumnWidth(3, 125)
        self.payroll_table.setColumnWidth(4, 185)
        self.payroll_table.setColumnWidth(5, 125)
        t_lay.addWidget(self.payroll_table)

        self.payroll_pager = PaginationBar(50, "staff members")
        self.payroll_pager.page_changed.connect(self._render_payroll_page)
        t_lay.addWidget(self.payroll_pager)

        layout.addWidget(table_card)
        return widget

    def open_payroll(self):
        self.reload_payroll(reset_page=True)
        self.stack.setCurrentIndex(3)

    def reload_payroll(self, reset_page=True):
        self.payroll_staff = [
            staff for staff in db.get_all_staff()
            if str(staff.status).upper() == "ACTIVE"
        ]
        self.payroll_month_key = self.payroll_month_edit.date().toString("yyyy_MM")
        if reset_page:
            self.payroll_pager.reset()
        self._render_payroll_page()

    def _on_payroll_month_changed(self, *_args):
        self.reload_payroll(reset_page=True)

    def _render_payroll_page(self, _page=None):
        staff_list = getattr(self, "payroll_staff", [])
        self.payroll_pager.set_total(len(staff_list))
        page_size = self.payroll_pager.page_size
        start = self.payroll_pager.page * page_size
        page_rows = staff_list[start:start + page_size]
        month_key = getattr(self, "payroll_month_key", date.today().strftime('%Y_%m'))
        disbursements = db.get_payroll_disbursements(month_key)

        self.payroll_table.setUpdatesEnabled(False)
        self.payroll_table.setRowCount(len(page_rows))
        for row, st in enumerate(page_rows):
            payment = disbursements.get(st.staff_id)
            status = "Disbursed" if payment else "Pending"

            self.payroll_table.setItem(row, 0, QTableWidgetItem(st.staff_id))
            self.payroll_table.setItem(row, 1, QTableWidgetItem(st.get_full_name()))

            dept_badge = StatusBadge.from_status(st.staff_type)
            self.payroll_table.setCellWidget(row, 2, theme.create_cell_widget(dept_badge))

            self.payroll_table.setItem(row, 3, QTableWidgetItem(f"Rs. {st.salary:,.0f}"))

            st_badge = StatusBadge.from_status(status)
            self.payroll_table.setCellWidget(row, 4, theme.create_cell_widget(st_badge))

            if payment:
                btn_action = theme.create_table_button("View Payment", "outline")
                btn_action.clicked.connect(
                    lambda _, s=st, p=dict(payment): self.show_salary_slip(s, p)
                )
            else:
                btn_action = theme.create_table_button("Record Pay", "primary")
                btn_action.clicked.connect(lambda _, s=st: self.record_staff_pay(s))
            self.payroll_table.setCellWidget(row, 5, theme.create_cell_widget(btn_action))
        self.payroll_table.setUpdatesEnabled(True)

    def record_staff_pay(self, staff):
        if float(staff.salary) <= 0:
            QMessageBox.warning(
                self, "Payroll Not Recorded",
                "Set this staff member's monthly salary to a positive amount before recording a payment.",
            )
            return
        month_key = self.payroll_month_edit.date().toString("yyyy_MM")
        dialog = TransactionEntryDialog(
            f"Record Salary — {staff.get_full_name()}",
            float(staff.salary), "Amount paid (PKR):", parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        amount, paid_at, method, reference = dialog.values()
        try:
            result = db.record_payroll_batch(
                month_key,
                [{"staff_id": staff.staff_id, "amount": amount}],
                paid_at, method, reference,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Payroll Not Recorded", str(exc))
            return
        if result["created"]:
            self.reload_payroll(reset_page=False)
            QMessageBox.information(self, "Payroll Recorded", "Salary transaction recorded.")
        else:
            QMessageBox.information(self, "Already Recorded", "This staff member already has a payroll transaction for this month.")

    def record_payroll_batch(self):
        month_key = self.payroll_month_edit.date().toString("yyyy_MM")
        existing = db.get_payroll_disbursements(month_key)
        pending = [staff for staff in self.payroll_staff if staff.staff_id not in existing]
        if not pending:
            QMessageBox.information(self, "Payroll Complete", "All active staff already have a recorded disbursement for this month.")
            return
        total = sum(float(staff.salary) for staff in pending)
        if any(float(staff.salary) <= 0 for staff in pending):
            QMessageBox.warning(
                self, "Payroll Not Recorded",
                "Every staff member in a payroll batch must have a salary greater than zero. "
                "Update staff salary records or record eligible staff individually.",
            )
            return
        dialog = TransactionEntryDialog(
            f"Record Payroll Batch — {self.payroll_month_edit.date().toString('MMMM yyyy')}",
            total, f"Batch total for {len(pending)} staff (PKR):", amount_editable=False,
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        _, paid_at, method, reference = dialog.values()
        answer = QMessageBox.question(
            self, "Confirm Payroll Records",
            f"Record {len(pending)} salary disbursement(s), totaling Rs. {total:,.2f}, "
            f"as paid by {method} on {paid_at}?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            result = db.record_payroll_batch(
                month_key,
                [{"staff_id": staff.staff_id, "amount": float(staff.salary)} for staff in pending],
                paid_at, method, reference,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Payroll Not Recorded", str(exc))
            return
        self.reload_payroll(reset_page=False)
        QMessageBox.information(
            self, "Payroll Batch Recorded",
            f"Recorded {result['created']} salary transaction(s). "
            f"{result['existing']} were already recorded.",
        )

    def show_salary_slip(self, st, payment):
        month = date.fromisoformat(f"{payment['pay_month'].replace('_', '-')}-01").strftime("%B %Y")
        school_name = db.get_app_data("systemName", "EXCELLENCE SCHOOL SYSTEM").upper()
        QMessageBox.information(
            self, f"Salary Payment — {st.get_full_name()}",
            f"{school_name} — PAYROLL RECEIPT\n\n"
            f"Employee: {st.get_full_name()} (ID: {st.staff_id})\n"
            f"Department: {st.staff_type} | Designation: {st.designation}\n"
            f"Pay period: {month}\n"
            f"Amount recorded: Rs. {payment['amount']:,.2f}\n"
            f"Date: {payment['disbursed_at']}\n"
            f"Method: {payment['method']}\n"
            f"Reference: {payment['reference'] or '—'}",
        )

    # --- 5. FINANCIAL DASHBOARD VIEW ---
    def create_pnl_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(18)

        header = PageHeader("Financial Summary & Operating Margins", "Actual fee receipts and payroll transactions recorded this month")
        layout.addWidget(header)

        self.pnl_container = QWidget()
        self.pnl_lay = QVBoxLayout(self.pnl_container)
        self.pnl_lay.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.pnl_container)

        return widget

    def open_pnl(self):
        while self.pnl_lay.count():
            item = self.pnl_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        month_key = date.today().strftime("%Y_%m")
        month_label = date.today().strftime("%B %Y")
        summary = db.get_finance_month_summary(month_key)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(16)

        m1 = MetricCard("Fees Collected", f"Rs. {summary['collected']:,.2f}", "💰", theme.PRIMARY, theme.PRIMARY_LIGHT, month_label)
        m2 = MetricCard("Payroll Disbursed", f"Rs. {summary['payroll_paid']:,.2f}", "👥", theme.DANGER, theme.DANGER_LIGHT, month_label)
        m3 = MetricCard("Net Cashflow", f"Rs. {summary['net_cashflow']:,.2f}", "📈", theme.SECONDARY, theme.SECONDARY_LIGHT, "Recorded transactions")

        kpi_row.addWidget(m1)
        kpi_row.addWidget(m2)
        kpi_row.addWidget(m3)
        self.pnl_lay.addLayout(kpi_row)

        detail = QLabel(
            f"For {month_label}: Rs. {summary['billed']:,.2f} billed from issued vouchers; "
            f"Rs. {summary['outstanding']:,.2f} remains outstanding. "
            "Only recorded vouchers, fee payments, and payroll disbursements are included."
        )
        detail.setWordWrap(True)
        detail.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; padding: 8px 2px;")
        self.pnl_lay.addWidget(detail)

        self.stack.setCurrentIndex(4)

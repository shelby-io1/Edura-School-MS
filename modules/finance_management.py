"""
Finance & Payroll Module for School Management System.
Redesigned with ModernCard containers, StatusBadge chips, and financial KPI metrics.
"""
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QTableWidget, QTableWidgetItem, QHeaderView, QComboBox, QDoubleSpinBox, QLineEdit, QDialog, QFormLayout, QMessageBox, QStackedWidget, QDateEdit, QTextBrowser, QColorDialog
from PySide6.QtGui import QFont, QColor, QPageLayout, QPageSize, QTextBlockFormat, QTextCursor, QTextDocument, QTextFormat
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from html import escape
from PySide6.QtCore import Qt, Signal, QDate
import core.theme as theme
import core.database as db
from core.currency import currency_code, format_currency
from core.widgets import ModernCard, StatusBadge, MetricCard, PageHeader, PaginationBar
from modules.id_card_render import populate_asset_combo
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
        self.amount_input.setFixedHeight(36)
        form.addRow(amount_label, self.amount_input)

        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("dd MMM yyyy")
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setFixedHeight(36)
        form.addRow("Transaction date:", self.date_input)

        self.method_input = QComboBox()
        self.method_input.addItems(["Cash", "Bank Transfer", "Cheque", "Online", "Other"])
        self.method_input.setFixedHeight(36)
        form.addRow("Payment method:", self.method_input)

        self.reference_input = QLineEdit()
        self.reference_input.setPlaceholderText("Receipt, cheque, or transfer reference (optional)")
        self.reference_input.setFixedHeight(36)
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
        self._refresh_currency_labels()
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

    def _refresh_currency_labels(self):
        code = currency_code()
        if hasattr(self, "ledger_table"):
            self.ledger_table.setHorizontalHeaderLabels([
                "Adm #", "Student Name", f"Billed ({code})", f"Paid ({code})",
                f"Total Due ({code})", "Status", "Actions",
            ])
        if hasattr(self, "payroll_table"):
            self.payroll_table.setHorizontalHeaderLabels([
                "Staff ID", "Employee Name", "Department", f"Salary ({code})",
                "Disbursement Status", "Payslip",
            ])
        if hasattr(self, "bill_table"):
            self.reload_bills()

    # --- 1. HUB VIEW ---
    def create_hub_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(24)

        header = PageHeader(
            "Finance & Institutional Accounts",
            "Student fee collection, bill printing, staff payroll disbursements, and institutional cash flow"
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
            "Bill Design & Printing",
            "Preview and print one or many issued student fee bills.",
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
        self.ledger_class_selector.setFixedHeight(36)
        self.ledger_class_selector.currentIndexChanged.connect(self._on_ledger_class_changed)
        b_lay.addWidget(self.ledger_class_selector)

        month_lbl = QLabel("Billing Month:")
        month_lbl.setFont(theme.font_bold())
        b_lay.addWidget(month_lbl)
        self.ledger_month_edit = QDateEdit()
        self.ledger_month_edit.setCalendarPopup(True)
        self.ledger_month_edit.setDisplayFormat("MMMM yyyy")
        self.ledger_month_edit.setDate(QDate.currentDate())
        self.ledger_month_edit.setFixedHeight(36)
        self.ledger_month_edit.setMinimumWidth(165)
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
            "Adm #", "Student Name", f"Billed ({currency_code()})", f"Paid ({currency_code()})",
            f"Total Due ({currency_code()})", "Status", "Actions"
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
        for record in self.ledger_records:
            prior = db.get_student_fee_ledger(record["admission_no"])
            record["previous_due"] = round(sum(
                float(item["balance"]) for item in prior
                if item["month_key"] < self.ledger_month_key
            ), 2)
            record["total_due"] = round(record["balance"] + record["previous_due"], 2)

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
            for col, key in ((2, "billed_amount"), (3, "paid_amount"), (4, "total_due")):
                amount = record[key]
                value = "—" if col == 2 and record["voucher_id"] is None else format_currency(amount, 2)
                self.ledger_table.setItem(row, col, QTableWidgetItem(value))

            badge = StatusBadge.from_status(record["status"])
            if record.get("previous_due", 0) > 0.005:
                badge = StatusBadge.from_status("Arrears")
            self.ledger_table.setCellWidget(row, 5, theme.create_cell_widget(badge))
            action_buttons = []
            if record["total_due"] > 0.005:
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
        account_due = float(record.get("total_due", record["balance"]))
        if account_due <= 0.005:
            QMessageBox.information(self, "No Balance Due", "This student's issued vouchers have no outstanding balance.")
            return
        dialog = TransactionEntryDialog(
            f"Record Fee Payment — {record['admission_no']}",
            account_due, f"Payment amount ({currency_code()}):", parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        amount, paid_at, method, reference = dialog.values()
        try:
            allocations = db.record_student_fee_payment_oldest_first(
                record["admission_no"], amount, paid_at, method, reference
            )
        except Exception as exc:
            QMessageBox.warning(self, "Payment Not Recorded", str(exc))
            return
        self.reload_fee_ledger(reset_page=False)
        details = "\n".join(
            f"{item['month_key'].replace('_', '-')} · {format_currency(item['amount'], 2)}"
            for item in allocations
        )
        QMessageBox.information(self, "Payment Recorded", f"Payment allocated to oldest outstanding bills first:\n\n{details}")

    def show_fee_payment_history(self, record: dict):
        payments = db.get_fee_payments(record["voucher_id"])
        details = "\n".join(
            f"{item['paid_at']} · {format_currency(item['amount'], 2)} · {item['method']}"
            + (f" · Ref: {item['reference']}" if item["reference"] else "")
            for item in payments
        ) or "No payment transactions recorded."
        QMessageBox.information(
            self, f"Payments — {record['admission_no']}", details
        )

    # --- 3. BILL DESIGN & PRINTING VIEW ---
    def create_fee_config_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(12)
        layout.addWidget(PageHeader("Bill Design & Printing", "Choose issued fee vouchers, review the two-copy A4 layout, and print."))

        filters = ModernCard()
        filter_lay = QHBoxLayout(filters)
        filter_lay.setContentsMargins(16, 10, 16, 10)
        filter_lay.setSpacing(10)
        filter_lay.addWidget(QLabel("Class:"))
        self.bill_class = QComboBox()
        self.bill_class.addItems([f"Class {i}" for i in range(1, 11)])
        self.bill_class.setFixedHeight(36)
        self.bill_class.currentIndexChanged.connect(self.reload_bills)
        filter_lay.addWidget(self.bill_class)
        filter_lay.addWidget(QLabel("Billing month:"))
        self.bill_month = QDateEdit()
        self.bill_month.setCalendarPopup(True)
        self.bill_month.setDisplayFormat("MMMM yyyy")
        self.bill_month.setDate(QDate.currentDate())
        self.bill_month.setFixedHeight(36)
        self.bill_month.setMinimumWidth(165)
        self.bill_month.dateChanged.connect(self.reload_bills)
        filter_lay.addWidget(self.bill_month)
        filter_lay.addSpacing(8)
        filter_lay.addWidget(QLabel("Stamp:"))
        self.bill_stamp_combo = QComboBox()
        self.bill_stamp_combo.setFixedHeight(36)
        self.bill_stamp_combo.setMinimumWidth(160)
        filter_lay.addWidget(self.bill_stamp_combo)
        filter_lay.addWidget(QLabel("Signature:"))
        self.bill_signature_combo = QComboBox()
        self.bill_signature_combo.setFixedHeight(36)
        self.bill_signature_combo.setMinimumWidth(160)
        filter_lay.addWidget(self.bill_signature_combo)
        filter_lay.addStretch()
        layout.addWidget(filters)

        design = ModernCard()
        design_lay = QHBoxLayout(design)
        design_lay.setContentsMargins(14, 10, 14, 10)
        design_lay.setSpacing(10)
        self.bill_heading = QLineEdit()
        self.bill_heading.setPlaceholderText("Fee Bill")
        self.bill_heading.setFixedWidth(150)
        self.bill_accent = QComboBox()
        self.bill_accent.addItem("Indigo", "#4F46E5")
        self.bill_accent.addItem("Blue", "#2563EB")
        self.bill_accent.addItem("Green", "#059669")
        self.bill_accent.addItem("Burgundy", "#9F1239")
        self.btn_bill_custom_color = theme.create_outline_button("Custom color")
        self.btn_bill_custom_color.clicked.connect(self.choose_bill_accent)
        self.bill_instructions = QLineEdit()
        self.bill_instructions.setPlaceholderText("Payment instructions")
        self.bill_footer = QLineEdit()
        self.bill_footer.setPlaceholderText("Footer note")
        self.btn_save_bill_design = theme.create_outline_button("Save Bill Design")
        self.btn_save_bill_design.clicked.connect(self.save_bill_design)
        for title, control in (("Heading", self.bill_heading), ("Accent", self.bill_accent), ("Instructions", self.bill_instructions), ("Footer", self.bill_footer)):
            design_lay.addWidget(QLabel(title))
            design_lay.addWidget(control, 1 if control in (self.bill_instructions, self.bill_footer) else 0)
        design_lay.addWidget(self.btn_bill_custom_color)
        design_lay.addWidget(self.btn_save_bill_design)
        layout.addWidget(design)

        table_card = ModernCard()
        table_lay = QVBoxLayout(table_card)
        table_lay.setContentsMargins(12, 12, 12, 12)
        table_lay.addWidget(QLabel("Issued vouchers · double-click a student row to preview · select checkboxes for batch printing"))
        self.bill_table = QTableWidget(0, 7)
        self.bill_table.setHorizontalHeaderLabels(["Print", "Adm #", "Student", "Bill #", "Current bill", "Previous due", "Total due"])
        theme.format_table(self.bill_table, 42)
        self.bill_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.bill_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.bill_table.setWordWrap(False)
        self.bill_table.setTextElideMode(Qt.ElideRight)
        self.bill_table.setStyleSheet(self.bill_table.styleSheet() + """
            QTableWidget::indicator { width: 18px; height: 18px; border: 1px solid #64748B; border-radius: 3px; background: #FFFFFF; }
            QTableWidget::indicator:unchecked { border: 1px solid #64748B; background: #FFFFFF; }
            QTableWidget::indicator:checked { border: 1px solid #4F46E5; background: #4F46E5; }
        """)
        header = self.bill_table.horizontalHeader()
        for col in range(self.bill_table.columnCount()):
            header.setSectionResizeMode(col, QHeaderView.Interactive)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setStretchLastSection(False)
        for col, width in ((0, 54), (1, 125), (3, 82), (4, 142), (5, 148), (6, 145)):
            self.bill_table.setColumnWidth(col, width)
        self.bill_table.horizontalScrollBar().setValue(0)
        self.bill_table.doubleClicked.connect(self.open_fee_bill_preview)
        table_lay.addWidget(self.bill_table, 1)
        buttons = QHBoxLayout()
        self.btn_bill_print = theme.create_primary_button("Print Selected")
        self.btn_bill_print.clicked.connect(lambda: self.print_fee_bills(selected_only=True))
        self.btn_bill_print_all = theme.create_outline_button("Print All")
        self.btn_bill_print_all.clicked.connect(lambda: self.print_fee_bills(selected_only=False))
        buttons.addStretch()
        for btn in (self.btn_bill_print, self.btn_bill_print_all):
            buttons.addWidget(btn)
        table_lay.addLayout(buttons)
        layout.addWidget(table_card, 1)
        self._reload_bill_asset_selectors()
        return widget

    def _reload_bill_asset_selectors(self):
        if not hasattr(self, "bill_stamp_combo"):
            return
        stamp_pref = db.get_app_data("bill_design_stamp_id", "") or ""
        sign_pref = db.get_app_data("bill_design_signature_id", "") or ""
        populate_asset_combo(self.bill_stamp_combo, "stamp", stamp_pref)
        populate_asset_combo(self.bill_signature_combo, "signature", sign_pref)

    def refresh_branding(self):
        self._reload_bill_asset_selectors()

    def open_fee_config(self):
        self.bill_heading.setText(db.get_app_data("bill_design_heading", "Fee Bill"))
        self.bill_instructions.setText(db.get_app_data("bill_design_instructions", db.get_app_data("fee_bankDetails", "")))
        self.bill_footer.setText(db.get_app_data("bill_design_footer", "Please keep this bill for your records."))
        accent = db.get_app_data("bill_design_accent", "#4F46E5")
        index = self.bill_accent.findData(accent)
        if index < 0 and QColor(accent).isValid():
            self.bill_accent.addItem(f"Custom {accent}", accent)
            index = self.bill_accent.count() - 1
        self.bill_accent.setCurrentIndex(max(0, index))
        self._reload_bill_asset_selectors()
        self.reload_bills()
        self.stack.setCurrentIndex(2)

    def save_bill_design(self):
        db.save_app_data("bill_design_heading", self.bill_heading.text().strip() or "Fee Bill")
        db.save_app_data("bill_design_instructions", self.bill_instructions.text().strip())
        db.save_app_data("bill_design_footer", self.bill_footer.text().strip())
        db.save_app_data("bill_design_accent", str(self.bill_accent.currentData()))
        db.save_app_data("bill_design_stamp_id", str(self.bill_stamp_combo.currentData() or ""))
        db.save_app_data("bill_design_signature_id", str(self.bill_signature_combo.currentData() or ""))
        QMessageBox.information(self, "Bill Design Saved", "Your bill heading, accent, notes, and authorization assets have been saved.")

    def choose_bill_accent(self):
        current = QColor(str(self.bill_accent.currentData() or "#4F46E5"))
        color = QColorDialog.getColor(current, self, "Choose Bill Accent")
        if not color.isValid():
            return
        value = color.name().upper()
        index = self.bill_accent.findData(value)
        if index < 0:
            self.bill_accent.addItem(f"Custom {value}", value)
            index = self.bill_accent.count() - 1
        self.bill_accent.setCurrentIndex(index)

    def reload_bills(self, *_args):
        if not hasattr(self, "bill_table"):
            return
        class_name = self.bill_class.currentText().replace("Class ", "")
        month_key = self.bill_month.date().toString("yyyy_MM")
        self.bill_records = [row for row in db.get_fee_ledger_for_class_month(class_name, month_key) if row["voucher_id"] is not None]
        self.bill_table.blockSignals(True)
        self.bill_table.setRowCount(len(self.bill_records))
        for row, record in enumerate(self.bill_records):
            ledger = db.get_student_fee_ledger(record["admission_no"])
            previous_due = sum(float(item["balance"]) for item in ledger if item["month_key"] < month_key)
            record["previous_due"] = previous_due
            record["total_due"] = record["balance"] + previous_due
            check = QTableWidgetItem()
            check.setFlags(check.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            check.setCheckState(Qt.Unchecked)
            check.setText("")
            check.setTextAlignment(Qt.AlignCenter)
            self.bill_table.setItem(row, 0, check)
            values = (record["admission_no"], record["full_name"], str(record["voucher_id"]), format_currency(record["billed_amount"], 2), format_currency(previous_due, 2), format_currency(record["total_due"], 2))
            for col, value in enumerate(values, 1):
                cell = QTableWidgetItem(value)
                if col in (3, 4, 5, 6):
                    cell.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.bill_table.setItem(row, col, cell)
        self.bill_table.blockSignals(False)
    def _selected_bill_records(self, selected_only=True):
        if not selected_only:
            return list(getattr(self, "bill_records", []))
        selected = []
        for row, record in enumerate(getattr(self, "bill_records", [])):
            item = self.bill_table.item(row, 0)
            if item and item.checkState() == Qt.Checked:
                selected.append(record)
        if not selected and self.bill_table.currentRow() >= 0:
            selected = [self.bill_records[self.bill_table.currentRow()]]
        return selected

    def _bill_html(self, record):
        accent = str(self.bill_accent.currentData() or "#4F46E5")
        heading = escape(self.bill_heading.text().strip() or "Fee Bill")
        school = escape(db.get_app_data("systemName", "EXCELLENCE SCHOOL SYSTEM") or "EXCELLENCE SCHOOL SYSTEM")
        email = escape(db.get_app_data("schoolEmail", "") or "")
        phone = escape(db.get_app_data("schoolPhone", "") or "")
        address = escape(db.get_app_data("schoolAddress", "") or "")
        month = escape(self.bill_month.date().toString("MMMM yyyy"))
        due = record.get("due_date") or "—"
        current = format_currency(record["billed_amount"], 2)
        arrears = format_currency(record.get("previous_due", 0), 2)
        total = format_currency(record.get("total_due", record["balance"]), 2)
        paid = format_currency(record["paid_amount"], 2)
        balance = format_currency(record.get("total_due", record["balance"]), 2)
        contact = " · ".join(x for x in (address, phone, email) if x)
        instr = escape(self.bill_instructions.text().strip())
        footer = escape(self.bill_footer.text().strip())
        student = escape(record["full_name"])
        admission_no = escape(record["admission_no"])
        bill_status = escape(record["status"])

        stamp_id = str(self.bill_stamp_combo.currentData() or "") if hasattr(self, "bill_stamp_combo") else ""
        sign_id = str(self.bill_signature_combo.currentData() or "") if hasattr(self, "bill_signature_combo") else ""
        stamp_asset = db.get_institution_asset("stamp", stamp_id) or {}
        sign_asset = db.get_institution_asset("signature", sign_id) or {}
        stamp_uri = theme.image_to_data_uri(str(stamp_asset.get("path") or ""), 150, 150)
        sign_uri = theme.image_to_data_uri(str(sign_asset.get("path") or ""), 240, 80)

        sign_html = (
            f"<img src='{sign_uri}' height='36' /><br>"
            if sign_uri else "<div style='height:34px'>&nbsp;</div>"
        )
        stamp_html = (
            f"<img src='{stamp_uri}' height='56' />"
            if stamp_uri else "<span style='color:#94A3B8;font-size:8pt'>Official Stamp</span>"
        )
        auth_block = f"""<table width='100%' cellspacing='0' cellpadding='4' style='border-collapse:collapse;margin-top:10px'>
            <tr>
                <td width='55%' align='center' valign='bottom' style='border:0;padding-top:6px'>
                    {sign_html}
                    <div style='border-top:1px solid #94A3B8;padding-top:3px;color:#64748B;font-size:8pt'><b>Authorized Signature</b></div>
                </td>
                <td width='45%' align='center' valign='middle' style='border:0;padding-top:4px'>
                    {stamp_html}
                </td>
            </tr>
        </table>"""

        def copy(label):
            return f"""<table width='100%' cellspacing='0' cellpadding='5' style='border-collapse:collapse'>
            <tr><td colspan='2' bgcolor='{accent}' style='color:#ffffff;font-size:9pt'><b>{label}</b></td></tr>
            <tr><td colspan='2'><h1>{school}</h1><span style='color:#596579;font-size:8pt'>{contact}</span></td></tr>
            <tr><td colspan='2'><h2 style='color:{accent}'>{heading}</h2><span style='color:#596579'>Billing period: {month}</span></td></tr>
            </table>
            <table width='100%' cellspacing='0' cellpadding='5' style='border-collapse:collapse;margin-top:8px'>
            <tr><td width='34%'><b>Student</b><br>{student}</td><td width='33%'><b>Admission #</b><br>{admission_no}</td><td width='33%'><b>Class</b><br>{escape(self.bill_class.currentText())}</td></tr>
            <tr><td><b>Bill #</b><br>{record['voucher_id']}</td><td><b>Due date</b><br>{escape(due)}</td><td><b>Status</b><br>{bill_status}</td></tr></table>
            <table width='100%' cellspacing='0' cellpadding='6' style='border-collapse:collapse;margin-top:10px'>
            <tr bgcolor='#EEF2F8'><td><b>Fee details</b></td><td align='right'><b>Amount</b></td></tr>
            <tr><td>Current charges</td><td align='right'>{current}</td></tr>
            <tr><td>Previous unpaid dues</td><td align='right'>{arrears}</td></tr>
            <tr bgcolor='#EEF2F8'><td><b>Total payable</b></td><td align='right'><b>{total}</b></td></tr>
            <tr><td>Paid to date</td><td align='right'>{paid}</td></tr>
            <tr><td><b>Outstanding balance</b></td><td align='right'><b><font color='{accent}'>{balance}</font></b></td></tr></table>
            <table width='100%' cellspacing='0' cellpadding='4' style='margin-top:10px'><tr><td><b>Payment instructions</b><br>{instr}</td></tr><tr><td style='color:#667085;font-size:8pt'>{footer}</td></tr></table>
            {auth_block}"""
        return f"""<html><head><style>body{{font-family:Arial,sans-serif;color:#172033;font-size:9pt;margin:0}}h1{{font-size:14pt;margin:4px 0;color:#182338}}h2{{font-size:14pt;margin:10px 0 3px}}td{{border:1px solid #D9E1EE;vertical-align:top}}table{{width:100%}}</style></head><body>
        <table width='100%' cellspacing='0' cellpadding='0' style='border-collapse:collapse'><tr>
        <td width='50%' valign='top' style='padding:12px;border:1px solid #CBD5E1;border-right:1px dashed #64748B'>{copy('STUDENT COPY')}</td>
        <td width='50%' valign='top' style='padding:12px;border:1px solid #CBD5E1;border-left:0'>{copy('SCHOOL COPY')}</td>
        </tr></table></body></html>"""

    def open_fee_bill_preview(self, index):
        row = index.row()
        if row < 0 or row >= len(getattr(self, "bill_records", [])):
            return
        record = self.bill_records[row]
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Fee Bill Preview · {record['full_name']}")
        dialog.setModal(True)
        dialog.resize(1120, 680)
        dialog.setStyleSheet(f"QDialog {{ background-color: {theme.BACKGROUND}; }}")
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)
        preview = QTextBrowser(dialog)
        preview.setOpenExternalLinks(False)
        preview.setFocusPolicy(Qt.NoFocus)
        preview.setStyleSheet("QTextBrowser { background: #F1F5F9; border: 1px solid #CBD5E1; border-radius: 10px; padding: 10px; }")
        preview.setHtml(self._bill_html(record))
        layout.addWidget(preview, 1)
        actions = QHBoxLayout()
        actions.addStretch()
        close_button = theme.create_outline_button("Close")
        close_button.clicked.connect(dialog.reject)
        print_button = theme.create_primary_button("Print")
        print_button.clicked.connect(lambda: self._print_fee_records([record]))
        actions.addWidget(close_button)
        actions.addWidget(print_button)
        layout.addLayout(actions)
        handle = self.window().windowHandle()
        screen = handle.screen() if handle else QApplication.primaryScreen()
        if screen:
            dialog.adjustSize()
            dialog.resize(1120, 680)
            dialog.move(screen.availableGeometry().center() - dialog.rect().center())
        dialog.exec()

    def print_fee_bills(self, selected_only=True):
        records = self._selected_bill_records(selected_only)
        if not records:
            QMessageBox.information(self, "No Vouchers Selected", "Select one or more issued vouchers to print.")
            return
        self._print_fee_records(records)

    def _print_fee_records(self, records):
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageOrientation(QPageLayout.Orientation.Landscape)
        printer.setDocName(f"Fee Bills - {self.bill_month.date().toString('MMMM yyyy')}")
        dialog = QPrintDialog(printer, self)
        dialog.setWindowTitle("Print Fee Bills")
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        document = QTextDocument()
        first_html = self._bill_html(records[0])
        style = first_html.split("<style>", 1)[1].split("</style>", 1)[0]
        document.setDefaultStyleSheet(style)
        cursor = QTextCursor(document)
        for index, record in enumerate(records):
            if index:
                block_format = QTextBlockFormat()
                block_format.setPageBreakPolicy(QTextFormat.PageBreakFlag.PageBreak_AlwaysBefore)
                cursor.insertBlock(block_format)
            html = self._bill_html(record)
            body = html.split("<body>", 1)[1].rsplit("</body>", 1)[0]
            cursor.insertHtml(body)
        document.print(printer)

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
        self.payroll_month_edit.setFixedHeight(36)
        self.payroll_month_edit.setMinimumWidth(165)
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
            "Staff ID", "Employee Name", "Department", f"Salary ({currency_code()})", "Disbursement Status", "Payslip"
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

            self.payroll_table.setItem(row, 3, QTableWidgetItem(format_currency(st.salary)))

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
            float(staff.salary), f"Amount paid ({currency_code()}):", parent=self,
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
            total, f"Batch total for {len(pending)} staff ({currency_code()}):", amount_editable=False,
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        _, paid_at, method, reference = dialog.values()
        answer = QMessageBox.question(
            self, "Confirm Payroll Records",
            f"Record {len(pending)} salary disbursement(s), totaling {format_currency(total, 2)}, "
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
            f"Amount recorded: {format_currency(payment['amount'], 2)}\n"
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

        m1 = MetricCard("Fees Collected", format_currency(summary["collected"], 2), "💰", theme.PRIMARY, theme.PRIMARY_LIGHT, month_label)
        m2 = MetricCard("Payroll Disbursed", format_currency(summary["payroll_paid"], 2), "👥", theme.DANGER, theme.DANGER_LIGHT, month_label)
        m3 = MetricCard("Net Cashflow", format_currency(summary["net_cashflow"], 2), "📈", theme.SECONDARY, theme.SECONDARY_LIGHT, "Recorded transactions")

        kpi_row.addWidget(m1)
        kpi_row.addWidget(m2)
        kpi_row.addWidget(m3)
        self.pnl_lay.addLayout(kpi_row)

        detail = QLabel(
            f"For {month_label}: {format_currency(summary['billed'], 2)} billed from issued vouchers; "
            f"{format_currency(summary['outstanding'], 2)} remains outstanding. "
            "Only recorded vouchers, fee payments, and payroll disbursements are included."
        )
        detail.setWordWrap(True)
        detail.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; padding: 8px 2px;")
        self.pnl_lay.addWidget(detail)

        self.stack.setCurrentIndex(4)

import os
import tempfile
import unittest
from unittest.mock import patch

from core import database as db


class FinanceRecordTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "finance-test.db")
        self.db_path_patch = patch.object(db, "DB_PATH", self.db_path)
        self.db_path_patch.start()
        db.initialize_database()
        with db.get_connection() as conn:
            conn.execute(
                "INSERT INTO students (admissionNo, firstName, lastName, className, status) "
                "VALUES ('A-100', 'Amina', 'Khan', '3', 'ENROLLED')"
            )
            conn.execute(
                "INSERT INTO students (admissionNo, firstName, lastName, className, status) "
                "VALUES ('A-101', 'Bilal', 'Ali', '3', 'ENROLLED')"
            )
            conn.execute(
                "INSERT INTO students (admissionNo, firstName, lastName, className, status) "
                "VALUES ('A-102', 'Former', 'Student', '3', 'WITHDRAWN')"
            )
            conn.execute(
                "INSERT INTO staff (staffId, firstName, lastName, salary, status) "
                "VALUES ('T-10', 'Sara', 'Ahmed', 45000, 'ACTIVE')"
            )

    def tearDown(self):
        self.db_path_patch.stop()
        self.temp_dir.cleanup()

    def test_fee_vouchers_are_snapshotted_and_idempotent(self):
        first = db.create_fee_vouchers_for_class("3", "2026_12")
        self.assertEqual(first, {"created": 2, "existing": 0, "total": 2})
        db.save_app_data("fee_tuition", "9900")
        second = db.create_fee_vouchers_for_class("3", "2026_12")
        self.assertEqual(second, {"created": 0, "existing": 2, "total": 2})
        ledger = db.get_fee_ledger_for_class_month("3", "2026_12")
        self.assertEqual(len(ledger), 2)
        self.assertEqual(ledger[0]["billed_amount"], 7500.0)
        self.assertEqual(ledger[0]["status"], "Pending")

    def test_fee_payments_track_partial_and_paid_balances_and_reject_overpayment(self):
        db.create_fee_vouchers(["A-100"], "2026_12", 5000, 1000, 800, 700)
        voucher = db.get_fee_ledger_for_class_month("3", "2026_12")[0]
        db.record_fee_payment(voucher["voucher_id"], 3000, "2026-12-05", "Cash", "R-1")
        student_ledger = db.get_student_fee_ledger("A-100")
        self.assertEqual(student_ledger[0]["status"], "Partial")
        self.assertEqual(student_ledger[0]["paid_amount"], 3000.0)
        with self.assertRaises(ValueError):
            db.record_fee_payment(voucher["voucher_id"], 5000, "2026-12-06", "Cash")
        db.record_fee_payment(voucher["voucher_id"], 4500, "2026-12-06", "Bank Transfer")
        updated = db.get_fee_ledger_for_class_month("3", "2026_12")[0]
        self.assertEqual(updated["status"], "Paid")
        self.assertEqual(len(db.get_fee_payments(voucher["voucher_id"])), 2)

    def test_history_has_no_fabricated_fee_or_payroll_rows(self):
        self.assertEqual(db.get_student_fee_ledger("A-100"), [])
        self.assertEqual(db.get_staff_payroll_history("T-10", 45000), [])

    def test_payroll_is_actual_and_idempotent(self):
        result = db.record_payroll_batch(
            "2026_12", [{"staff_id": "T-10", "amount": 45250}],
            "2026-12-01", "Bank Transfer", "TX-99",
        )
        self.assertEqual(result, {"created": 1, "existing": 0})
        duplicate = db.record_payroll_batch(
            "2026_12", [{"staff_id": "T-10", "amount": 45250}],
            "2026-12-02", "Cash", "TX-100",
        )
        self.assertEqual(duplicate, {"created": 0, "existing": 1})
        payment = db.get_payroll_disbursements("2026_12")["T-10"]
        self.assertEqual(payment["amount"], 45250.0)
        self.assertEqual(payment["reference"], "TX-99")
        history = db.get_staff_payroll_history("T-10", 45000)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["salary"], 45250.0)

    def test_month_summary_uses_only_recorded_transactions(self):
        db.create_fee_vouchers(["A-100"], "2026_12", 5000, 1000, 800, 700)
        voucher = db.get_fee_ledger_for_class_month("3", "2026_12")[0]
        db.record_fee_payment(voucher["voucher_id"], 6000, "2026-12-05", "Cash")
        db.record_payroll_batch(
            "2026_12", [{"staff_id": "T-10", "amount": 45000}],
            "2026-12-01", "Cheque",
        )
        self.assertEqual(db.get_finance_month_summary("2026_12"), {
            "billed": 7500.0,
            "collected": 6000.0,
            "outstanding": 1500.0,
            "payroll_paid": 45000.0,
            "net_cashflow": -39000.0,
        })


if __name__ == "__main__":
    unittest.main()

"""
Database Helper using SQLite for School Management System.
Connects directly to school.db, preserves all tables, and handles CRUD operations.
"""
import os
import sqlite3
import random
import json
import re
from contextlib import contextmanager
from datetime import datetime, date, timedelta
from typing import List, Optional, Tuple, Dict
from core.models import Student, Staff, TeacherReminder

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "school.db")


@contextmanager
def get_connection():
    """Yield a SQLite connection and always close it after commit/rollback."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def initialize_database() -> None:
    """Ensure all required tables and default master admin account exist."""
    with get_connection() as conn:
        cursor = conn.cursor()

        # 1. Students Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                admissionNo TEXT PRIMARY KEY, firstName TEXT, middleName TEXT, lastName TEXT,
                age INTEGER, fatherName TEXT, bloodGroup TEXT, cnic TEXT, className TEXT,
                address TEXT, contact TEXT, prevInstitution TEXT, notes TEXT, photoPath TEXT,
                status TEXT, admissionDate TEXT
            )
        """)

        # 2. Staff Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS staff (
                staffId TEXT PRIMARY KEY, firstName TEXT, middleName TEXT, lastName TEXT,
                fatherName TEXT, staffType TEXT, designation TEXT, contact TEXT, email TEXT,
                address TEXT, bloodGroup TEXT, qualification TEXT, experience TEXT, notes TEXT,
                photoPath TEXT, salary REAL, joinDate TEXT, status TEXT, assignedClass TEXT, documents TEXT
            )
        """)

        # 3. Application Data Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS application_data (
                key TEXT PRIMARY KEY, value TEXT
            )
        """)

        # 4. Users Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY, password TEXT, role TEXT, staff_id TEXT
            )
        """)

        # 5. Student Attendance Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS student_attendance (
                date TEXT, admissionNo TEXT, status TEXT, PRIMARY KEY(date, admissionNo)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS staff_attendance (
                date TEXT, staffId TEXT, status TEXT, PRIMARY KEY(date, staffId)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fee_vouchers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admissionNo TEXT NOT NULL,
                monthKey TEXT NOT NULL,
                tuition REAL NOT NULL DEFAULT 0,
                itLab REAL NOT NULL DEFAULT 0,
                sports REAL NOT NULL DEFAULT 0,
                utilities REAL NOT NULL DEFAULT 0,
                amount REAL NOT NULL,
                dueDate TEXT NOT NULL,
                createdAt TEXT NOT NULL,
                UNIQUE(admissionNo, monthKey)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fee_payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                voucherId INTEGER NOT NULL,
                amount REAL NOT NULL,
                paidAt TEXT NOT NULL,
                method TEXT NOT NULL,
                reference TEXT NOT NULL DEFAULT ''
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS payroll_disbursements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                staffId TEXT NOT NULL,
                payMonth TEXT NOT NULL,
                amount REAL NOT NULL,
                disbursedAt TEXT NOT NULL,
                method TEXT NOT NULL,
                reference TEXT NOT NULL DEFAULT '',
                UNIQUE(staffId, payMonth)
            )
        """)

        # 6. Teacher Reminders Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS teacher_reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT, staffId TEXT, title TEXT, description TEXT,
                dueDate TEXT, priority TEXT, type TEXT, status TEXT
            )
        """)

        # 7. Teaching Assignments Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS teaching_assignments (
                staffId TEXT, className TEXT, subjectName TEXT, PRIMARY KEY(staffId, className, subjectName)
            )
        """)

        # 8. Quizzes Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS quizzes (
                id INTEGER PRIMARY KEY AUTOINCREMENT, className TEXT, subjectName TEXT, title TEXT, maxMarks REAL, date TEXT
            )
        """)

        # 9. Quiz Marks Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS quiz_marks (
                quizId INTEGER, admissionNo TEXT, marksObtained REAL, PRIMARY KEY(quizId, admissionNo)
            )
        """)

        # 10. Assignments Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT, className TEXT, subjectName TEXT, title TEXT, maxMarks REAL, dueDate TEXT
            )
        """)

        # 11. Assignment Marks Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS assignment_marks (
                assignmentId INTEGER, admissionNo TEXT, marksObtained REAL, PRIMARY KEY(assignmentId, admissionNo)
            )
        """)

        # 12. Academic Promotion History & Audit Trail Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS promotion_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admissionNo TEXT,
                studentName TEXT,
                fromClass TEXT,
                toClass TEXT,
                totalScore REAL,
                maxScore REAL,
                percentage REAL,
                resultStatus TEXT,
                promotionDecision TEXT,
                academicSession TEXT,
                timestamp TEXT
            )
        """)

        # 13. Weekly Timetable Tables
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS timetable_weeks (
                week_start TEXT PRIMARY KEY,
                week_type TEXT NOT NULL DEFAULT 'normal',
                label TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT ''
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS timetable_periods (
                week_start TEXT NOT NULL,
                class_name TEXT NOT NULL,
                period_id TEXT NOT NULL,
                label TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'lesson',
                sort_order INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (week_start, class_name, period_id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS timetable_slots (
                week_start TEXT NOT NULL,
                class_name TEXT NOT NULL,
                day_index INTEGER NOT NULL,
                period_id TEXT NOT NULL,
                subject TEXT NOT NULL DEFAULT '',
                staff_id TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (week_start, class_name, day_index, period_id)
            )
        """)

        # Ensure Master Admin account exists
        cursor.execute("SELECT count(*) FROM users WHERE staff_id = 'MASTER'")
        if cursor.fetchone()[0] == 0:
            cursor.execute("INSERT INTO users VALUES('shahikhanio1', 'shahidzahoorkhan', 'ADMIN', 'MASTER')")

        conn.commit()

    _seed_timetable_if_needed()
    reconcile_academic_session_terms()


# --- AUTHENTICATION & CREDENTIALS ---

def authenticate(username: str, password: str) -> Optional[Tuple[str, str]]:
    """Authenticates username and password against users table. Returns (role, staff_id) or None."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT role, staff_id FROM users WHERE username = ? AND password = ?", (username, password))
        row = cursor.fetchone()
        if row:
            return (row["role"], row["staff_id"])
    return None


def get_master_admin_credentials() -> Tuple[str, str]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT username, password FROM users WHERE staff_id = 'MASTER' LIMIT 1")
        row = cursor.fetchone()
        if row:
            return (row["username"], row["password"])
    return ("shahikhanio1", "shahidzahoorkhan")


def update_master_admin(new_username: str, new_password: str) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET username = ?, password = ? WHERE staff_id = 'MASTER'", (new_username, new_password))
        if cursor.rowcount == 0:
            cursor.execute("INSERT INTO users VALUES(?, ?, 'ADMIN', 'MASTER')", (new_username, new_password))
        conn.commit()


# --- STUDENT OPERATIONS ---

def get_all_students() -> List[Student]:
    students = []
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM students")
        for row in cursor.fetchall():
            students.append(Student(
                admission_no=str(row["admissionNo"] or ""),
                first_name=str(row["firstName"] or ""),
                middle_name=str(row["middleName"] or ""),
                last_name=str(row["lastName"] or ""),
                age=int(row["age"] or 0),
                father_name=str(row["fatherName"] or ""),
                blood_group=str(row["bloodGroup"] or ""),
                cnic=str(row["cnic"] or ""),
                class_name=str(row["className"] or "1"),
                address=str(row["address"] or ""),
                contact=str(row["contact"] or ""),
                prev_institution=str(row["prevInstitution"] or ""),
                notes=str(row["notes"] or ""),
                photo_path=str(row["photoPath"] or ""),
                status=str(row["status"] or "ENROLLED"),
                admission_date=str(row["admissionDate"] or "")
            ))
    return students


def save_student(s: Student) -> None:
    sql = """
        INSERT OR REPLACE INTO students 
        (admissionNo, firstName, middleName, lastName, age, fatherName, bloodGroup, cnic, 
         className, address, contact, prevInstitution, notes, photoPath, status, admissionDate)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(sql, (
            s.admission_no, s.first_name, s.middle_name, s.last_name, s.age,
            s.father_name, s.blood_group, s.cnic, s.class_name, s.address,
            s.contact, s.prev_institution, s.notes, s.photo_path, s.status, s.admission_date
        ))
        conn.commit()


def delete_student(admission_no: str) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM students WHERE admissionNo = ?", (admission_no,))
        conn.commit()


def bulk_promote_students(promotions: List[Tuple[str, str, str]]) -> int:
    """
    Executes bulk student class and status updates in a single atomic transaction.
    promotions: List of (admission_no, new_class_name, new_status)
    Returns: Number of updated records.
    """
    if not promotions:
        return 0
    with get_connection() as conn:
        cursor = conn.cursor()
        for adm_no, new_class, new_status in promotions:
            cursor.execute(
                "UPDATE students SET className = ?, status = ? WHERE admissionNo = ?",
                (new_class, new_status, adm_no)
            )
        conn.commit()
        return len(promotions)


def log_promotion_history(records: List[Dict]) -> None:
    """
    Inserts audit trail records into promotion_history.
    Each record: {admissionNo, studentName, fromClass, toClass, totalScore, maxScore, percentage, resultStatus, promotionDecision, academicSession, timestamp}
    """
    if not records:
        return
    with get_connection() as conn:
        cursor = conn.cursor()
        for r in records:
            ts = r.get("timestamp") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                """
                INSERT INTO promotion_history (
                    admissionNo, studentName, fromClass, toClass, totalScore, maxScore,
                    percentage, resultStatus, promotionDecision, academicSession, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    r.get("admissionNo", ""),
                    r.get("studentName", ""),
                    str(r.get("fromClass", "")),
                    str(r.get("toClass", "")),
                    float(r.get("totalScore", 0.0)),
                    float(r.get("maxScore", 600.0)),
                    float(r.get("percentage", 0.0)),
                    r.get("resultStatus", "PASSED"),
                    r.get("promotionDecision", "Promoted"),
                    r.get("academicSession", "2025-2026"),
                    ts
                )
            )
        conn.commit()


def get_promotion_history(admission_no: Optional[str] = None, session: Optional[str] = None, limit: int = 500) -> List[Dict]:
    """Retrieves promotion audit trail records, optionally filtered by admissionNo or session."""
    history = []
    with get_connection() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM promotion_history"
        params = []
        conditions = []
        if admission_no:
            conditions.append("admissionNo = ?")
            params.append(admission_no)
        if session:
            conditions.append("academicSession = ?")
            params.append(session)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += f" ORDER BY id DESC LIMIT {limit}"
        cursor.execute(query, params)
        for row in cursor.fetchall():
            history.append({
                "id": row["id"],
                "admissionNo": row["admissionNo"],
                "studentName": row["studentName"],
                "fromClass": row["fromClass"],
                "toClass": row["toClass"],
                "totalScore": row["totalScore"],
                "maxScore": row["maxScore"],
                "percentage": row["percentage"],
                "resultStatus": row["resultStatus"],
                "promotionDecision": row["promotionDecision"],
                "academicSession": row["academicSession"],
                "timestamp": row["timestamp"]
            })
    return history


def revert_student_promotion(admission_no: str, target_class: str, target_status: str) -> bool:
    """Reverts a student's class and status (for administrative grade correction)."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE students SET className = ?, status = ? WHERE admissionNo = ?",
            (target_class, target_status, admission_no)
        )
        conn.commit()
        return cursor.rowcount > 0


def get_progression_policy() -> Dict:
    """Returns the institutional automated progression policy settings."""
    raw = get_app_data("progression_policy", "")
    if raw:
        try:
            return json.loads(raw)
        except Exception:
            pass
    return {
        "auto_promotion_enabled": True,
        "min_passing_pct": 50.0,
        "min_subject_pct": 40.0,
        "auto_graduate_alumni": True,
        "academic_session": "2025-2026"
    }


def save_progression_policy(policy: Dict) -> None:
    """Persists the automated progression policy."""
    save_app_data("progression_policy", json.dumps(policy))


# --- STAFF OPERATIONS ---

def get_all_staff() -> List[Staff]:
    staff_list = []
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM staff")
        for row in cursor.fetchall():
            staff_list.append(Staff(
                staff_id=str(row["staffId"] or ""),
                first_name=str(row["firstName"] or ""),
                middle_name=str(row["middleName"] or ""),
                last_name=str(row["lastName"] or ""),
                father_name=str(row["fatherName"] or ""),
                staff_type=str(row["staffType"] or ""),
                designation=str(row["designation"] or ""),
                contact=str(row["contact"] or ""),
                email=str(row["email"] or ""),
                address=str(row["address"] or ""),
                blood_group=str(row["bloodGroup"] or ""),
                qualification=str(row["qualification"] or ""),
                experience=str(row["experience"] or ""),
                notes=str(row["notes"] or ""),
                photo_path=str(row["photoPath"] or ""),
                salary=float(row["salary"] or 0.0),
                join_date=str(row["joinDate"] or ""),
                status=str(row["status"] or "ACTIVE"),
                assigned_class=str(row["assignedClass"] or ""),
                documents=str(row["documents"] or "")
            ))
    return staff_list


def save_staff(s: Staff) -> None:
    assigned_class = str(s.assigned_class or "").strip()
    if assigned_class and str(s.status or "").upper() == "ACTIVE":
        with get_connection() as conn:
            conflict = conn.execute(
                "SELECT staffId FROM staff WHERE TRIM(COALESCE(assignedClass, '')) = ? "
                "AND UPPER(COALESCE(status, 'ACTIVE')) = 'ACTIVE' AND staffId != ? LIMIT 1",
                (assigned_class, s.staff_id),
            ).fetchone()
        if conflict:
            raise ValueError(f"Class {assigned_class} already has an active incharge.")
    sql = """
        INSERT OR REPLACE INTO staff 
        (staffId, firstName, middleName, lastName, fatherName, staffType, designation, contact,
         email, address, bloodGroup, qualification, experience, notes, photoPath, salary,
         joinDate, status, assignedClass, documents)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(sql, (
            s.staff_id, s.first_name, s.middle_name, s.last_name, s.father_name,
            s.staff_type, s.designation, s.contact, s.email, s.address,
            s.blood_group, s.qualification, s.experience, s.notes, s.photo_path,
            s.salary, s.join_date, s.status, s.assigned_class, s.documents
        ))
        conn.commit()


def delete_staff(staff_id: str) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM staff WHERE staffId = ?", (staff_id,))
        cursor.execute("DELETE FROM users WHERE staff_id = ?", (staff_id,))
        cursor.execute("DELETE FROM teaching_assignments WHERE staffId = ?", (staff_id,))
        conn.commit()


def generate_random_staff_id() -> str:
    """Generate ID matching AAA111 format."""
    letters = "".join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ", k=3))
    digits = "".join(random.choices("0123456789", k=3))
    return f"{letters}{digits}"


# --- ATTENDANCE OPERATIONS ---

def get_attendance_for_class(date_str: str, class_name: str) -> Dict[str, str]:
    """Returns {admissionNo: status} for a given date and class."""
    attendance = {}
    with get_connection() as conn:
        cursor = conn.cursor()
        sql = """
            SELECT sa.admissionNo, sa.status 
            FROM student_attendance sa
            JOIN students s ON sa.admissionNo = s.admissionNo
            WHERE sa.date = ? AND s.className = ?
              AND UPPER(COALESCE(s.status, '')) = 'ENROLLED'
        """
        cursor.execute(sql, (date_str, class_name))
        for row in cursor.fetchall():
            attendance[row["admissionNo"]] = row["status"]
    return attendance






def get_staff_attendance_for_date(date_str: str) -> Dict[str, str]:
    """Returns attendance statuses for active staff on a date."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT sa.staffId, sa.status FROM staff_attendance sa "
            "JOIN staff s ON s.staffId = sa.staffId "
            "WHERE sa.date = ? AND UPPER(COALESCE(s.status, '')) = 'ACTIVE'",
            (date_str,),
        ).fetchall()
    return {str(row["staffId"]): str(row["status"] or "").upper() for row in rows}






def save_attendance_register(date_str: str, register_type: str,
                             statuses: Dict[str, str]) -> None:
    """Atomically saves or clears one day's student or staff attendance register."""
    if register_type == "staff":
        table, id_column = "staff_attendance", "staffId"
    else:
        table, id_column = "student_attendance", "admissionNo"
    with get_connection() as conn:
        for record_id, status in statuses.items():
            normalized = str(status).upper()
            if normalized in ("", "UNMARKED"):
                conn.execute(
                    f"DELETE FROM {table} WHERE date = ? AND {id_column} = ?",
                    (date_str, record_id),
                )
            else:
                conn.execute(
                    f"INSERT OR REPLACE INTO {table} (date, {id_column}, status) "
                    "VALUES (?, ?, ?)",
                    (date_str, record_id, normalized),
                )


def get_daily_attendance_summary(date_str: str) -> Dict[str, int]:
    """Summarizes active student and staff attendance for the dashboard."""
    counts = {"eligible": 0, "marked": 0, "present": 0, "late": 0,
              "absent": 0, "leave": 0}
    with get_connection() as conn:
        counts["eligible"] = int(conn.execute(
            "SELECT COUNT(*) FROM students WHERE UPPER(COALESCE(status, '')) = 'ENROLLED'"
        ).fetchone()[0]) + int(conn.execute(
            "SELECT COUNT(*) FROM staff WHERE UPPER(COALESCE(status, '')) = 'ACTIVE'"
        ).fetchone()[0])
        rows = conn.execute(
            "SELECT UPPER(sa.status) AS status, COUNT(*) AS total "
            "FROM student_attendance sa JOIN students s ON s.admissionNo = sa.admissionNo "
            "WHERE sa.date = ? AND UPPER(COALESCE(s.status, '')) = 'ENROLLED' "
            "GROUP BY UPPER(sa.status) "
            "UNION ALL "
            "SELECT UPPER(sa.status) AS status, COUNT(*) AS total "
            "FROM staff_attendance sa JOIN staff s ON s.staffId = sa.staffId "
            "WHERE sa.date = ? AND UPPER(COALESCE(s.status, '')) = 'ACTIVE' "
            "GROUP BY UPPER(sa.status)",
            (date_str, date_str),
        ).fetchall()
    for row in rows:
        status = str(row["status"] or "").upper()
        total = int(row["total"])
        if status in ("PRESENT", "P"):
            counts["present"] += total
        elif status == "LATE":
            counts["late"] += total
        elif status in ("LEAVE", "EXCUSED"):
            counts["leave"] += total
        elif status in ("ABSENT", "A"):
            counts["absent"] += total
        counts["marked"] += total
    return counts


# --- QUIZZES & MARKS ---

def get_quizzes(class_name: str, subject_name: str) -> List[Dict]:
    quizzes = []
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM quizzes WHERE className = ? AND subjectName = ? ORDER BY date DESC",
            (class_name, subject_name)
        )
        for row in cursor.fetchall():
            quizzes.append({
                "id": row["id"],
                "className": row["className"],
                "subjectName": row["subjectName"],
                "title": row["title"],
                "maxMarks": float(row["maxMarks"] or 0.0),
                "date": row["date"]
            })
    return quizzes


def save_quiz(class_name: str, subject_name: str, title: str, max_marks: float, date_str: str) -> int:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO quizzes (className, subjectName, title, maxMarks, date) VALUES (?, ?, ?, ?, ?)",
            (class_name, subject_name, title, max_marks, date_str)
        )
        conn.commit()
        return cursor.lastrowid


def delete_quiz(quiz_id: int) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
        cursor.execute("DELETE FROM quiz_marks WHERE quizId = ?", (quiz_id,))
        conn.commit()


def get_quiz_marks(quiz_id: int) -> Dict[str, float]:
    marks = {}
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT admissionNo, marksObtained FROM quiz_marks WHERE quizId = ?", (quiz_id,))
        for row in cursor.fetchall():
            marks[row["admissionNo"]] = float(row["marksObtained"] or 0.0)
    return marks


def save_quiz_marks(quiz_id: int, marks_dict: Dict[str, float]) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        for adm, mark in marks_dict.items():
            cursor.execute(
                "INSERT OR REPLACE INTO quiz_marks (quizId, admissionNo, marksObtained) VALUES (?, ?, ?)",
                (quiz_id, adm, mark)
            )
        conn.commit()


# --- ASSIGNMENTS & MARKS ---

def get_assignments(class_name: str, subject_name: str) -> List[Dict]:
    assignments = []
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM assignments WHERE className = ? AND subjectName = ? ORDER BY dueDate DESC",
            (class_name, subject_name)
        )
        for row in cursor.fetchall():
            assignments.append({
                "id": row["id"],
                "className": row["className"],
                "subjectName": row["subjectName"],
                "title": row["title"],
                "maxMarks": float(row["maxMarks"] or 0.0),
                "dueDate": row["dueDate"]
            })
    return assignments


def save_assignment(class_name: str, subject_name: str, title: str, max_marks: float, due_date: str) -> int:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO assignments (className, subjectName, title, maxMarks, dueDate) VALUES (?, ?, ?, ?, ?)",
            (class_name, subject_name, title, max_marks, due_date)
        )
        conn.commit()
        return cursor.lastrowid


def delete_assignment(assignment_id: int) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM assignments WHERE id = ?", (assignment_id,))
        cursor.execute("DELETE FROM assignment_marks WHERE assignmentId = ?", (assignment_id,))
        conn.commit()


def get_assignment_marks(assignment_id: int) -> Dict[str, float]:
    marks = {}
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT admissionNo, marksObtained FROM assignment_marks WHERE assignmentId = ?", (assignment_id,))
        for row in cursor.fetchall():
            marks[row["admissionNo"]] = float(row["marksObtained"] or 0.0)
    return marks


def save_assignment_marks(assignment_id: int, marks_dict: Dict[str, float]) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        for adm, mark in marks_dict.items():
            cursor.execute(
                "INSERT OR REPLACE INTO assignment_marks (assignmentId, admissionNo, marksObtained) VALUES (?, ?, ?)",
                (assignment_id, adm, mark)
            )
        conn.commit()


# --- REMINDERS ---

def get_reminders(staff_id: Optional[str] = None) -> List[TeacherReminder]:
    reminders = []
    with get_connection() as conn:
        cursor = conn.cursor()
        if staff_id and staff_id not in ("MASTER", "ADMIN", ""):
            cursor.execute("SELECT * FROM teacher_reminders WHERE staffId = ? ORDER BY dueDate ASC", (staff_id,))
        else:
            cursor.execute("SELECT * FROM teacher_reminders ORDER BY dueDate ASC")
        for row in cursor.fetchall():
            reminders.append(TeacherReminder(
                id=int(row["id"]),
                staff_id=str(row["staffId"] or "MASTER"),
                title=str(row["title"] or ""),
                description=str(row["description"] or ""),
                due_date=str(row["dueDate"] or ""),
                priority=str(row["priority"] or "Medium"),
                reminder_type=str(row["type"] or "General"),
                status=str(row["status"] or "Pending")
            ))
    return reminders


def save_reminder(r: TeacherReminder) -> int:
    with get_connection() as conn:
        cursor = conn.cursor()
        if r.id == 0:
            cursor.execute(
                "INSERT INTO teacher_reminders (staffId, title, description, dueDate, priority, type, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (r.staff_id, r.title, r.description, r.due_date, r.priority, r.reminder_type, r.status)
            )
            r.id = cursor.lastrowid
        else:
            cursor.execute(
                "UPDATE teacher_reminders SET staffId = ?, title = ?, description = ?, dueDate = ?, priority = ?, type = ?, status = ? WHERE id = ?",
                (r.staff_id, r.title, r.description, r.due_date, r.priority, r.reminder_type, r.status, r.id)
            )
        conn.commit()
        return r.id


def update_reminder_status(reminder_id: int, status: str) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE teacher_reminders SET status = ? WHERE id = ?", (status, reminder_id))
        conn.commit()


def delete_reminder(reminder_id: int) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM teacher_reminders WHERE id = ?", (reminder_id,))
        conn.commit()


# --- TEACHING ASSIGNMENTS ---

DEFAULT_CLASSES = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]
DEFAULT_SUBJECTS = ["English", "Mathematics", "Science", "Urdu", "Computer", "Islamiat"]


def get_available_incharge_classes(staff_id: str = "") -> List[str]:
    """Return classes without an active incharge, while retaining this staff member's class."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT assignedClass FROM staff WHERE UPPER(COALESCE(status, 'ACTIVE')) = 'ACTIVE' "
            "AND TRIM(COALESCE(assignedClass, '')) != '' AND staffId != ?",
            (staff_id or "",),
        ).fetchall()
    occupied = {str(row["assignedClass"]).strip() for row in rows}
    own_class = ""
    if staff_id:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT assignedClass FROM staff WHERE staffId = ?", (staff_id,)
            ).fetchone()
        own_class = str(row["assignedClass"] or "").strip() if row else ""
    return [str(number) for number in range(1, 11)
            if str(number) not in occupied or str(number) == own_class]


def get_teaching_assignments(staff_id: Optional[str] = None) -> List[Tuple[str, str]]:
    """Returns list of (className, subjectName). Defaults to all combinations if none assigned."""
    assignments = []
    with get_connection() as conn:
        cursor = conn.cursor()
        if staff_id and staff_id not in ("MASTER", "ADMIN", ""):
            cursor.execute("SELECT className, subjectName FROM teaching_assignments WHERE staffId = ?", (staff_id,))
        else:
            cursor.execute("SELECT DISTINCT className, subjectName FROM teaching_assignments ORDER BY className, subjectName")
        for row in cursor.fetchall():
            assignments.append((row["className"], row["subjectName"]))

    if not assignments and (not staff_id or staff_id in ("MASTER", "ADMIN", "")):
        for c in DEFAULT_CLASSES:
            for s in DEFAULT_SUBJECTS:
                assignments.append((c, s))
    return assignments


def save_teaching_assignment(staff_id: str, class_name: str, subject_name: str) -> bool:
    with get_connection() as conn:
        cursor = conn.cursor()
        owner = cursor.execute(
            "SELECT staffId FROM teaching_assignments WHERE className = ? AND subjectName = ? "
            "AND staffId != ? LIMIT 1",
            (class_name, subject_name, staff_id),
        ).fetchone()
        if owner:
            return False
        cursor.execute(
            "INSERT OR REPLACE INTO teaching_assignments (staffId, className, subjectName) VALUES (?, ?, ?)",
            (staff_id, class_name, subject_name)
        )
        conn.commit()
        return True


def get_assigned_teaching_subjects(class_name: str) -> Dict[str, str]:
    """Return subjects already assigned for a class, mapped to their staff IDs."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT subjectName, staffId FROM teaching_assignments WHERE className = ? "
            "ORDER BY subjectName, staffId", (class_name,),
        ).fetchall()
    return {str(row["subjectName"]): str(row["staffId"]) for row in rows}


def delete_teaching_assignment(staff_id: str, class_name: str, subject_name: str) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM teaching_assignments WHERE staffId = ? AND className = ? AND subjectName = ?",
            (staff_id, class_name, subject_name)
        )
        conn.commit()


# --- APPLICATION CONFIG & DATA STORE ---

def get_app_data(key: str, default: Optional[str] = None) -> Optional[str]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM application_data WHERE key = ?", (key,))
        row = cursor.fetchone()
        if row:
            return row["value"]
    return default


def save_app_data(key: str, value: str) -> None:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO application_data VALUES (?, ?)", (key, value))
        conn.commit()


# --- OFFICIAL STAMPS & SIGNATURES ---
# Stores the admin's uploaded stamp/signature library. Each item is
# {"id": str, "name": str, "path": str}. The default item is used wherever an
# official stamp or signature is required (ID cards, report cards, etc.).

def _asset_library_key(kind: str) -> str:
    kind = str(kind or "").strip().lower()
    if kind not in ("stamp", "signature"):
        raise ValueError("Asset kind must be 'stamp' or 'signature'.")
    return f"official_{kind}_library"


def _asset_default_key(kind: str) -> str:
    kind = str(kind or "").strip().lower()
    if kind not in ("stamp", "signature"):
        raise ValueError("Asset kind must be 'stamp' or 'signature'.")
    return f"default_{kind}_id"


def get_institution_assets(kind: str) -> List[Dict]:
    """Return the configured stamp or signature library."""
    raw = get_app_data(_asset_library_key(kind), "") or ""
    if not raw:
        return []
    try:
        items = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(items, list):
        return []
    cleaned = []
    for item in items:
        if not isinstance(item, dict):
            continue
        asset_id = str(item.get("id") or "").strip()
        path = str(item.get("path") or "").strip()
        if not asset_id or not path:
            continue
        cleaned.append({
            "id": asset_id,
            "name": str(item.get("name") or "Untitled").strip() or "Untitled",
            "path": path,
        })
    return cleaned


def save_institution_assets(kind: str, items: List[Dict], default_id: str = "") -> None:
    """Persist the stamp/signature library and the chosen default item."""
    key = _asset_library_key(kind)
    cleaned = []
    for item in items:
        if not isinstance(item, dict):
            continue
        asset_id = str(item.get("id") or "").strip()
        path = str(item.get("path") or "").strip()
        if not asset_id or not path:
            continue
        cleaned.append({
            "id": asset_id,
            "name": str(item.get("name") or "Untitled").strip() or "Untitled",
            "path": path,
        })
    default_id = str(default_id or "").strip()
    if default_id and not any(item["id"] == default_id for item in cleaned):
        default_id = ""
    save_app_data(key, json.dumps(cleaned))
    save_app_data(_asset_default_key(kind), default_id)


def get_default_institution_asset(kind: str) -> Optional[Dict]:
    """Return the default stamp or signature, falling back to the first item."""
    items = get_institution_assets(kind)
    if not items:
        return None
    default_id = get_app_data(_asset_default_key(kind), "") or ""
    for item in items:
        if item["id"] == default_id:
            return item
    return items[0]


def get_institution_asset(kind: str, asset_id: str = "") -> Optional[Dict]:
    """Return a specific stamp or signature by ID, or fall back to the default."""
    wanted = str(asset_id or "").strip()
    if wanted == "__none__":
        return None
    if wanted:
        for item in get_institution_assets(kind):
            if item["id"] == wanted:
                return item
    return get_default_institution_asset(kind)


def get_academic_terms(academic_session: str) -> List[Dict]:
    """Return the configured term names and dates for one academic session."""
    raw = get_app_data(f"academic_terms_{academic_session}", "") or ""
    if not raw:
        return []
    try:
        terms = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return terms if isinstance(terms, list) else []


def save_academic_terms(academic_session: str, terms: List[Dict]) -> None:
    """Persist ordered, admin-configured academic terms for one session."""
    save_app_data(f"academic_terms_{academic_session}", json.dumps(terms))


def reconcile_academic_session_terms() -> None:
    """Correct a session label that disagrees with the saved term start year."""
    policy = get_progression_policy()
    session = str(policy.get("academic_session", "")).strip()
    terms = get_academic_terms(session)
    match = re.fullmatch(r"(\d{4})[-/](\d{4})", session)
    if not match or not terms:
        return
    try:
        start_year = date.fromisoformat(str(terms[0].get("start_date", ""))).year
    except (TypeError, ValueError):
        return
    if int(match.group(1)) == start_year:
        return

    corrected_session = f"{start_year}-{start_year + 1}"
    if not get_academic_terms(corrected_session):
        save_academic_terms(corrected_session, terms)
    policy["academic_session"] = corrected_session
    save_progression_policy(policy)


def get_configured_academic_sessions() -> List[str]:
    """List sessions with saved term configuration, newest first."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT key FROM application_data WHERE key LIKE 'academic_terms_%'"
        ).fetchall()
    sessions = []
    for row in rows:
        session = str(row["key"])[len("academic_terms_"):]
        terms = get_academic_terms(session)
        match = re.match(r"^(\d{4})[-/]", session)
        first_start = str(terms[0].get("start_date", ""))[:4] if terms else ""
        if match and first_start.isdigit() and int(match.group(1)) != int(first_start):
            with get_connection() as conn:
                existing_syllabus = conn.execute(
                    "SELECT 1 FROM application_data WHERE key LIKE ? LIMIT 1",
                    (f"curriculum_syllabus_{session}_%",),
                ).fetchone()
            if not existing_syllabus:
                continue
        sessions.append(session)
    return sorted(set(sessions), reverse=True)


def get_curriculum_syllabus(academic_session: str, class_name: str,
                            subject_name: str) -> Dict:
    """Load real chapter/topic records for a class, subject and academic session."""
    key = f"curriculum_syllabus_{academic_session}_{class_name}_{subject_name}"
    raw = get_app_data(key, "") or ""
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def save_curriculum_syllabus(academic_session: str, class_name: str,
                             subject_name: str, syllabus: Dict) -> None:
    """Save the admin-maintained chapter/topic hierarchy for a school subject."""
    key = f"curriculum_syllabus_{academic_session}_{class_name}_{subject_name}"
    save_app_data(key, json.dumps(syllabus, ensure_ascii=False))


# --- WEEKLY TIMETABLE ---

TIMETABLE_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
TIMETABLE_CLASSES = [str(i) for i in range(1, 11)]
DEFAULT_TIMETABLE_SUBJECTS = ["English", "Mathematics", "Science", "Urdu", "Computer", "Islamiat"]

DEFAULT_TIMETABLE_PERIODS = [
    {"period_id": "p1", "label": "Period 1", "start_time": "08:30", "end_time": "09:15", "kind": "lesson"},
    {"period_id": "p2", "label": "Period 2", "start_time": "09:15", "end_time": "10:00", "kind": "lesson"},
    {"period_id": "p3", "label": "Period 3", "start_time": "10:00", "end_time": "10:45", "kind": "lesson"},
    {"period_id": "b1", "label": "Break", "start_time": "10:45", "end_time": "11:00", "kind": "break"},
    {"period_id": "p4", "label": "Period 4", "start_time": "11:00", "end_time": "11:45", "kind": "lesson"},
    {"period_id": "p5", "label": "Period 5", "start_time": "11:45", "end_time": "12:30", "kind": "lesson"},
    {"period_id": "p6", "label": "Period 6", "start_time": "12:30", "end_time": "13:15", "kind": "lesson"},
]


def default_timetable_periods() -> List[Dict]:
    """Returns a fresh copy of the standard bell schedule, including the morning break."""
    return [dict(p) for p in DEFAULT_TIMETABLE_PERIODS]


def default_timetable_slots(periods: List[Dict], legacy: Optional[Dict] = None) -> Dict[Tuple[int, str], Dict]:
    """Builds the standard subject rotation, optionally seeded from the old per-class JSON."""
    lesson_ids = [p["period_id"] for p in periods if p.get("kind") != "break"]
    slots: Dict[Tuple[int, str], Dict] = {}
    for day_index, day in enumerate(TIMETABLE_DAYS):
        values = []
        if legacy and isinstance(legacy, dict):
            raw = legacy.get(day, [])
            if isinstance(raw, list):
                values = raw
        for position, period_id in enumerate(lesson_ids):
            if position < len(values) and str(values[position]).strip():
                subject = str(values[position]).strip()
            elif not values:
                subject = DEFAULT_TIMETABLE_SUBJECTS[
                    (day_index + position) % len(DEFAULT_TIMETABLE_SUBJECTS)
                ]
            else:
                subject = ""
            if subject:
                slots[(day_index, period_id)] = {"subject": subject, "staff_id": ""}
    return slots


def timetable_monday(value=None) -> str:
    """Returns the ISO date of the Monday for a date/ISO string (defaults to today)."""
    if value is None:
        value = date.today()
    elif isinstance(value, str):
        value = date.fromisoformat(value)
    return (value - timedelta(days=value.weekday())).isoformat()


def current_school_week_start(today=None) -> str:
    """Monday of the current school week; weekends point at the upcoming Monday."""
    if today is None:
        today = date.today()
    elif isinstance(today, str):
        today = date.fromisoformat(today)
    if today.weekday() >= 5:
        today += timedelta(days=7 - today.weekday())
    return timetable_monday(today)


def get_timetable_week(week_start: str) -> Optional[Dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT week_start, week_type, label, note, updated_at "
            "FROM timetable_weeks WHERE week_start = ?",
            (week_start,)
        ).fetchone()
    return dict(row) if row else None


def ensure_timetable_week(week_start: str, week_type: str = "normal",
                          label: str = "", note: str = "") -> None:
    """Creates the week record when absent without overwriting an existing type/label."""
    timestamp = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO timetable_weeks "
            "(week_start, week_type, label, note, updated_at) VALUES (?, ?, ?, ?, ?)",
            (week_start, week_type, label, note, timestamp)
        )
        conn.execute(
            "UPDATE timetable_weeks SET updated_at = ? WHERE week_start = ?",
            (timestamp, week_start)
        )
        conn.commit()


def save_timetable_week_meta(week_start: str, week_type: str,
                             label: str = "", note: str = "") -> None:
    timestamp = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO timetable_weeks "
            "(week_start, week_type, label, note, updated_at) VALUES (?, ?, ?, ?, ?)",
            (week_start, week_type, label, note, timestamp)
        )
        conn.execute(
            "UPDATE timetable_weeks SET week_type = ?, label = ?, note = ?, updated_at = ? "
            "WHERE week_start = ?",
            (week_type, label, note, timestamp, week_start)
        )
        conn.commit()


def get_timetable_periods(week_start: str, class_name: str) -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT period_id, label, start_time, end_time, kind, sort_order "
            "FROM timetable_periods WHERE week_start = ? AND class_name = ? "
            "ORDER BY sort_order, period_id",
            (week_start, class_name)
        ).fetchall()
    return [dict(row) for row in rows]


def get_timetable_slots(week_start: str, class_name: str) -> Dict[Tuple[int, str], Dict]:
    slots: Dict[Tuple[int, str], Dict] = {}
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT day_index, period_id, subject, staff_id FROM timetable_slots "
            "WHERE week_start = ? AND class_name = ?",
            (week_start, class_name)
        ).fetchall()
    for row in rows:
        slots[(int(row["day_index"]), str(row["period_id"]))] = {
            "subject": str(row["subject"] or ""),
            "staff_id": str(row["staff_id"] or ""),
        }
    return slots


def replace_timetable_periods(week_start: str, class_name: str, periods: List[Dict]) -> None:
    """Replaces one class's weekly bell schedule while preserving cells with stable period ids."""
    ensure_timetable_week(week_start)
    with get_connection() as conn:
        existing_ids = {
            str(row["period_id"])
            for row in conn.execute(
                "SELECT period_id FROM timetable_periods WHERE week_start = ? AND class_name = ?",
                (week_start, class_name)
            ).fetchall()
        }
        new_ids = {str(p["period_id"]) for p in periods}
        removed = existing_ids - new_ids
        if removed:
            placeholders = ",".join("?" for _ in removed)
            params = [week_start, class_name, *removed]
            conn.execute(
                f"DELETE FROM timetable_slots WHERE week_start = ? AND class_name = ? "
                f"AND period_id IN ({placeholders})",
                params
            )
            conn.execute(
                f"DELETE FROM timetable_periods WHERE week_start = ? AND class_name = ? "
                f"AND period_id IN ({placeholders})",
                params
            )

        break_ids = {
            str(p["period_id"]) for p in periods if str(p.get("kind", "lesson")) == "break"
        }
        if break_ids:
            placeholders = ",".join("?" for _ in break_ids)
            conn.execute(
                f"DELETE FROM timetable_slots WHERE week_start = ? AND class_name = ? "
                f"AND period_id IN ({placeholders})",
                (week_start, class_name, *break_ids)
            )

        for order, period in enumerate(periods):
            kind = "break" if str(period.get("kind", "lesson")) == "break" else "lesson"
            conn.execute(
                "INSERT OR REPLACE INTO timetable_periods "
                "(week_start, class_name, period_id, label, start_time, end_time, kind, sort_order) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    week_start, class_name, str(period["period_id"]),
                    str(period.get("label", "")).strip(),
                    str(period.get("start_time", "")).strip(),
                    str(period.get("end_time", "")).strip(),
                    kind, order
                )
            )
        conn.execute(
            "UPDATE timetable_weeks SET updated_at = ? WHERE week_start = ?",
            (datetime.now().isoformat(timespec="seconds"), week_start)
        )
        conn.commit()


def save_timetable_slots(week_start: str, class_name: str,
                         slots: Dict[Tuple[int, str], Dict]) -> None:
    ensure_timetable_week(week_start)
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM timetable_slots WHERE week_start = ? AND class_name = ?",
            (week_start, class_name)
        )
        for key, value in slots.items():
            if not isinstance(key, tuple) or len(key) != 2:
                continue
            day_index, period_id = key
            subject = str(value.get("subject", "")).strip()
            staff_id = str(value.get("staff_id", "")).strip()
            if not subject and not staff_id:
                continue
            conn.execute(
                "INSERT OR REPLACE INTO timetable_slots "
                "(week_start, class_name, day_index, period_id, subject, staff_id) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (week_start, class_name, int(day_index), str(period_id), subject, staff_id)
            )
        conn.execute(
            "UPDATE timetable_weeks SET updated_at = ? WHERE week_start = ?",
            (datetime.now().isoformat(timespec="seconds"), week_start)
        )
        conn.commit()


def get_timetable_slot_count(week_start: str, class_name: str, period_id: str) -> int:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS total FROM timetable_slots "
            "WHERE week_start = ? AND class_name = ? AND period_id = ? "
            "AND (TRIM(subject) != '' OR TRIM(staff_id) != '')",
            (week_start, class_name, period_id)
        ).fetchone()
    return int(row["total"]) if row else 0


def timetable_week_has_data(week_start: str, class_name: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS total FROM timetable_periods "
            "WHERE week_start = ? AND class_name = ?",
            (week_start, class_name)
        ).fetchone()
    return bool(row and row["total"])


def get_timetable_classes_for_week(week_start: str) -> List[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT class_name FROM timetable_periods WHERE week_start = ? "
            "ORDER BY CAST(class_name AS INTEGER)",
            (week_start,)
        ).fetchall()
    return [str(row["class_name"]) for row in rows]


def get_latest_timetable_week_for_class(class_name: str, before_week: str) -> Optional[str]:
    """Most recent non-holiday week before the selected week that has periods for this class."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT w.week_start FROM timetable_weeks w "
            "JOIN timetable_periods p ON p.week_start = w.week_start "
            "WHERE p.class_name = ? AND w.week_start < ? AND w.week_type != 'holiday' "
            "GROUP BY w.week_start ORDER BY w.week_start DESC LIMIT 1",
            (class_name, before_week)
        ).fetchone()
    return str(row["week_start"]) if row else None


def get_saved_timetable_weeks() -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT w.week_start, w.week_type, w.label, w.note, w.updated_at, "
            "COUNT(DISTINCT p.class_name) AS class_count "
            "FROM timetable_weeks w LEFT JOIN timetable_periods p "
            "ON p.week_start = w.week_start "
            "GROUP BY w.week_start ORDER BY w.week_start DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def copy_timetable_week(source_week: str, target_week: str,
                        scope: str = "all", class_name: str = "") -> Dict:
    """Copies periods and subject cells into a target week. Returns copied/skipped classes."""
    if source_week == target_week:
        return {"copied": [], "skipped": []}

    if scope == "class":
        classes = [class_name] if timetable_week_has_data(source_week, class_name) else []
        skipped = [] if classes else [class_name]
    else:
        classes = get_timetable_classes_for_week(source_week)
        skipped = [c for c in TIMETABLE_CLASSES if c not in classes]

    sources = {cls: source_week for cls in classes}
    result = copy_timetable_sources(sources, target_week)
    result["skipped"] = sorted(
        set(skipped) | set(result["skipped"]),
        key=lambda value: (int(value) if str(value).isdigit() else 9999, str(value)),
    )
    return result


def copy_timetable_selection(source_week: str, target_week: str, class_name: str,
                             scope: str, subject: str = "", day_index: int = 0) -> Dict:
    """Copy one subject for the week or one class-day, preserving other target cells."""
    if source_week == target_week or scope not in {"subject", "day"}:
        return {"copied": [], "skipped": []}

    timestamp = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        periods = conn.execute(
            "SELECT period_id, label, start_time, end_time, kind, sort_order "
            "FROM timetable_periods WHERE week_start = ? AND class_name = ?",
            (source_week, class_name),
        ).fetchall()
        if not periods:
            return {"copied": [], "skipped": [class_name]}

        if scope == "subject":
            rows = conn.execute(
                "SELECT day_index, period_id, subject, staff_id FROM timetable_slots "
                "WHERE week_start = ? AND class_name = ? AND subject = ?",
                (source_week, class_name, subject),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT day_index, period_id, subject, staff_id FROM timetable_slots "
                "WHERE week_start = ? AND class_name = ? AND day_index = ?",
                (source_week, class_name, int(day_index)),
            ).fetchall()
        if not rows:
            return {"copied": [], "skipped": [class_name]}

        conn.execute(
            "INSERT OR IGNORE INTO timetable_weeks "
            "(week_start, week_type, label, note, updated_at) "
            "VALUES (?, 'normal', '', '', ?)",
            (target_week, timestamp),
        )
        conn.executemany(
            "INSERT INTO timetable_periods "
            "(week_start, class_name, period_id, label, start_time, end_time, kind, sort_order) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(week_start, class_name, period_id) DO UPDATE SET "
            "label=excluded.label, start_time=excluded.start_time, end_time=excluded.end_time, "
            "kind=excluded.kind, sort_order=excluded.sort_order",
            [(target_week, class_name, row["period_id"], row["label"], row["start_time"],
              row["end_time"], row["kind"], row["sort_order"]) for row in periods],
        )
        if scope == "subject":
            conn.execute(
                "DELETE FROM timetable_slots WHERE week_start = ? AND class_name = ? AND subject = ?",
                (target_week, class_name, subject),
            )
            conn.executemany(
                "DELETE FROM timetable_slots WHERE week_start = ? AND class_name = ? "
                "AND day_index = ? AND period_id = ?",
                [(target_week, class_name, row["day_index"], row["period_id"]) for row in rows],
            )
        else:
            conn.execute(
                "DELETE FROM timetable_slots WHERE week_start = ? AND class_name = ? AND day_index = ?",
                (target_week, class_name, int(day_index)),
            )
        conn.executemany(
            "INSERT INTO timetable_slots "
            "(week_start, class_name, day_index, period_id, subject, staff_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [(target_week, class_name, row["day_index"], row["period_id"],
              row["subject"], row["staff_id"]) for row in rows],
        )
        conn.execute(
            "UPDATE timetable_weeks SET updated_at = ? WHERE week_start = ?",
            (timestamp, target_week),
        )
    return {"copied": [class_name], "skipped": []}


def get_latest_timetable_sources(target_week: str,
                                classes: Optional[List[str]] = None) -> Dict[str, str]:
    """Finds each class's latest saved non-holiday timetable before target_week."""
    classes = classes or list(TIMETABLE_CLASSES)
    sources = {}
    for class_name in classes:
        source_week = get_latest_timetable_week_for_class(class_name, target_week)
        if source_week:
            sources[class_name] = source_week
    return sources


def copy_timetable_sources(sources: Dict[str, str], target_week: str) -> Dict:
    """Atomically replaces target class schedules using a per-class source-week map."""
    if not sources:
        return {"copied": [], "skipped": []}

    timestamp = datetime.now().isoformat(timespec="seconds")
    copied, skipped = [], []
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO timetable_weeks "
            "(week_start, week_type, label, note, updated_at) VALUES (?, 'normal', '', '', ?)",
            (target_week, timestamp),
        )
        for class_name, source_week in sources.items():
            rows = conn.execute(
                "SELECT period_id, label, start_time, end_time, kind, sort_order "
                "FROM timetable_periods WHERE week_start = ? AND class_name = ? "
                "ORDER BY sort_order, period_id",
                (source_week, class_name),
            ).fetchall()
            if not rows:
                skipped.append(class_name)
                continue
            slot_rows = conn.execute(
                "SELECT day_index, period_id, subject, staff_id FROM timetable_slots "
                "WHERE week_start = ? AND class_name = ?",
                (source_week, class_name),
            ).fetchall()

            conn.execute(
                "DELETE FROM timetable_slots WHERE week_start = ? AND class_name = ?",
                (target_week, class_name),
            )
            conn.execute(
                "DELETE FROM timetable_periods WHERE week_start = ? AND class_name = ?",
                (target_week, class_name),
            )
            conn.executemany(
                "INSERT INTO timetable_periods "
                "(week_start, class_name, period_id, label, start_time, end_time, kind, sort_order) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(target_week, class_name, row["period_id"], row["label"],
                  row["start_time"], row["end_time"], row["kind"], row["sort_order"])
                 for row in rows],
            )
            conn.executemany(
                "INSERT INTO timetable_slots "
                "(week_start, class_name, day_index, period_id, subject, staff_id) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [(target_week, class_name, row["day_index"], row["period_id"],
                  row["subject"], row["staff_id"]) for row in slot_rows],
            )
            copied.append(class_name)

        conn.execute(
            "UPDATE timetable_weeks SET updated_at = ? WHERE week_start = ?",
            (timestamp, target_week),
        )
    return {"copied": copied, "skipped": skipped}


def apply_timetable_structure(source_week: str, source_class: str, target_week: str,
                              target_classes: List[str]) -> List[str]:
    """Copies only the period skeleton to other classes, preserving matching subject cells."""
    periods = get_timetable_periods(source_week, source_class)
    if not periods:
        return []
    ensure_timetable_week(target_week)
    applied = []
    for cls in target_classes:
        if cls == source_class and target_week == source_week:
            continue
        replace_timetable_periods(target_week, cls, periods)
        applied.append(cls)
    return applied


def _seed_timetable_if_needed() -> None:
    """One-time migration from the old per-class JSON timetable into the weekly tables."""
    if get_app_data("timetable_seed_v1"):
        return
    with get_connection() as conn:
        existing = conn.execute("SELECT COUNT(*) AS total FROM timetable_weeks").fetchone()
    if existing and existing["total"]:
        save_app_data("timetable_seed_v1", "1")
        return

    week_start = current_school_week_start()
    ensure_timetable_week(week_start)
    legacy = {}
    raw = get_app_data("timetable_class_1", "")
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                legacy = parsed
        except Exception:
            legacy = {}

    for class_name in TIMETABLE_CLASSES:
        periods = default_timetable_periods()
        seed_legacy = legacy if class_name == "1" else None
        replace_timetable_periods(week_start, class_name, periods)
        save_timetable_slots(
            week_start,
            class_name,
            default_timetable_slots(periods, seed_legacy)
        )
    save_app_data("timetable_seed_v1", "1")


# --- 360° PROFILE DATA AGGREGATION HELPERS ---

def get_student_attendance_history(admission_no: str) -> List[Dict[str, str]]:
    """Returns chronological attendance records for a student."""
    records = []
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT date, status FROM student_attendance WHERE admissionNo = ? ORDER BY date DESC",
            (admission_no,)
        )
        for row in cursor.fetchall():
            records.append({"date": str(row["date"]), "status": str(row["status"])})
    return records


def _fee_month_values(month_key: str) -> Tuple[int, int]:
    try:
        parsed = datetime.strptime(month_key, "%Y_%m")
    except ValueError as exc:
        raise ValueError("Billing month must use YYYY_MM format.") from exc
    return parsed.year, parsed.month


def _validate_transaction_date(value: str) -> str:
    value = str(value).strip()
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Transaction date must use YYYY-MM-DD format.") from exc
    if len(value) != 10:
        raise ValueError("Transaction date must use YYYY-MM-DD format.")
    return value


def create_fee_vouchers(admission_numbers: List[str], month_key: str,
                        tuition: float, it_lab: float, sports: float,
                        utilities: float, due_day: int = 10) -> Dict[str, int]:
    """Creates one immutable monthly charge per student; repeated calls are safe."""
    year, month = _fee_month_values(month_key)
    due_date = date(year, month, min(max(1, int(due_day)), 28)).isoformat()
    tuition, it_lab, sports, utilities = map(
        float, (tuition, it_lab, sports, utilities)
    )
    amount = tuition + it_lab + sports + utilities
    if amount < 0:
        raise ValueError("Voucher amount cannot be negative.")
    created = existing = 0
    timestamp = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        for admission_no in dict.fromkeys(str(value) for value in admission_numbers):
            cursor = conn.execute(
                "INSERT OR IGNORE INTO fee_vouchers "
                "(admissionNo, monthKey, tuition, itLab, sports, utilities, amount, dueDate, createdAt) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (admission_no, month_key, tuition, it_lab, sports, utilities,
                 amount, due_date, timestamp),
            )
            if cursor.rowcount:
                created += 1
            else:
                existing += 1
    return {"created": created, "existing": existing, "total": created + existing}


def create_fee_vouchers_for_class(class_name: str, month_key: str) -> Dict[str, int]:
    """Issues the configured monthly fee voucher to enrolled students in a class."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT admissionNo FROM students WHERE className = ? "
            "AND UPPER(COALESCE(status, '')) = 'ENROLLED' ORDER BY admissionNo",
            (str(class_name),),
        ).fetchall()
    return create_fee_vouchers(
        [str(row["admissionNo"]) for row in rows], month_key,
        float(get_app_data("fee_tuition", "5000")),
        float(get_app_data("fee_itlab", "1000")),
        float(get_app_data("fee_sports", "800")),
        float(get_app_data("fee_utilities", "700")),
        int(get_app_data("fee_dueDay", "10")),
    )


def get_fee_ledger_for_class_month(class_name: str, month_key: str) -> List[Dict]:
    """Returns enrolled students and actual charges/payments for a selected month."""
    _fee_month_values(month_key)
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT s.admissionNo, s.firstName, s.middleName, s.lastName, "
            "v.id AS voucher_id, v.amount AS billed_amount, v.dueDate AS due_date, "
            "COALESCE(p.paid_amount, 0) AS paid_amount, p.paid_date "
            "FROM students s "
            "LEFT JOIN fee_vouchers v ON v.admissionNo = s.admissionNo AND v.monthKey = ? "
            "LEFT JOIN (SELECT voucherId, SUM(amount) AS paid_amount, MAX(paidAt) AS paid_date "
            "FROM fee_payments GROUP BY voucherId) p ON p.voucherId = v.id "
            "WHERE s.className = ? AND UPPER(COALESCE(s.status, '')) = 'ENROLLED' "
            "ORDER BY s.admissionNo",
            (month_key, str(class_name)),
        ).fetchall()
    records = []
    for row in rows:
        billed = float(row["billed_amount"] or 0.0)
        paid = float(row["paid_amount"] or 0.0)
        if row["voucher_id"] is None:
            status = "Not Billed"
            balance = 0.0
        else:
            balance = max(0.0, billed - paid)
            status = "Paid" if balance <= 0.005 else "Partial" if paid > 0 else "Pending"
        full_name = " ".join(
            str(row[key] or "").strip()
            for key in ("firstName", "middleName", "lastName")
            if str(row[key] or "").strip()
        )
        records.append({
            "admission_no": str(row["admissionNo"]),
            "full_name": full_name,
            "voucher_id": row["voucher_id"],
            "billed_amount": billed,
            "paid_amount": paid,
            "balance": balance,
            "due_date": str(row["due_date"] or ""),
            "paid_date": str(row["paid_date"] or ""),
            "status": status,
        })
    return records


def record_fee_payment(voucher_id: int, amount: float, paid_at: str,
                       method: str, reference: str = "") -> int:
    """Records a payment against an issued fee voucher, disallowing overpayment."""
    amount = float(amount)
    method = str(method).strip()
    if amount <= 0:
        raise ValueError("Payment amount must be greater than zero.")
    if not method:
        raise ValueError("Payment method is required.")
    paid_at = _validate_transaction_date(paid_at)
    with get_connection() as conn:
        voucher = conn.execute(
            "SELECT amount FROM fee_vouchers WHERE id = ?", (int(voucher_id),)
        ).fetchone()
        if not voucher:
            raise ValueError("Fee voucher was not found.")
        paid = float(conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM fee_payments WHERE voucherId = ?",
            (int(voucher_id),),
        ).fetchone()[0])
        balance = float(voucher["amount"]) - paid
        if amount > balance + 0.005:
            raise ValueError(f"Payment exceeds the outstanding balance of {balance:.2f}.")
        cursor = conn.execute(
            "INSERT INTO fee_payments (voucherId, amount, paidAt, method, reference) "
            "VALUES (?, ?, ?, ?, ?)",
            (int(voucher_id), amount, str(paid_at), method, str(reference).strip()),
        )
        return int(cursor.lastrowid)


def record_student_fee_payment_oldest_first(admission_no: str, amount: float,
                                            paid_at: str, method: str,
                                            reference: str = "") -> List[Dict]:
    """Allocate one received student payment to the oldest outstanding vouchers first."""
    amount = round(float(amount), 2)
    method = str(method).strip()
    if amount <= 0:
        raise ValueError("Payment amount must be greater than zero.")
    if not method:
        raise ValueError("Payment method is required.")
    paid_at = _validate_transaction_date(paid_at)
    allocations = []
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT v.id, v.monthKey, v.amount, "
            "COALESCE(SUM(p.amount), 0) AS paid "
            "FROM fee_vouchers v LEFT JOIN fee_payments p ON p.voucherId = v.id "
            "WHERE v.admissionNo = ? GROUP BY v.id ORDER BY v.monthKey, v.id",
            (str(admission_no),),
        ).fetchall()
        balances = [
            (row, round(max(0.0, float(row["amount"]) - float(row["paid"])), 2))
            for row in rows
        ]
        total_due = round(sum(balance for _, balance in balances), 2)
        if amount > total_due + 0.005:
            raise ValueError(f"Payment exceeds the student's outstanding balance of {total_due:.2f}.")
        remaining = amount
        for row, balance in balances:
            if remaining <= 0.005:
                break
            applied = min(balance, remaining)
            if applied <= 0:
                continue
            cursor = conn.execute(
                "INSERT INTO fee_payments (voucherId, amount, paidAt, method, reference) "
                "VALUES (?, ?, ?, ?, ?)",
                (int(row["id"]), applied, str(paid_at), method, str(reference).strip()),
            )
            allocations.append({
                "payment_id": int(cursor.lastrowid),
                "voucher_id": int(row["id"]),
                "month_key": str(row["monthKey"]),
                "amount": applied,
            })
            remaining = round(remaining - applied, 2)
    return allocations


def get_fee_payments(voucher_id: int) -> List[Dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, amount, paidAt AS paid_at, method, reference "
            "FROM fee_payments WHERE voucherId = ? ORDER BY paidAt, id",
            (int(voucher_id),),
        ).fetchall()
    return [dict(row) for row in rows]


def get_student_fee_ledger(admission_no: str) -> List[Dict]:
    """Returns only fee vouchers and payment transactions actually recorded."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT v.monthKey AS month_key, v.tuition, v.itLab AS it_lab, "
            "v.sports, v.utilities, v.amount AS total, v.dueDate AS due_date, "
            "COALESCE(p.paid_amount, 0) AS paid_amount, p.paid_date "
            "FROM fee_vouchers v LEFT JOIN ("
            "SELECT voucherId, SUM(amount) AS paid_amount, MAX(paidAt) AS paid_date "
            "FROM fee_payments GROUP BY voucherId) p ON p.voucherId = v.id "
            "WHERE v.admissionNo = ? ORDER BY v.monthKey DESC",
            (admission_no,),
        ).fetchall()
    ledger = []
    for row in rows:
        item = dict(row)
        item["month_label"] = datetime.strptime(item["month_key"], "%Y_%m").strftime("%B %Y")
        item["paid_amount"] = float(item["paid_amount"] or 0.0)
        item["balance"] = max(0.0, float(item["total"]) - item["paid_amount"])
        item["status"] = (
            "Paid" if item["balance"] <= 0.005
            else "Partial" if item["paid_amount"] > 0 else "Pending"
        )
        item["paid_date"] = str(item["paid_date"] or "-")
        ledger.append(item)
    return ledger


def record_payroll_batch(pay_month: str, disbursements: List[Dict],
                         disbursed_at: str, method: str,
                         reference: str = "") -> Dict[str, int]:
    """Atomically records one actual payroll disbursement per employee/month."""
    _fee_month_values(pay_month)
    if not str(method).strip():
        raise ValueError("Payment method is required.")
    disbursed_at = _validate_transaction_date(disbursed_at)
    created = existing = 0
    with get_connection() as conn:
        for item in disbursements:
            staff_id = str(item["staff_id"])
            amount = float(item["amount"])
            if amount <= 0:
                raise ValueError("Payroll amounts must be greater than zero.")
            if not conn.execute(
                "SELECT 1 FROM staff WHERE staffId = ?", (staff_id,)
            ).fetchone():
                raise ValueError(f"Staff member {staff_id} was not found.")
            cursor = conn.execute(
                "INSERT OR IGNORE INTO payroll_disbursements "
                "(staffId, payMonth, amount, disbursedAt, method, reference) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (staff_id, pay_month, amount, str(disbursed_at), str(method).strip(),
                 str(reference).strip()),
            )
            if cursor.rowcount:
                created += 1
            else:
                existing += 1
    return {"created": created, "existing": existing}


def get_payroll_disbursements(pay_month: str) -> Dict[str, Dict]:
    _fee_month_values(pay_month)
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, staffId AS staff_id, payMonth AS pay_month, amount, "
            "disbursedAt AS disbursed_at, method, reference "
            "FROM payroll_disbursements WHERE payMonth = ?",
            (pay_month,),
        ).fetchall()
    return {str(row["staff_id"]): dict(row) for row in rows}


def get_finance_month_summary(month_key: str) -> Dict[str, float]:
    """Returns actual billed, collected, outstanding, and payroll cash movements."""
    _fee_month_values(month_key)
    with get_connection() as conn:
        fee = conn.execute(
            "SELECT COALESCE(SUM(v.amount), 0) AS billed, "
            "COALESCE(SUM(p.paid_amount), 0) AS paid_on_vouchers "
            "FROM fee_vouchers v LEFT JOIN ("
            "SELECT voucherId, SUM(amount) AS paid_amount FROM fee_payments GROUP BY voucherId"
            ") p ON p.voucherId = v.id WHERE v.monthKey = ?",
            (month_key,),
        ).fetchone()
        collected = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM fee_payments "
            "WHERE substr(paidAt, 1, 7) = ?", (month_key.replace("_", "-"),),
        ).fetchone()[0]
        payroll = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM payroll_disbursements "
            "WHERE substr(disbursedAt, 1, 7) = ?", (month_key.replace("_", "-"),),
        ).fetchone()[0]
    billed = float(fee["billed"] or 0.0)
    collected = float(collected or 0.0)
    payroll_paid = float(payroll or 0.0)
    return {
        "billed": billed,
        "collected": collected,
        "outstanding": max(0.0, billed - float(fee["paid_on_vouchers"] or 0.0)),
        "payroll_paid": payroll_paid,
        "net_cashflow": collected - payroll_paid,
    }


def get_student_exam_history(admission_no: str, class_name: Optional[str] = None) -> List[Dict]:
    """Extracts subject-wise marks, totals, percentages, letter grades, and statuses across examination terms."""
    history = []
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM application_data WHERE key LIKE 'exam_results_%'")
        rows = cursor.fetchall()
        for r in rows:
            key = r["key"]
            parts = key.split("_", 3)
            if len(parts) >= 4:
                cls = parts[2]
                term = parts[3]
            elif len(parts) == 3:
                cls = parts[2]
                term = "General Exam"
            else:
                continue

            if class_name and cls != class_name:
                continue

            try:
                data = json.loads(r["value"] or "{}")
                if admission_no in data:
                    subject_scores = data[admission_no]
                    tot = sum(subject_scores.values()) if subject_scores else 0.0
                    max_marks = len(subject_scores) * 100.0 if subject_scores else 600.0
                    pct = (tot / max_marks * 100.0) if max_marks > 0 else 0.0
                    if pct >= 90:
                        grade = "A+"
                    elif pct >= 80:
                        grade = "A"
                    elif pct >= 70:
                        grade = "B"
                    elif pct >= 60:
                        grade = "C"
                    elif pct >= 50:
                        grade = "D"
                    else:
                        grade = "F"
                    status = "Passed" if pct >= 50.0 else "Failed"
                    history.append({
                        "class_name": cls,
                        "term": term,
                        "subjects": subject_scores,
                        "total": tot,
                        "max_marks": max_marks,
                        "percentage": pct,
                        "grade": grade,
                        "status": status
                    })
            except Exception:
                pass
    return sorted(history, key=lambda x: (x["class_name"], x["term"]))


def get_staff_payroll_history(staff_id: str, monthly_salary: float) -> List[Dict]:
    """Returns only recorded payroll disbursements for a staff member."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT payMonth AS month_key, amount, disbursedAt AS disbursed_date, "
            "method, reference FROM payroll_disbursements "
            "WHERE staffId = ? ORDER BY payMonth DESC",
            (staff_id,),
        ).fetchall()
    payroll = []
    for row in rows:
        month_key = str(row["month_key"])
        try:
            month_label = datetime.strptime(month_key, "%Y_%m").strftime("%B %Y")
        except ValueError:
            month_label = month_key
        payroll.append({
            "month_key": month_key,
            "month_label": month_label,
            "salary": float(row["amount"]),
            "allowances": 0.0,
            "net_payable": float(row["amount"]),
            "status": "Disbursed",
            "disbursed_date": str(row["disbursed_date"]),
            "method": str(row["method"]),
            "reference": str(row["reference"] or ""),
        })
    return payroll

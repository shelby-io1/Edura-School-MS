"""
Student ID Card module for Edura.

A single-window workspace with live front/back card previews, class and status
filtering, full-dataset search, student photo uploads, and A4 PDF / print output.
"""
import os
import re
import shutil
from datetime import date
from typing import Optional

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPageLayout, QPageSize, QPainter, QPen, QPixmap
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QHBoxLayout,
    QHeaderView, QLabel, QMessageBox, QPushButton, QSizePolicy, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget
)

import core.database as db
import core.theme as theme
from core.models import Student
from core.widgets import (
    ModernCard, ModernSearchBar, PageHeader, PaginationBar, StatusBadge
)
from modules.id_card_render import (
    CardBranding, PHOTO_DIR, clear_photo_cache, is_landscape_class,
    load_branding, page_count, paint_card, populate_asset_combo,
    render_cards_to_pdf, render_cards_to_printer,
)


class CardPreview(QWidget):
    """Paints the live ID card onto a light preview stage."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.student: Optional[Student] = None
        self.branding = CardBranding("EXCELLENCE SCHOOL SYSTEM", "2025-2026")
        self.side = "front"
        self.fallback_landscape = True
        self.setMinimumHeight(250)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_state(self, student: Optional[Student], branding: CardBranding,
                  side: str, fallback_landscape: bool = True):
        self.student = student
        self.branding = branding or self.branding
        self.side = side
        self.fallback_landscape = fallback_landscape
        self.update()

    def set_side(self, side: str):
        self.side = side
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        stage = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setPen(QPen(QColor("#E2E8F0"), 1))
        painter.setBrush(QColor("#F8FAFC"))
        painter.drawRoundedRect(stage, 10, 10)

        landscape = (
            is_landscape_class(self.student.class_name)
            if self.student is not None else self.fallback_landscape
        )
        card_w, card_h = (860.0, 540.0) if landscape else (540.0, 860.0)
        ratio = card_w / card_h

        available = stage.adjusted(22, 20, -22, -24)
        if available.width() <= 4 or available.height() <= 4:
            return
        if available.width() / available.height() > ratio:
            draw_h = available.height()
            draw_w = draw_h * ratio
        else:
            draw_w = available.width()
            draw_h = draw_w / ratio
        card_rect = QRectF(
            available.center().x() - draw_w / 2,
            available.center().y() - draw_h / 2,
            draw_w, draw_h,
        )

        for grow, alpha in ((12, 10), (7, 16), (3, 22)):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 23, 42, alpha))
            painter.drawRoundedRect(
                card_rect.adjusted(-grow, -grow + 4, grow, grow + 4), 16, 16
            )

        painter.save()
        painter.setClipRect(card_rect)
        painter.translate(card_rect.topLeft())
        painter.scale(card_rect.width() / card_w, card_rect.height() / card_h)
        paint_card(painter, self.student, self.side, landscape, self.branding)
        painter.restore()
        painter.end()


class IDCardView(QWidget):
    PAGE_SIZE = 50

    def __init__(self, parent=None):
        super().__init__(parent)
        self.all_students = []
        self.filtered_students = []
        self.selected_student: Optional[Student] = None
        self.side = "front"
        self.branding = CardBranding("EXCELLENCE SCHOOL SYSTEM", "2025-2026")
        self._updating_table = False

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(220)
        self._search_timer.timeout.connect(self._apply_filters)

        self.init_ui()
        self.refresh_data()

    # ------------------------------------------------------------------ UI

    def init_ui(self):
        theme.apply_page_background(self)
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 24)
        root.setSpacing(18)

        header = PageHeader(
            "Student ID Cards",
            "Build, preview, and print official student identity cards with front and back sides",
        )
        self.btn_pdf = theme.create_secondary_button("Export PDF")
        self.btn_pdf.clicked.connect(self.export_pdf)
        header.add_action(self.btn_pdf)
        self.btn_print = theme.create_primary_button("Print Cards")
        self.btn_print.clicked.connect(self.print_cards)
        header.add_action(self.btn_print)
        root.addWidget(header)

        filter_card = ModernCard()
        filter_lay = QHBoxLayout(filter_card)
        filter_lay.setContentsMargins(18, 12, 18, 12)
        filter_lay.setSpacing(12)

        self.search_input = ModernSearchBar(
            "Search by name, admission #, father, B-Form, or contact..."
        )
        self.search_input.textChanged.connect(self._schedule_filter)
        filter_lay.addWidget(self.search_input, 1)

        self.class_combo = QComboBox()
        self.class_combo.setFixedHeight(38)
        self.class_combo.setFixedWidth(182)
        self.class_combo.addItem("All Classes (1–10)", "")
        for number in range(1, 11):
            self.class_combo.addItem(f"Class {number}", str(number))
        self.class_combo.currentIndexChanged.connect(self._apply_filters)
        filter_lay.addWidget(self.class_combo)

        self.status_combo = QComboBox()
        self.status_combo.setFixedHeight(38)
        self.status_combo.setFixedWidth(148)
        self.status_combo.addItem("Enrolled Only", "ENROLLED")
        self.status_combo.addItem("All Statuses", "")
        self.status_combo.currentIndexChanged.connect(self._apply_filters)
        filter_lay.addWidget(self.status_combo)
        root.addWidget(filter_card)

        body_layout = QHBoxLayout()
        body_layout.setSpacing(18)

        preview_card = ModernCard()
        preview_lay = QVBoxLayout(preview_card)
        preview_lay.setContentsMargins(18, 16, 18, 16)
        preview_lay.setSpacing(11)

        preview_head = QHBoxLayout()
        preview_head.setSpacing(6)
        preview_title = QLabel("CARD PREVIEW")
        preview_title.setFont(theme.font_small())
        preview_title.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-weight: 700; font-size: 10px;"
            " letter-spacing: 0.8px; background: transparent;"
        )
        preview_head.addWidget(preview_title)
        preview_head.addStretch()

        self.btn_front = QPushButton("Front")
        self.btn_back = QPushButton("Back")
        for button in (self.btn_front, self.btn_back):
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(30)
            button.setMinimumWidth(64)
        self.btn_front.clicked.connect(lambda: self._set_side("front"))
        self.btn_back.clicked.connect(lambda: self._set_side("back"))
        preview_head.addWidget(self.btn_front)
        preview_head.addWidget(self.btn_back)
        preview_lay.addLayout(preview_head)

        self.preview = CardPreview()
        preview_lay.addWidget(self.preview, 1)

        self.badge_orientation = StatusBadge("LANDSCAPE", "info")
        self.badge_class = StatusBadge("CLASS —", "primary")
        self.badge_status = StatusBadge("ENROLLED", "success")
        self.badge_photo = StatusBadge("NO PHOTO", "neutral")
        badge_row = QHBoxLayout()
        badge_row.setSpacing(7)
        for badge in (self.badge_orientation, self.badge_class,
                      self.badge_status, self.badge_photo):
            badge_row.addWidget(badge)
        badge_row.addStretch()
        preview_lay.addLayout(badge_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.btn_photo = theme.create_outline_button("Upload Photo")
        self.btn_photo.setToolTip("Choose a JPG, PNG, BMP, or WebP portrait for this student")
        self.btn_photo.clicked.connect(self._choose_photo)
        action_row.addWidget(self.btn_photo)

        self.btn_remove_photo = theme.create_danger_outline_button("Remove Photo")
        self.btn_remove_photo.clicked.connect(self._remove_photo)
        action_row.addWidget(self.btn_remove_photo)
        action_row.addStretch()

        hint = QLabel("Front and back are included when printing.")
        hint.setFont(theme.font_small())
        hint.setStyleSheet(
            f"color: {theme.TEXT_TERTIARY}; font-size: 10.5px; background: transparent;"
        )
        action_row.addWidget(hint)
        preview_lay.addLayout(action_row)

        auth_row = QHBoxLayout()
        auth_row.setSpacing(8)
        lbl_stamp = QLabel("Stamp:")
        lbl_stamp.setFont(theme.font_small())
        lbl_stamp.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-weight: 600;")
        self.stamp_combo = QComboBox()
        self.stamp_combo.setFixedHeight(34)
        self.stamp_combo.currentIndexChanged.connect(self._on_asset_changed)
        auth_row.addWidget(lbl_stamp)
        auth_row.addWidget(self.stamp_combo, 1)

        lbl_sign = QLabel("Signature:")
        lbl_sign.setFont(theme.font_small())
        lbl_sign.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-weight: 600;")
        self.signature_combo = QComboBox()
        self.signature_combo.setFixedHeight(34)
        self.signature_combo.currentIndexChanged.connect(self._on_asset_changed)
        auth_row.addWidget(lbl_sign)
        auth_row.addWidget(self.signature_combo, 1)
        preview_lay.addLayout(auth_row)
        body_layout.addWidget(preview_card, 3)

        list_card = ModernCard()
        list_lay = QVBoxLayout(list_card)
        list_lay.setContentsMargins(16, 14, 16, 14)
        list_lay.setSpacing(10)

        list_head = QHBoxLayout()
        list_title = QLabel("STUDENTS")
        list_title.setFont(theme.font_small())
        list_title.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; font-weight: 700; font-size: 10px;"
            " letter-spacing: 0.8px; background: transparent;"
        )
        list_head.addWidget(list_title)
        list_head.addStretch()
        self.count_badge = StatusBadge("0 students", "info")
        list_head.addWidget(self.count_badge)
        list_lay.addLayout(list_head)

        self.student_table = QTableWidget(0, 4)
        self.student_table.setHorizontalHeaderLabels(["Student", "Class", "Status", "Photo"])
        theme.format_table(self.student_table, 40)
        self.student_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.student_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.student_table.setColumnHidden(2, True)
        self.student_table.itemSelectionChanged.connect(self._on_table_selection)

        table_header = self.student_table.horizontalHeader()
        table_header.setStyleSheet(f"""
            QHeaderView::section {{
                background-color: #F8FAFC;
                color: {theme.TEXT_SECONDARY};
                font-weight: 700;
                font-size: 10.5px;
                letter-spacing: 0.4px;
                padding: 10px 6px;
                border: none;
                border-bottom: 2px solid {theme.BORDER_COLOR};
            }}
        """)
        table_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2, 3):
            table_header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        self.student_table.setColumnWidth(1, 60)
        self.student_table.setColumnWidth(2, 76)
        self.student_table.setColumnWidth(3, 60)
        list_lay.addWidget(self.student_table, 1)

        self.pager = PaginationBar(self.PAGE_SIZE, "students")
        self.pager.page_changed.connect(self._render_list_page)
        list_lay.addWidget(self.pager)
        body_layout.addWidget(list_card, 2)

        root.addLayout(body_layout, 1)
        self._style_toggle(self.btn_front, True)
        self._style_toggle(self.btn_back, False)

    # --------------------------------------------------------------- Data

    def _reload_asset_selectors(self):
        populate_asset_combo(self.stamp_combo, "stamp", self.stamp_combo.currentData() or "")
        populate_asset_combo(self.signature_combo, "signature", self.signature_combo.currentData() or "")

    def _current_branding(self) -> CardBranding:
        return load_branding(
            stamp_id=str(self.stamp_combo.currentData() or ""),
            signature_id=str(self.signature_combo.currentData() or ""),
        )

    def _on_asset_changed(self, *_args):
        self.branding = self._current_branding()
        self._sync_preview()

    def refresh_data(self):
        """Reload branding and students; called whenever the page is opened."""
        self._reload_asset_selectors()
        self.branding = self._current_branding()
        self.all_students = db.get_all_students()
        self._apply_filters()

    def refresh_branding(self):
        self._reload_asset_selectors()
        self.branding = self._current_branding()
        self._sync_preview()

    def _schedule_filter(self):
        self._search_timer.start()

    def _apply_filters(self, *_args):
        self._search_timer.stop()
        query = self.search_input.text().strip().lower()
        class_filter = self.class_combo.currentData() or ""
        status_filter = (self.status_combo.currentData() or "").upper()
        previous_admission = (
            self.selected_student.admission_no if self.selected_student else ""
        )

        filtered = []
        for student in self.all_students:
            if class_filter and str(student.class_name).strip() != class_filter:
                continue
            status = (student.status or "ENROLLED").upper()
            if status_filter and status != status_filter:
                continue
            if query:
                haystack = " ".join([
                    student.admission_no,
                    student.get_full_name(),
                    student.first_name,
                    student.middle_name,
                    student.last_name,
                    student.father_name,
                    student.cnic,
                    student.contact,
                    student.class_name,
                ]).lower()
                if query not in haystack:
                    continue
            filtered.append(student)

        filtered.sort(key=lambda s: (
            int(s.class_name) if str(s.class_name).strip().isdigit() else 0,
            s.get_full_name().lower(),
            s.admission_no,
        ))
        self.filtered_students = filtered

        self.student_table.setColumnHidden(2, status_filter == "ENROLLED")

        match = None
        if previous_admission:
            match = next(
                (s for s in filtered if s.admission_no == previous_admission), None
            )
        self.selected_student = match or (filtered[0] if filtered else None)

        self.pager.reset()
        self._render_list_page()
        self._sync_preview()
        self._update_toolbar_state()

    # --------------------------------------------------------------- List

    def _render_list_page(self, _page=None):
        students = self.filtered_students
        self.pager.set_total(len(students))
        page_size = self.pager.page_size
        start = self.pager.page * page_size
        page_rows = students[start:start + page_size]

        self._updating_table = True
        self.student_table.setUpdatesEnabled(False)
        self.student_table.clearSelection()
        self.student_table.setRowCount(len(page_rows))
        for row, student in enumerate(page_rows):
            name_item = QTableWidgetItem(student.get_full_name())
            name_item.setData(Qt.ItemDataRole.UserRole, student.admission_no)
            name_item.setToolTip(
                f"{student.get_full_name()} · Adm #{student.admission_no}"
            )
            self.student_table.setItem(row, 0, name_item)

            class_item = QTableWidgetItem(str(student.class_name))
            class_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.student_table.setItem(row, 1, class_item)

            status_item = QTableWidgetItem((student.status or "ENROLLED").upper())
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.student_table.setItem(row, 2, status_item)

            has_photo = bool(student.photo_path and os.path.isfile(student.photo_path))
            photo_item = QTableWidgetItem("Yes" if has_photo else "—")
            photo_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            photo_item.setToolTip("Photo on file" if has_photo else "No photo uploaded")
            self.student_table.setItem(row, 3, photo_item)
        self.student_table.setUpdatesEnabled(True)
        self._updating_table = False

        if self.selected_student is not None:
            selected_adm = self.selected_student.admission_no
            for row, student in enumerate(page_rows):
                if student.admission_no == selected_adm:
                    self._updating_table = True
                    self.student_table.selectRow(row)
                    self._updating_table = False
                    break

    def _on_table_selection(self):
        if self._updating_table:
            return
        rows = self.student_table.selectionModel().selectedRows()
        if not rows:
            return
        index = self.pager.page * self.pager.page_size + rows[0].row()
        if 0 <= index < len(self.filtered_students):
            self.selected_student = self.filtered_students[index]
            self._sync_preview()

    # ------------------------------------------------------------ Preview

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
        self.preview.set_side(side)

    def _sync_preview(self):
        student = self.selected_student
        fallback_landscape = True
        selected_class = self.class_combo.currentData() or ""
        if selected_class:
            fallback_landscape = is_landscape_class(selected_class)
        self.preview.set_state(student, self.branding, self.side, fallback_landscape)

        has_student = student is not None
        for badge in (self.badge_orientation, self.badge_class,
                      self.badge_status, self.badge_photo):
            badge.setVisible(has_student)
        self.btn_photo.setEnabled(has_student)
        self.btn_remove_photo.setVisible(False)
        if not has_student:
            self.btn_photo.setText("Upload Photo")
            return

        landscape = is_landscape_class(student.class_name)
        self.badge_orientation.setText("LANDSCAPE" if landscape else "PORTRAIT")
        self.badge_orientation.set_variant("info" if landscape else "primary")
        self.badge_class.setText(f"CLASS {student.class_name}")

        status = (student.status or "ENROLLED").upper()
        self.badge_status.setText(status)
        self.badge_status.set_variant(
            "success" if status == "ENROLLED"
            else ("warning" if status == "TRANSFERRED" else "neutral")
        )

        has_photo = bool(student.photo_path and os.path.isfile(student.photo_path))
        self.badge_photo.setText("PHOTO ON FILE" if has_photo else "NO PHOTO")
        self.badge_photo.set_variant("success" if has_photo else "neutral")
        self.btn_photo.setText("Change Photo" if has_photo else "Upload Photo")
        self.btn_remove_photo.setVisible(has_photo)

    def _update_toolbar_state(self):
        count = len(self.filtered_students)
        self.count_badge.setText(f"{count:,} student{'s' if count != 1 else ''}")
        self.count_badge.set_variant("info" if count else "neutral")
        self.btn_print.setEnabled(count > 0)
        self.btn_pdf.setEnabled(count > 0)
        tooltip = (
            f"Print front and back cards for all {count:,} students in the current filter"
            if count else "No students match the current filters"
        )
        self.btn_print.setToolTip(tooltip)
        self.btn_pdf.setToolTip(tooltip)

    # -------------------------------------------------------------- Photos

    def _choose_photo(self):
        if not self.selected_student:
            return
        start_dir = ""
        current = self.selected_student.photo_path
        if current and os.path.isfile(current):
            start_dir = os.path.dirname(current)
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Upload Student Photo",
            start_dir,
            "Image Files (*.png *.jpg *.jpeg *.bmp *.webp *.jfif)",
        )
        if not path:
            return
        ok, message = self.apply_student_photo(self.selected_student, path)
        if not ok:
            QMessageBox.warning(self, "Photo Upload Failed", message)

    def apply_student_photo(self, student: Student, source_path: str):
        """Validate, copy, and persist a student photo. Returns (ok, message)."""
        source_path = os.path.abspath(source_path)
        pixmap = QPixmap(source_path)
        if pixmap.isNull():
            return False, "The selected file could not be read as an image."

        extension = os.path.splitext(source_path)[1].lower()
        if extension not in (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".jfif"):
            extension = ".png"

        target = ""
        copied = False
        old_path = student.photo_path or ""
        try:
            os.makedirs(PHOTO_DIR, exist_ok=True)
            stem = re.sub(r"[^A-Za-z0-9_-]+", "_", student.admission_no).strip("_")
            target = os.path.join(PHOTO_DIR, f"{stem or 'student'}{extension}")
            if os.path.abspath(source_path) != os.path.abspath(target):
                shutil.copy2(source_path, target)
                copied = True

            student.photo_path = target
            try:
                db.save_student(student)
            except Exception:
                student.photo_path = old_path
                if copied:
                    try:
                        os.remove(target)
                    except OSError:
                        pass
                raise
        except Exception as exc:
            return False, f"The photo could not be saved:\n{exc}"

        clear_photo_cache()
        self._remove_managed_photo(old_path, keep=target)
        self._render_list_page()
        self._sync_preview()
        return True, target

    def _remove_photo(self):
        student = self.selected_student
        if not student or not student.photo_path:
            return
        answer = QMessageBox.question(
            self,
            "Remove Student Photo",
            f"Remove the ID photo for {student.get_full_name()}?\n"
            "The card will use the default silhouette.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        old_path = student.photo_path
        student.photo_path = ""
        try:
            db.save_student(student)
        except Exception as exc:
            student.photo_path = old_path
            QMessageBox.critical(
                self, "Photo Removal Failed", f"The photo could not be removed:\n{exc}"
            )
            return

        clear_photo_cache()
        self._remove_managed_photo(old_path)
        self._render_list_page()
        self._sync_preview()

    @staticmethod
    def _remove_managed_photo(path: str, keep: str = ""):
        if not path:
            return
        try:
            absolute = os.path.abspath(path)
            photo_root = os.path.abspath(PHOTO_DIR)
            if os.path.commonpath([absolute, photo_root]) != photo_root:
                return
            if keep and os.path.abspath(keep) == absolute:
                return
            if os.path.isfile(absolute):
                os.remove(absolute)
        except (OSError, ValueError):
            pass

    # ----------------------------------------------------------- Print/PDF

    def _confirm_batch(self, action: str) -> bool:
        count = len(self.filtered_students)
        if count <= 60:
            return True
        pages = page_count(self.filtered_students)
        answer = QMessageBox.question(
            self,
            f"{action} {count:,} Cards?",
            f"The current filter contains {count:,} students.\n\n"
            f"This will produce {pages:,} A4 pages (front and back sides).\n"
            "Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def export_pdf(self):
        students = list(self.filtered_students)
        if not students or not self._confirm_batch("Export"):
            return

        default_name = f"Student_ID_Cards_{date.today().strftime('%Y%m%d')}.pdf"
        start_dir = os.path.join(os.path.expanduser("~"), default_name)
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Student ID Cards", start_dir, "PDF Files (*.pdf)"
        )
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"

        try:
            pages = render_cards_to_pdf(path, students, self.branding)
        except Exception as exc:
            QMessageBox.critical(
                self, "PDF Export Failed", f"The PDF could not be created:\n{exc}"
            )
            return

        QMessageBox.information(
            self,
            "Export Complete",
            f"Exported {len(students):,} student ID cards "
            f"({pages:,} pages, front and back) to:\n\n{path}",
        )

    def print_cards(self):
        students = list(self.filtered_students)
        if not students or not self._confirm_batch("Print"):
            return

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageOrientation(QPageLayout.Orientation.Portrait)
        printer.setFullPage(True)
        printer.setResolution(600)
        try:
            printer.setDocName("Student ID Cards")
        except Exception:
            pass

        dialog = QPrintDialog(printer, self)
        dialog.setWindowTitle("Print Student ID Cards")
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        # Keep our own sheet margins even if the dialog changed the page setup.
        printer.setFullPage(True)
        try:
            render_cards_to_printer(printer, students, self.branding)
        except Exception as exc:
            QMessageBox.critical(
                self, "Print Failed", f"The cards could not be printed:\n{exc}"
            )

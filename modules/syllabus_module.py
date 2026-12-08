"""Admin-managed school curriculum and syllabus coverage tracker."""
from datetime import date
import re
import uuid
import copy

from PySide6.QtCore import Qt, Signal, QSize, QTimer
from PySide6.QtGui import QFont, QTextDocument
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QTabWidget,
    QProgressBar, QMessageBox, QTreeWidget, QTreeWidgetItem, QDialog, QFrame,
    QFormLayout, QLineEdit, QTextEdit, QHeaderView, QButtonGroup, QRadioButton,
)

import core.theme as theme
import core.database as db
from core.widgets import ModernCard, PageHeader


STATUSES = ("Not started", "In progress", "Completed")


class SyllabusTreeWidget(QTreeWidget):
    resized = Signal()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resized.emit()


class CopySyllabusDialog(QDialog):
    """Choose copy destination and syllabus scope in one dialog."""

    def __init__(self, source_session, class_name, subject_name, source_chapters,
                 terms, current_term_index, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Copy Syllabus")
        self.setModal(True)
        self.setMinimumWidth(520)
        match = re.fullmatch(r"(\d{4})([-/])(\d{4})", source_session.strip())
        next_session = (
            f"{int(match.group(1)) + 1}{match.group(2)}{int(match.group(3)) + 1}"
            if match else ""
        )
        self.source_session = source_session
        self.class_name = class_name
        self.subject_name = subject_name
        self.scope = "whole"
        self.destination = "next_term"
        self.current_term_index = current_term_index
        self.terms = terms
        self.next_session = next_session
        self.topic_records = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        title = QLabel("Copy Syllabus")
        title.setFont(theme.font_h2())
        title.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800;")
        layout.addWidget(title)
        source = QLabel(
            f"From {source_session} · Class {class_name} · {subject_name}"
        )
        source.setStyleSheet(f"color: {theme.PRIMARY}; font-weight: 700;")
        layout.addWidget(source)

        form = QFormLayout()
        self.destination_combo = QComboBox()
        self.destination_combo.setFixedHeight(38)
        can_copy_to_term = current_term_index >= 0 and current_term_index + 1 < len(terms)
        if can_copy_to_term:
            next_term_name = terms[current_term_index + 1].get("name", "next term")
            self.destination_combo.addItem(
                f"Next term · {next_term_name}", "next_term"
            )
        if next_session:
            self.destination_combo.addItem(
                f"Next academic year · {next_session}", "next_year"
            )
        if not self.destination_combo.count():
            self.destination_combo.addItem("No next term or academic year configured", "none")
            self.destination_combo.setEnabled(False)
        form.addRow("Copy destination:", self.destination_combo)
        layout.addLayout(form)

        card = QFrame()
        card.setStyleSheet(
            f"QFrame {{ background: {theme.SURFACE}; border: 1px solid "
            f"{theme.BORDER_COLOR}; border-radius: 10px; }}"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(8)
        self.radio_whole = QRadioButton("Copy all topics in the current term")
        self.radio_selected = QRadioButton("Copy selected topics (0)")
        self.radio_whole.setChecked(True)
        radio_style = f"""
            QRadioButton {{ color: {theme.TEXT_PRIMARY}; spacing: 5px; }}
            QRadioButton:checked {{ color: {theme.PRIMARY}; font-weight: 700; }}
            QRadioButton::indicator {{ width: 15px; height: 15px; border: 2px solid #94A3B8; border-radius: 8px; background: white; }}
            QRadioButton::indicator:checked {{ border-color: {theme.PRIMARY}; background-color: {theme.PRIMARY}; }}
        """
        self.radio_whole.setStyleSheet(radio_style)
        self.radio_selected.setStyleSheet(radio_style)
        group = QButtonGroup(self)
        group.addButton(self.radio_whole)
        group.addButton(self.radio_selected)
        self.radio_whole.toggled.connect(self._update_summary)
        self.radio_selected.toggled.connect(self._update_summary)
        self.destination_combo.currentIndexChanged.connect(self._update_summary)
        card_layout.addWidget(self.radio_whole)
        card_layout.addWidget(self.radio_selected)
        self.topic_tree = QTreeWidget()
        self.topic_tree.setHeaderHidden(True)
        self.topic_tree.setRootIsDecorated(True)
        self.topic_tree.setMinimumHeight(150)
        self.topic_tree.setMaximumHeight(220)
        self.topic_tree.setStyleSheet(
            f"QTreeWidget {{ background: {theme.SURFACE}; color: {theme.TEXT_PRIMARY}; "
            f"border: 1px solid {theme.BORDER_COLOR}; border-radius: 8px; }}"
        )
        for chapter in source_chapters:
            chapter_item = QTreeWidgetItem([chapter.get("title", "Chapter")])
            chapter_item.setFlags(Qt.ItemIsEnabled)
            for topic in chapter.get("topics", []):
                topic_item = QTreeWidgetItem([topic.get("title", "Topic")])
                topic_item.setFlags(topic_item.flags() | Qt.ItemIsUserCheckable)
                topic_item.setCheckState(0, Qt.Unchecked)
                topic_item.setData(0, Qt.UserRole, len(self.topic_records))
                self.topic_records.append((chapter, topic))
                chapter_item.addChild(topic_item)
            self.topic_tree.addTopLevelItem(chapter_item)
            chapter_item.setExpanded(True)
        self.topic_tree.itemChanged.connect(self._topic_selection_changed)
        card_layout.addWidget(self.topic_tree)
        layout.addWidget(card)

        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        self.summary.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 11.5px;")
        layout.addWidget(self.summary)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = theme.create_outline_button("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.copy_button = theme.create_primary_button("Copy")
        self.copy_button.clicked.connect(self._accept_if_valid)
        buttons.addWidget(self.copy_button)
        layout.addLayout(buttons)
        self._update_summary()

    def _topic_selection_changed(self, *_args):
        count = len(self.selected_topics())
        self.radio_selected.setText(f"Copy selected topics ({count})")
        self._update_summary()

    def selected_topics(self):
        selected = []
        for chapter_index in range(self.topic_tree.topLevelItemCount()):
            chapter_item = self.topic_tree.topLevelItem(chapter_index)
            for topic_index in range(chapter_item.childCount()):
                topic_item = chapter_item.child(topic_index)
                if topic_item.checkState(0) == Qt.Checked:
                    record_index = topic_item.data(0, Qt.UserRole)
                    selected.append(self.topic_records[record_index])
        return selected

    def _update_summary(self, *_args):
        self.destination = self.destination_combo.currentData()
        whole = self.radio_whole.isChecked()
        self.scope = "whole" if whole else "selected"
        if self.destination == "none":
            self.summary.setText("Configure academic terms and the academic year before copying.")
            if hasattr(self, "copy_button"):
                self.copy_button.setEnabled(False)
            return
        self.radio_whole.setText(
            "Copy all topics in the current term" if self.destination == "next_term"
            else "Copy the complete syllabus for this class and subject"
        )
        if self.destination == "next_term":
            target_term = self.terms[self.current_term_index + 1].get("name", "next term")
            mode = "all topics in this term" if whole else "the selected topics"
            summary = f"Copy {mode} to {target_term} in {self.source_session}."
        else:
            mode = "the complete syllabus" if whole else "the selected topics"
            summary = f"Copy {mode} to {self.next_session}."
            configured = db.get_academic_terms(self.next_session) if self.next_session else []
            if not configured:
                summary += " Terms will be created in the same order; set their dates in IT Settings before use."
        summary += " Copied topics start as Not started; the source stays unchanged."
        selected_count = len(self.selected_topics())
        if not whole and selected_count == 0:
            summary = "Select one or more topics from the list below. " + summary
        self.summary.setText(summary)
        if hasattr(self, "copy_button"):
            self.copy_button.setEnabled(
                self.destination in ("next_term", "next_year")
                and (whole or selected_count > 0)
            )

    def _accept_if_valid(self):
        if self.destination not in ("next_term", "next_year"):
            return
        if self.scope == "selected" and not self.selected_topics():
            return
        self.target_session_value = self.next_session if self.destination == "next_year" else self.source_session
        self.accept()


class SyllabusItemDialog(QDialog):
    """Small editor for one chapter or topic."""

    def __init__(self, title: str, item_title: str = "", objectives: str = "",
                 is_chapter: bool = False, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        heading = QLabel(title)
        heading.setFont(theme.font_h2())
        heading.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800;")
        layout.addWidget(heading)

        form = QFormLayout()
        form.setSpacing(12)
        self.name_edit = QLineEdit(item_title)
        self.name_edit.setPlaceholderText("Chapter name" if is_chapter else "Topic name")
        self.name_edit.setFixedHeight(38)
        form.addRow("Chapter:" if is_chapter else "Topic:", self.name_edit)
        self.objectives_edit = QTextEdit()
        self.objectives_edit.setPlaceholderText("Optional learning objectives or teacher notes")
        self.objectives_edit.setFixedHeight(100)
        self.objectives_edit.setPlainText(objectives)
        if not is_chapter:
            form.addRow("Objectives / notes:", self.objectives_edit)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = theme.create_outline_button("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        save = theme.create_primary_button("Save")
        save.clicked.connect(self._accept_if_valid)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def _accept_if_valid(self):
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Missing Name", "Enter a chapter or topic name.")
            return
        self.accept()

    def values(self):
        return self.name_edit.text().strip(), self.objectives_edit.toPlainText().strip()


class SyllabusView(QWidget):
    """Stores real chapter/topic content and progress for each class and subject."""

    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.terms = []
        self.data = {"terms": {}}
        self.term_trees = {}
        self.dirty = False
        self._loading = False
        self._loaded_class = ""
        self._loaded_subject = ""
        self._loaded_session = ""
        self.init_ui()

    def init_ui(self):
        theme.apply_page_background(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)

        header = PageHeader(
            "Curriculum & Syllabus",
            "Build the real class syllabus and track topic coverage by academic term",
        )
        self.btn_save = theme.create_primary_button("Save Curriculum")
        self.btn_save.setFixedHeight(38)
        self.btn_save.clicked.connect(self.save_current_syllabus)
        header.add_action(self.btn_save)
        layout.addWidget(header)

        filter_card = ModernCard()
        filter_row = QHBoxLayout(filter_card)
        filter_row.setContentsMargins(18, 12, 18, 12)
        filter_row.setSpacing(10)

        filter_row.addWidget(self._filter_label("Academic year:"))
        self.session_combo = QComboBox()
        self.session_combo.currentIndexChanged.connect(self._selection_changed)
        filter_row.addWidget(self.session_combo)
        filter_row.addSpacing(12)

        filter_row.addWidget(self._filter_label("Class:"))
        self.class_combo = QComboBox()
        self.class_combo.addItems([f"Class {i}" for i in range(1, 11)])
        self.class_combo.currentIndexChanged.connect(self._selection_changed)
        filter_row.addWidget(self.class_combo)

        filter_row.addWidget(self._filter_label("Subject:"))
        self.subject_combo = QComboBox()
        self.subject_combo.addItems(db.DEFAULT_SUBJECTS)
        self.subject_combo.currentIndexChanged.connect(self._selection_changed)
        filter_row.addWidget(self.subject_combo)
        filter_row.addStretch(1)

        self.coverage_label = QLabel("Coverage: 0%")
        self.coverage_label.setFont(theme.font_bold())
        filter_row.addWidget(self.coverage_label)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setFixedWidth(150)
        filter_row.addWidget(self.progress_bar)
        layout.addWidget(filter_card)

        actions_card = ModernCard()
        actions = QHBoxLayout(actions_card)
        actions.setContentsMargins(14, 10, 14, 10)
        actions.setSpacing(8)
        self.btn_add_chapter = theme.create_primary_button("+ Add Chapter")
        self.btn_add_chapter.clicked.connect(self.add_chapter)
        actions.addWidget(self.btn_add_chapter)
        self.btn_add_topic = theme.create_outline_button("+ Add Topic")
        self.btn_add_topic.clicked.connect(self.add_topic)
        actions.addWidget(self.btn_add_topic)
        self.btn_copy = theme.create_outline_button("Copy")
        self.btn_copy.setToolTip(
            "Copy this term or selected topics to the next term or academic year."
        )
        self.btn_copy.clicked.connect(self.copy_syllabus)
        actions.addWidget(self.btn_copy)
        actions.addStretch(1)
        self.save_state_label = QLabel("")
        self.save_state_label.setFont(theme.font_small())
        self.save_state_label.setStyleSheet(f"color: {theme.TEXT_SECONDARY};")
        actions.addWidget(self.save_state_label)
        layout.addWidget(actions_card)

        self.tabs_card = ModernCard()
        self.tabs_layout = QVBoxLayout(self.tabs_card)
        self.tabs_layout.setContentsMargins(14, 14, 14, 14)
        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self._update_actions)
        self.tabs_layout.addWidget(self.tabs)
        self.setup_hint = QLabel(
            "Set up term names and dates in IT Support & System Configuration first."
        )
        self.setup_hint.setWordWrap(True)
        self.setup_hint.setAlignment(Qt.AlignCenter)
        self.setup_hint.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; padding: 24px;")
        self.tabs_layout.addWidget(self.setup_hint)
        layout.addWidget(self.tabs_card, 1)

        self.load_syllabus()

    @staticmethod
    def _filter_label(text):
        label = QLabel(text)
        label.setFont(theme.font_bold())
        return label

    def _session(self):
        if hasattr(self, "session_combo") and self.session_combo.currentText().strip():
            return self.session_combo.currentText().strip()
        policy = db.get_progression_policy()
        return str(policy.get("academic_session", "2025-2026")).strip() or "2025-2026"

    def load_syllabus(self):
        """Refresh the current saved selection, preserving any unsaved edits."""
        if self.dirty and self._loaded_session:
            return
        self._refresh_session_options()
        self._load_selection()

    def _refresh_session_options(self, selected=None):
        active = str(db.get_progression_policy().get("academic_session", "2025-2026"))
        current = selected or self._session() or active
        sessions = set(db.get_configured_academic_sessions())
        sessions.add(active)
        sessions.add(current)
        self.session_combo.blockSignals(True)
        self.session_combo.clear()
        for session in sorted(sessions, reverse=True):
            self.session_combo.addItem(session)
        self.session_combo.setCurrentText(current)
        self.session_combo.blockSignals(False)

    def _selection_changed(self, *_args):
        if self._loading:
            return
        new_class = self.class_combo.currentText().replace("Class ", "")
        new_subject = self.subject_combo.currentText()
        new_session = self.session_combo.currentText().strip()
        if self.dirty:
            answer = QMessageBox.question(
                self, "Unsaved Curriculum Changes",
                "Save your syllabus changes before switching class or subject?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            )
            if answer == QMessageBox.Cancel:
                self._loading = True
                old_index = self.class_combo.findText(f"Class {self._loaded_class}")
                self.class_combo.setCurrentIndex(max(0, old_index))
                self.subject_combo.setCurrentText(self._loaded_subject)
                self.session_combo.setCurrentText(self._loaded_session)
                self._loading = False
                return
            if answer == QMessageBox.Yes and not self.save_current_syllabus():
                return
        self._load_selection(new_class, new_subject, new_session)

    def _load_selection(self, class_name=None, subject_name=None, session=None):
        self._loading = True
        self._loaded_session = session or self._session()
        self._loaded_class = class_name or self.class_combo.currentText().replace("Class ", "")
        self._loaded_subject = subject_name or self.subject_combo.currentText()
        self.terms = db.get_academic_terms(self._loaded_session)
        self.data = db.get_curriculum_syllabus(
            self._loaded_session, self._loaded_class, self._loaded_subject
        )
        self.data.setdefault("terms", {})
        for term in self.terms:
            self.data["terms"].setdefault(term.get("id", ""), {"chapters": []})
        self._build_tabs()
        self.dirty = False
        self.save_state_label.setText("Saved")
        self._update_progress()
        self._loading = False

    def _build_tabs(self):
        while self.tabs.count():
            widget = self.tabs.widget(0)
            self.tabs.removeTab(0)
            widget.deleteLater()
        self.term_trees = {}
        has_terms = bool(self.terms)
        self.tabs.setVisible(has_terms)
        self.setup_hint.setVisible(not has_terms)
        for index, term in enumerate(self.terms):
            tab = QWidget()
            tab_layout = QVBoxLayout(tab)
            tab_layout.setContentsMargins(8, 8, 8, 8)
            tree = SyllabusTreeWidget()
            tree.setColumnCount(4)
            tree.setHeaderLabels(["Chapter / Topic", "Learning objectives / notes", "Progress", "Actions"])
            for column in range(4):
                tree.headerItem().setTextAlignment(column, Qt.AlignCenter)
            tree.setAlternatingRowColors(True)
            tree.setStyleSheet(
                f"QTreeWidget::item:selected {{ background-color: {theme.PRIMARY_LIGHT}; "
                f"color: {theme.TEXT_PRIMARY}; }} "
                f"QTreeWidget::item:hover {{ background-color: {theme.SURFACE_MUTED}; }}"
            )
            tree.setRootIsDecorated(True)
            tree.setWordWrap(True)
            tree.setSelectionMode(QTreeWidget.ExtendedSelection)
            tree.setEditTriggers(QTreeWidget.NoEditTriggers)
            tree.header().setSectionResizeMode(0, QHeaderView.Fixed)
            tree.header().setSectionResizeMode(1, QHeaderView.Stretch)
            tree.header().setSectionResizeMode(2, QHeaderView.Fixed)
            tree.header().setSectionResizeMode(3, QHeaderView.Fixed)
            tree.setColumnWidth(0, 180)
            tree.setColumnWidth(2, 285)
            tree.setColumnWidth(3, 150)
            tree.setMinimumHeight(330)
            tree.itemSelectionChanged.connect(self._update_actions)
            tree.resized.connect(
                lambda current_tree=tree: QTimer.singleShot(
                    0, lambda: self._fit_topic_rows(current_tree)
                )
            )
            self.term_trees[term.get("id", "")] = tree
            tab_layout.addWidget(tree)
            self._populate_tree(term, tree)
            QTimer.singleShot(0, lambda current_tree=tree: self._fit_topic_rows(current_tree))
            title = str(term.get("name", f"Term {index + 1}"))
            start = self._short_date(term.get("start_date", ""))
            end = self._short_date(term.get("end_date", ""))
            date_label = f"  ·  {start} – {end}" if start and end else ""
            self.tabs.addTab(tab, title + date_label)
        self._update_actions()

    @staticmethod
    def _short_date(value):
        try:
            return date.fromisoformat(value).strftime("%d %b %Y")
        except (TypeError, ValueError):
            return ""

    def _term_record(self, term_id):
        record = self.data.setdefault("terms", {}).setdefault(term_id, {"chapters": []})
        record.setdefault("chapters", [])
        return record

    def _populate_tree(self, term, tree):
        term_id = term.get("id", "")
        for chapter in self._term_record(term_id).get("chapters", []):
            chapter_item = QTreeWidgetItem([chapter.get("title", ""), "", "", ""])
            chapter_item.setData(0, Qt.UserRole, ("chapter", chapter.get("id")))
            chapter_item.setFont(0, theme.font_bold())
            for column in range(4):
                chapter_item.setSizeHint(column, QSize(0, 48))
            tree.addTopLevelItem(chapter_item)
            tree.setItemWidget(chapter_item, 3, self._row_actions(
                "chapter", term_id, chapter.get("id")
            ))
            for topic in chapter.get("topics", []):
                item = QTreeWidgetItem([
                    topic.get("title", ""), topic.get("objectives", ""), "", ""
                ])
                item.setData(0, Qt.UserRole, ("topic", topic.get("id")))
                for column in range(4):
                    item.setSizeHint(column, QSize(0, 48))
                chapter_item.addChild(item)
                status_widget = QWidget()
                status_layout = QHBoxLayout(status_widget)
                status_layout.setContentsMargins(4, 0, 2, 0)
                status_layout.setSpacing(4)
                status_group = QButtonGroup(status_widget)
                status_group.setExclusive(True)
                value = topic.get("status", STATUSES[0])
                value = value if value in STATUSES else STATUSES[0]
                for label, status_value in (
                    ("Not started", "Not started"),
                    ("In progress", "In progress"),
                    ("Completed", "Completed"),
                ):
                    radio = QRadioButton(label)
                    radio.setStyleSheet(
                        f"QRadioButton {{ color: {theme.TEXT_PRIMARY}; spacing: 5px; }}"
                        f"QRadioButton:checked {{ color: {theme.PRIMARY}; font-weight: 700; }}"
                        f"QRadioButton::indicator {{ width: 15px; height: 15px; "
                        "border: 2px solid #94A3B8; border-radius: 8px; background: white; }"
                        f"QRadioButton::indicator:checked {{ border-color: {theme.PRIMARY}; "
                        f"background-color: {theme.PRIMARY}; }}"
                    )
                    radio.setChecked(value == status_value)
                    radio.toggled.connect(
                        lambda checked, tid=term_id, topic_id=topic.get("id"), selected=status_value:
                        self._set_topic_status(tid, topic_id, selected) if checked else None
                    )
                    status_group.addButton(radio)
                    status_layout.addWidget(radio)
                status_layout.addStretch(1)
                tree.setItemWidget(item, 2, status_widget)
                tree.setItemWidget(item, 3, self._row_actions(
                    "topic", term_id, chapter.get("id"), topic.get("id")
                ))
            chapter_item.setExpanded(True)

    def _fit_topic_rows(self, tree):
        if not tree or tree.width() <= 0:
            return
        text_width = max(100, tree.columnWidth(1) - 18)
        for chapter_index in range(tree.topLevelItemCount()):
            chapter = tree.topLevelItem(chapter_index)
            for topic_index in range(chapter.childCount()):
                item = chapter.child(topic_index)
                document = QTextDocument()
                document.setDocumentMargin(0)
                document.setDefaultFont(theme.font_regular())
                document.setPlainText(item.text(1))
                document.setTextWidth(text_width)
                title_document = QTextDocument()
                title_document.setDocumentMargin(0)
                title_document.setDefaultFont(item.font(0))
                title_document.setPlainText(item.text(0))
                title_document.setTextWidth(max(100, tree.columnWidth(0) - 36))
                height = max(
                    48,
                    int(max(document.size().height(), title_document.size().height()) + 18),
                )
                for column in range(4):
                    item.setSizeHint(column, QSize(0, height))

    def _row_actions(self, kind, term_id, chapter_id, topic_id=None):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        layout.addStretch(1)
        edit = theme.create_table_button("✎", "outline")
        edit.setFixedSize(34, 32)
        edit.setFont(QFont("Segoe UI Symbol", 15))
        edit.setToolTip("Edit chapter" if kind == "chapter" else "Edit topic")
        edit.setAccessibleName(edit.toolTip())
        edit.setStyleSheet(
            f"QPushButton {{ background: {theme.PRIMARY}; color: white; border: none; "
            "border-radius: 7px; padding: 0; font-size: 17px; }"
            f"QPushButton:hover {{ background: {theme.PRIMARY_DARK}; }}"
        )
        edit.clicked.connect(
            lambda: self._edit_chapter(term_id, chapter_id)
            if kind == "chapter" else self._edit_topic(term_id, chapter_id, topic_id)
        )
        layout.addWidget(edit)
        delete = theme.create_table_button("🗑", "danger")
        delete.setFixedSize(34, 32)
        delete.setFont(QFont("Segoe UI Symbol", 15))
        delete.setToolTip("Delete chapter" if kind == "chapter" else "Delete topic")
        delete.setAccessibleName(delete.toolTip())
        delete.setStyleSheet(
            f"QPushButton {{ background: {theme.DANGER}; color: white; border: none; "
            "border-radius: 7px; padding: 0; font-size: 17px; font-weight: 700; }"
            f"QPushButton:hover {{ background: {theme.DANGER_DARK}; }}"
        )
        delete.clicked.connect(
            lambda: self._delete_chapter(term_id, chapter_id)
            if kind == "chapter" else self._delete_topic(term_id, chapter_id, topic_id)
        )
        layout.addWidget(delete)
        if kind == "topic":
            move = self._action_icon("↪", "Move to next term", theme.SECONDARY,
                                     theme.SECONDARY_DARK)
            term_index = next((i for i, term in enumerate(self.terms)
                               if term.get("id") == term_id), -1)
            topic = self._find_topic(term_id, chapter_id, topic_id)
            move.setEnabled(
                term_index >= 0 and term_index + 1 < len(self.terms)
                and topic is not None and topic.get("status") != "Completed"
            )
            move.clicked.connect(
                lambda: self.move_to_next_term(term_id, chapter_id, topic_id)
            )
            layout.addWidget(move)
            history = self._action_icon("◷", "View history", theme.INFO, "#2563EB")
            history.clicked.connect(
                lambda: self.view_topic_history(term_id, chapter_id, topic_id)
            )
            layout.addWidget(history)
        return widget

    @staticmethod
    def _action_icon(glyph, label, color, hover_color):
        button = theme.create_table_button(glyph, "outline")
        button.setFixedSize(34, 32)
        button.setFont(QFont("Segoe UI Symbol", 16))
        button.setToolTip(label)
        button.setAccessibleName(label)
        button.setStyleSheet(f"""
            QPushButton {{ background: {color}; color: white; border: none;
                border-radius: 7px; font-size: 17px; font-weight: 700; padding: 0; }}
            QPushButton:hover {{ background: {hover_color}; }}
            QPushButton:disabled {{ background: {theme.SURFACE_MUTED};
                color: {theme.TEXT_TERTIARY}; border: 1px solid {theme.BORDER_COLOR}; }}
        """)
        return button

    def _find_topic(self, term_id, chapter_id, topic_id):
        chapter = self._find_chapter(term_id, chapter_id)
        return next((topic for topic in (chapter or {}).get("topics", [])
                     if topic.get("id") == topic_id), None)

    def _edit_topic(self, term_id, chapter_id, topic_id):
        topic = self._find_topic(term_id, chapter_id, topic_id)
        if not topic:
            return
        dialog = SyllabusItemDialog(
            "Edit Topic", topic.get("title", ""), topic.get("objectives", ""),
            parent=self,
        )
        if dialog.exec() != QDialog.Accepted:
            return
        topic["title"], topic["objectives"] = dialog.values()
        self._mark_dirty()
        self._build_tabs()

    def _delete_topic(self, term_id, chapter_id, topic_id):
        chapter = self._find_chapter(term_id, chapter_id)
        topic = self._find_topic(term_id, chapter_id, topic_id)
        if not chapter or not topic:
            return
        answer = QMessageBox.question(
            self, "Delete Topic",
            f"Delete ‘{topic.get('title', '')}’? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        chapter["topics"].remove(topic)
        self._mark_dirty()
        self._build_tabs()

    def _find_chapter(self, term_id, chapter_id):
        return next((chapter for chapter in self._term_record(term_id)["chapters"]
                     if chapter.get("id") == chapter_id), None)

    def _edit_chapter(self, term_id, chapter_id):
        chapter = self._find_chapter(term_id, chapter_id)
        if not chapter:
            return
        dialog = SyllabusItemDialog(
            "Edit Chapter", chapter.get("title", ""), is_chapter=True, parent=self
        )
        if dialog.exec() != QDialog.Accepted:
            return
        chapter["title"] = dialog.values()[0]
        self._mark_dirty()
        self._build_tabs()

    def _delete_chapter(self, term_id, chapter_id):
        chapter = self._find_chapter(term_id, chapter_id)
        if not chapter:
            return
        topic_count = len(chapter.get("topics", []))
        detail = f" and its {topic_count} topic(s)" if topic_count else ""
        answer = QMessageBox.question(
            self, "Delete Chapter",
            f"Delete ‘{chapter.get('title', '')}’{detail}? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self._term_record(term_id)["chapters"].remove(chapter)
        self._mark_dirty()
        self._build_tabs()

    def _current_tree(self):
        if self.tabs.currentIndex() < 0 or self.tabs.currentIndex() >= len(self.terms):
            return None, None
        term = self.terms[self.tabs.currentIndex()]
        return term, self.term_trees.get(term.get("id", ""))

    def _selected_node(self):
        term, tree = self._current_tree()
        if not term or not tree or not tree.selectedItems():
            return term, tree, None, None, None
        item = tree.selectedItems()[0]
        kind, node_id = item.data(0, Qt.UserRole)
        if kind == "chapter":
            chapter = next((c for c in self._term_record(term["id"])["chapters"]
                            if c.get("id") == node_id), None)
            return term, tree, item, kind, chapter
        parent_item = item.parent()
        parent_data = parent_item.data(0, Qt.UserRole)
        chapter = next((c for c in self._term_record(term["id"])["chapters"]
                        if c.get("id") == parent_data[1]), None)
        topic = next((t for t in (chapter or {}).get("topics", [])
                      if t.get("id") == node_id), None)
        return term, tree, item, kind, (chapter, topic)

    def add_chapter(self):
        term, _tree = self._current_tree()
        if not term:
            return
        dialog = SyllabusItemDialog("Add Chapter", is_chapter=True, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        title, _ = dialog.values()
        chapter = {"id": uuid.uuid4().hex, "title": title, "topics": []}
        self._term_record(term["id"])["chapters"].append(chapter)
        self._mark_dirty()
        self._build_tabs()

    def add_topic(self):
        term, tree = self._current_tree()
        if not term:
            return
        selected = tree.selectedItems() if tree else []
        chapter = None
        if selected:
            node = selected[0].data(0, Qt.UserRole)
            chapter_id = node[1] if node[0] == "chapter" else selected[0].parent().data(0, Qt.UserRole)[1]
            chapter = next((c for c in self._term_record(term["id"])["chapters"]
                            if c.get("id") == chapter_id), None)
        if chapter is None:
            QMessageBox.information(self, "Select a Chapter", "Select a chapter first, then add its topic.")
            return
        dialog = SyllabusItemDialog("Add Topic", parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        title, objectives = dialog.values()
        chapter["topics"].append({
            "id": uuid.uuid4().hex,
            "title": title,
            "objectives": objectives,
            "status": STATUSES[0],
            "history": [{
                "action": "created", "term_id": term["id"],
                "term_name": term.get("name", ""), "date": date.today().isoformat(),
            }],
        })
        self._mark_dirty()
        self._build_tabs()

    def move_to_next_term(self, term_id=None, chapter_id=None, topic_id=None):
        if term_id is None:
            term, _tree, _item, kind, record = self._selected_node()
            index = self.tabs.currentIndex()
            if not term or kind != "topic":
                return
            chapter, topic = record
        else:
            index = next((i for i, item in enumerate(self.terms)
                          if item.get("id") == term_id), -1)
            term = self.terms[index] if index >= 0 else None
            chapter = self._find_chapter(term_id, chapter_id)
            topic = self._find_topic(term_id, chapter_id, topic_id)
        if not term or not chapter or not topic or index < 0 or index + 1 >= len(self.terms):
            return
        if topic.get("status") == "Completed":
            QMessageBox.information(self, "Topic Completed", "Only unfinished topics can be moved.")
            return
        target_term = self.terms[index + 1]
        answer = QMessageBox.question(
            self, "Move Topic to Next Term",
            f"Move ‘{topic.get('title', '')}’ from {term.get('name')} to "
            f"{target_term.get('name')}? Its current status and move history will be kept.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        target_record = self._term_record(target_term["id"])
        destination = next((c for c in target_record["chapters"]
                            if c.get("title", "").casefold() == chapter.get("title", "").casefold()), None)
        if destination is None:
            destination = {"id": uuid.uuid4().hex, "title": chapter.get("title", ""), "topics": []}
            target_record["chapters"].append(destination)
        topic.setdefault("history", []).append({
            "action": "moved", "from_term_id": term["id"],
            "from_term_name": term.get("name", ""), "to_term_id": target_term["id"],
            "to_term_name": target_term.get("name", ""), "date": date.today().isoformat(),
        })
        chapter["topics"].remove(topic)
        destination["topics"].append(topic)
        self._mark_dirty()
        self._build_tabs()
        self.tabs.setCurrentIndex(index + 1)

    def view_topic_history(self, term_id=None, chapter_id=None, topic_id=None):
        if topic_id is not None:
            topic = self._find_topic(term_id, chapter_id, topic_id)
        else:
            _term, _tree, _item, kind, record = self._selected_node()
            topic = record[1] if kind == "topic" and record else None
        if not topic:
            return
        history = topic.get("history", [])
        lines = []
        for entry in history:
            when = entry.get("date", "")
            action = entry.get("action", "updated").replace("_", " ").title()
            if entry.get("action") == "moved":
                detail = (
                    f"Moved from {entry.get('from_term_name', 'term')} to "
                    f"{entry.get('to_term_name', 'term')}"
                )
            elif entry.get("action") == "status_changed":
                detail = f"{entry.get('from', '')} → {entry.get('to', '')}"
            elif entry.get("action") == "copied_to_new_year":
                detail = (
                    f"Copied from {entry.get('from_session', 'previous year')}; "
                    f"progress reset from {entry.get('from_status', 'unknown')}"
                )
            elif entry.get("action") == "copied_to_next_term":
                detail = (
                    f"Copied from {entry.get('from_term_name', 'previous term')} to "
                    f"{entry.get('to_term_name', 'next term')}; progress reset from "
                    f"{entry.get('from_status', 'unknown')}"
                )
            else:
                detail = f"Added to {entry.get('term_name', 'term')}"
            lines.append(f"{when}   ·   {action}: {detail}")

        dialog = QDialog(self)
        dialog.setWindowTitle("Topic Progress History")
        dialog.setModal(True)
        dialog.setMinimumSize(500, 280)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        title = QLabel(f"History · {topic.get('title', 'Topic')}")
        title.setFont(theme.font_h2())
        title.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800;")
        layout.addWidget(title)
        history_text = QTextEdit()
        history_text.setReadOnly(True)
        history_text.setPlainText("\n".join(lines) if lines else "No progress history recorded yet.")
        layout.addWidget(history_text, 1)
        buttons = QHBoxLayout()
        buttons.addStretch()
        close = theme.create_outline_button("Close")
        close.clicked.connect(dialog.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        dialog.exec()

    def copy_syllabus(self):
        if not self.terms:
            return
        current_index = self.tabs.currentIndex()
        if current_index < 0 or current_index >= len(self.terms):
            return
        source_term = self.terms[current_index]
        source_chapters = self._term_record(source_term["id"]).get("chapters", [])
        dialog = CopySyllabusDialog(
            self._loaded_session, self._loaded_class, self._loaded_subject,
            source_chapters, self.terms, current_index, self,
        )
        if dialog.exec() != QDialog.Accepted:
            return
        selected_topics = dialog.selected_topics()
        if dialog.destination == "next_term":
            self._copy_to_next_term(dialog.scope, selected_topics)
            return
        target_session = dialog.target_session_value
        target_terms = db.get_academic_terms(target_session)
        created_terms = not target_terms
        if created_terms:
            target_terms = [
                {"id": uuid.uuid4().hex, "name": term.get("name", f"Term {index + 1}"),
                 "start_date": "", "end_date": ""}
                for index, term in enumerate(self.terms)
            ]
        else:
            normalized_terms = False
            for term in target_terms:
                if not term.get("id"):
                    term["id"] = uuid.uuid4().hex
                    normalized_terms = True
            if normalized_terms:
                db.save_academic_terms(target_session, target_terms)

        if dialog.scope == "whole" and len(target_terms) != len(self.terms):
            QMessageBox.warning(
                self, "Term Setup Mismatch",
                "The destination year must have the same number of terms as the source "
                "to copy the whole syllabus. Update its terms in IT Settings first.",
            )
            return
        source_index = self.tabs.currentIndex()
        if dialog.scope == "selected" and (
            not selected_topics or source_index >= len(target_terms)
        ):
            QMessageBox.warning(
                self, "Term Setup Mismatch",
                "The destination year needs a matching term at this position before "
                "these topics can be copied.",
            )
            return

        target_data = db.get_curriculum_syllabus(
            target_session, self._loaded_class, self._loaded_subject
        )
        target_data.setdefault("terms", {})
        if dialog.scope == "whole":
            already_has_content = any(
                record.get("chapters") for record in target_data["terms"].values()
                if isinstance(record, dict)
            )
            if already_has_content:
                answer = QMessageBox.question(
                    self, "Replace Destination Syllabus",
                    f"Class {self._loaded_class} · {self._loaded_subject} already has syllabus "
                    f"content for {target_session}. Replace it with the copy from "
                    f"{self._loaded_session}? Topic progress will reset to Not started.",
                    QMessageBox.Yes | QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    return

            copied_data = {"terms": {}}
            total_topics = 0
            for source_term, target_term in zip(self.terms, target_terms):
                term_record = copy.deepcopy(
                    self.data.get("terms", {}).get(source_term.get("id", ""), {"chapters": []})
                )
                term_record.setdefault("chapters", [])
                for chapter in term_record["chapters"]:
                    for topic in chapter.get("topics", []):
                        previous_status = topic.get("status", STATUSES[0])
                        topic["status"] = STATUSES[0]
                        topic.setdefault("history", []).append({
                            "action": "copied_to_new_year",
                            "from_session": self._loaded_session,
                            "to_session": target_session,
                            "from_status": previous_status,
                            "date": date.today().isoformat(),
                        })
                        total_topics += 1
                copied_data["terms"][target_term["id"]] = term_record
            if created_terms:
                db.save_academic_terms(target_session, target_terms)
            db.save_curriculum_syllabus(
                target_session, self._loaded_class, self._loaded_subject, copied_data
            )
            message = (
                f"Copied the full syllabus with {total_topics} topic(s) to {target_session}. "
                "Progress was reset to Not started."
            )
        else:
            source_term = self.terms[source_index]
            target_term = target_terms[source_index]
            target_record = target_data["terms"].setdefault(target_term["id"], {"chapters": []})
            target_record.setdefault("chapters", [])
            added = skipped = 0
            for source_chapter, source_topic in selected_topics:
                destination = next((chapter for chapter in target_record["chapters"]
                                    if chapter.get("title", "").casefold() ==
                                    source_chapter.get("title", "").casefold()), None)
                if destination is None:
                    destination = {
                        "id": uuid.uuid4().hex,
                        "title": source_chapter.get("title", ""),
                        "topics": [],
                    }
                    target_record["chapters"].append(destination)
                if any(topic.get("title", "").strip().casefold() ==
                       source_topic.get("title", "").strip().casefold()
                       for topic in destination["topics"]):
                    skipped += 1
                    continue
                new_topic = copy.deepcopy(source_topic)
                previous_status = new_topic.get("status", STATUSES[0])
                new_topic["status"] = STATUSES[0]
                new_topic.setdefault("history", []).append({
                    "action": "copied_to_new_year",
                    "from_session": self._loaded_session,
                    "to_session": target_session,
                    "from_term_name": source_term.get("name", ""),
                    "to_term_name": target_term.get("name", ""),
                    "from_status": previous_status,
                    "date": date.today().isoformat(),
                })
                destination["topics"].append(new_topic)
                added += 1
            if created_terms:
                db.save_academic_terms(target_session, target_terms)
            db.save_curriculum_syllabus(
                target_session, self._loaded_class, self._loaded_subject, target_data
            )
            message = f"Added {added} selected topic(s) to {target_term.get('name')} in {target_session}."
            if skipped:
                message += f" Skipped {skipped} duplicate topic(s)."
            if created_terms:
                message += " Set the new term dates in IT Settings before using that year."

        self._refresh_session_options(self._loaded_session)
        self.save_state_label.setText(message)
        self.save_state_label.setStyleSheet(f"color: {theme.SECONDARY_DARK}; font-weight: 600;")

    def _copy_to_next_term(self, scope, selected_topics):
        source_index = self.tabs.currentIndex()
        if source_index < 0 or source_index + 1 >= len(self.terms):
            return
        source_term = self.terms[source_index]
        target_term = self.terms[source_index + 1]
        updated_data = copy.deepcopy(self.data)
        source_record = updated_data.setdefault("terms", {}).setdefault(
            source_term["id"], {"chapters": []}
        )
        target_record = updated_data.setdefault("terms", {}).setdefault(
            target_term["id"], {"chapters": []}
        )
        target_record.setdefault("chapters", [])

        if scope == "whole":
            if target_record["chapters"]:
                answer = QMessageBox.question(
                    self, "Replace Next Term Syllabus",
                    f"{target_term.get('name')} already contains syllabus content. "
                    "Replace it with a copy of this term?",
                    QMessageBox.Yes | QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    return
            target_record = copy.deepcopy(source_record)
            for chapter in target_record.get("chapters", []):
                chapter["id"] = uuid.uuid4().hex
                for topic in chapter.get("topics", []):
                    previous_status = topic.get("status", STATUSES[0])
                    topic["id"] = uuid.uuid4().hex
                    topic["status"] = STATUSES[0]
                    topic.setdefault("history", []).append({
                        "action": "copied_to_next_term",
                        "from_term_id": source_term["id"],
                        "from_term_name": source_term.get("name", ""),
                        "to_term_id": target_term["id"],
                        "to_term_name": target_term.get("name", ""),
                        "from_status": previous_status,
                        "date": date.today().isoformat(),
                    })
            updated_data["terms"][target_term["id"]] = target_record
            message = f"Copied the full term syllabus to {target_term.get('name')}. Progress was reset."
        else:
            added = skipped = 0
            for source_chapter, source_topic in selected_topics:
                destination = next((chapter for chapter in target_record["chapters"]
                                    if chapter.get("title", "").casefold() ==
                                    source_chapter.get("title", "").casefold()), None)
                if destination is None:
                    destination = {
                        "id": uuid.uuid4().hex,
                        "title": source_chapter.get("title", ""),
                        "topics": [],
                    }
                    target_record["chapters"].append(destination)
                if any(topic.get("title", "").strip().casefold() ==
                       source_topic.get("title", "").strip().casefold()
                       for topic in destination["topics"]):
                    skipped += 1
                    continue
                new_topic = copy.deepcopy(source_topic)
                previous_status = new_topic.get("status", STATUSES[0])
                new_topic["id"] = uuid.uuid4().hex
                new_topic["status"] = STATUSES[0]
                new_topic.setdefault("history", []).append({
                    "action": "copied_to_next_term",
                    "from_term_id": source_term["id"],
                    "from_term_name": source_term.get("name", ""),
                    "to_term_id": target_term["id"],
                    "to_term_name": target_term.get("name", ""),
                    "from_status": previous_status,
                    "date": date.today().isoformat(),
                })
                destination["topics"].append(new_topic)
                added += 1
            if not added and skipped:
                self.save_state_label.setText("All selected topics already exist in the next term.")
                return
            message = f"Copied {added} selected topic(s) to {target_term.get('name')}."
            if skipped:
                message += f" Skipped {skipped} duplicate(s)."

        db.save_curriculum_syllabus(
            self._loaded_session, self._loaded_class, self._loaded_subject, updated_data
        )
        self.data = updated_data
        self.dirty = False
        self._update_progress()
        self.save_state_label.setText(message)
        self.save_state_label.setStyleSheet(f"color: {theme.SECONDARY_DARK}; font-weight: 600;")

    def _set_topic_status(self, term_id, topic_id, status):
        if self._loading:
            return
        term = next((t for t in self.terms if t.get("id") == term_id), None)
        if not term:
            return
        for chapter in self._term_record(term_id)["chapters"]:
            topic = next((t for t in chapter.get("topics", []) if t.get("id") == topic_id), None)
            if topic is None or topic.get("status") == status:
                continue
            previous = topic.get("status", STATUSES[0])
            topic["status"] = status
            topic.setdefault("history", []).append({
                "action": "status_changed", "from": previous, "to": status,
                "term_id": term_id, "term_name": term.get("name", ""),
                "date": date.today().isoformat(),
            })
            self._mark_dirty()
            break

    def _mark_dirty(self):
        self.dirty = True
        self.save_state_label.setText("Unsaved changes")
        self.save_state_label.setStyleSheet(f"color: {theme.WARNING}; font-weight: 700;")
        self._update_progress()

    def _update_progress(self, *_args):
        total = complete = 0
        for term in self.terms:
            for chapter in self._term_record(term.get("id", ""))["chapters"]:
                for topic in chapter.get("topics", []):
                    total += 1
                    complete += topic.get("status") == "Completed"
        percent = round(complete * 100 / total) if total else 0
        self.progress_bar.setValue(percent)
        self.coverage_label.setText(f"Coverage: {percent}% ({complete}/{total} topics)")

    def _update_actions(self, *_args):
        term, tree = self._current_tree()
        has_terms = bool(term and tree)
        selected_items = tree.selectedItems() if has_terms else []
        selected = selected_items[0] if len(selected_items) == 1 else None
        kind = selected.data(0, Qt.UserRole)[0] if selected else None
        self.btn_save.setEnabled(bool(self.terms))
        self.btn_add_chapter.setEnabled(has_terms)
        self.btn_add_topic.setEnabled(has_terms and kind in ("chapter", "topic"))
        self.btn_copy.setEnabled(bool(self.terms))

    def save_current_syllabus(self):
        if not self.terms:
            self.save_state_label.setText("Configure terms in IT Settings first.")
            return False
        db.save_curriculum_syllabus(
            self._loaded_session, self._loaded_class, self._loaded_subject, self.data
        )
        self.dirty = False
        self.save_state_label.setText("Saved")
        self.save_state_label.setStyleSheet(f"color: {theme.SECONDARY_DARK}; font-weight: 700;")
        return True

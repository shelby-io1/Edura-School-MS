"""
Reusable modern UI components for School Management System.
Includes metric cards, status badges, page headers, navigation sections, and form helpers.
"""
from typing import Dict
from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QHBoxLayout, QVBoxLayout, QGridLayout,
    QLineEdit, QPushButton, QAbstractScrollArea, QAbstractSpinBox, QComboBox,
    QApplication, QDialog, QFileDialog, QMessageBox,
)
from PySide6.QtGui import QFont, QCursor, QColor, QPalette, QPainterPath, QRegion
from PySide6.QtCore import Qt, Signal, QEvent, QObject
import core.theme as theme


class _DialogChrome(QWidget):
    """Small draggable header with a close action for frameless modal cards."""

    def __init__(self, dialog: QDialog, show_title: bool):
        super().__init__(dialog)
        self.dialog = dialog
        self._drag_offset = None
        self.setStyleSheet("background: transparent; border: none;")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        if show_title and dialog.windowTitle():
            title = QLabel(dialog.windowTitle(), self)
            title.setStyleSheet(
                f"color: {theme.TEXT_PRIMARY}; font-size: 14px; font-weight: 700; "
                "background: transparent; border: none;"
            )
            layout.addWidget(title)
        layout.addStretch(1)
        close = QPushButton("×", self)
        close.setFixedSize(28, 28)
        close.setCursor(QCursor(Qt.PointingHandCursor))
        close.setToolTip("Close")
        close.setStyleSheet(f"""
            QPushButton {{
                color: {theme.TEXT_SECONDARY}; background: transparent; border: none;
                border-radius: 14px; font-size: 20px; font-weight: 400; padding: 0;
            }}
            QPushButton:hover {{ color: {theme.TEXT_PRIMARY}; background: {theme.SURFACE_MUTED}; }}
        """)
        close.clicked.connect(dialog.reject)
        layout.addWidget(close)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.dialog.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.dialog.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)


class DialogCardStyleFilter(QObject):
    """Gives application dialogs a frameless, rounded Edura card surface."""

    def eventFilter(self, watched, event):
        if not isinstance(watched, QDialog) or isinstance(watched, QFileDialog):
            return False

        if event.type() == QEvent.Type.Polish and not watched.property("eduraCardDialog"):
            watched.setProperty("eduraCardDialog", True)
            watched.setWindowFlags(watched.windowFlags() | Qt.FramelessWindowHint)
            watched.setAttribute(Qt.WA_TranslucentBackground, False)
            watched.setAttribute(Qt.WA_StyledBackground, True)
            watched.setAutoFillBackground(True)
            palette = watched.palette()
            palette.setColor(QPalette.ColorRole.Window, QColor(theme.SURFACE))
            watched.setPalette(palette)
            watched.setStyleSheet(f"""
                QDialog {{
                    background-color: {theme.SURFACE}; color: {theme.TEXT_PRIMARY};
                    border: 1px solid {theme.BORDER_COLOR}; border-radius: 18px;
                }}
            """)
            layout = watched.layout()
            if layout:
                layout.setContentsMargins(24, 50, 24, 22)
            first = layout.itemAt(0).widget() if layout and layout.count() else None
            has_content_heading = isinstance(first, QLabel)
            chrome = _DialogChrome(
                watched,
                show_title=isinstance(watched, QMessageBox) or not has_content_heading,
            )
            watched._edura_dialog_chrome = chrome
            chrome.setGeometry(20, 12, max(80, watched.width() - 40), 28)
            self._apply_rounded_mask(watched)
            theme.apply_card_shadow(watched, blur_radius=24, y_offset=5, opacity=30)
            return False

        if event.type() == QEvent.Type.Show and watched.property("eduraCardDialog"):
            screen = None
            parent = watched.parentWidget()
            if parent and parent.windowHandle():
                screen = parent.windowHandle().screen()
            screen = screen or QApplication.primaryScreen()
            if screen:
                if not watched.testAttribute(Qt.WA_Resized):
                    watched.adjustSize()
                area = screen.availableGeometry()
                x = area.x() + (area.width() - watched.width()) // 2
                y = area.y() + (area.height() - watched.height()) // 2
                watched.move(x, y)
            return False

        if event.type() == QEvent.Type.Resize and watched.property("eduraCardDialog"):
            self._apply_rounded_mask(watched)
            chrome = getattr(watched, "_edura_dialog_chrome", None)
            if chrome:
                chrome.setGeometry(20, 12, max(80, watched.width() - 40), 28)
        return False

    @staticmethod
    def _apply_rounded_mask(dialog):
        path = QPainterPath()
        path.addRoundedRect(dialog.rect().adjusted(0, 0, -1, -1), 18, 18)
        dialog.setMask(QRegion(path.toFillPolygon().toPolygon()))


class NonFocusedControlWheelGuard(QObject):
    """Keep wheel gestures from changing values and forward them to page scroll areas."""

    def eventFilter(self, watched, event):
        if event.type() != QEvent.Type.Wheel:
            return False

        is_spin_box = isinstance(watched, QAbstractSpinBox)
        is_unfocused_combo = isinstance(watched, QComboBox) and not watched.hasFocus()
        if is_spin_box or is_unfocused_combo:
            delta = event.pixelDelta().y()
            if not delta:
                delta = int(event.angleDelta().y() / 120 * 60)

            parent = watched.parentWidget()
            while parent is not None and not isinstance(parent, QAbstractScrollArea):
                parent = parent.parentWidget()
            if parent is not None and delta:
                scroll_bar = parent.verticalScrollBar()
                scroll_bar.setValue(scroll_bar.value() - delta)
            return True
        return False


class ModernCard(QFrame):
    """Reusable card with subtle border and elevation shadow."""
    def __init__(self, parent=None, shadow: bool = True):
        super().__init__(parent)
        self.setStyleSheet(f"""
            ModernCard {{
                background-color: {theme.SURFACE};
                border: 1px solid {theme.BORDER_COLOR};
                border-radius: 12px;
            }}
        """)
        if shadow:
            theme.apply_card_shadow(self)


class StatusBadge(QLabel):
    """Modern pill badge with pastel background and bold text."""
    def __init__(self, text: str, variant: str = "neutral", parent=None, compact: bool = False):
        super().__init__(text, parent)
        self.compact = compact
        self.setAlignment(Qt.AlignCenter)
        self.setFont(theme.font_small())
        self.setFixedHeight(24)
        self.set_variant(variant)

    def set_variant(self, variant: str):
        styles = {
            "success": (theme.SECONDARY, theme.SECONDARY_LIGHT, theme.BORDER_COLOR),
            "danger": (theme.DANGER, theme.DANGER_LIGHT, theme.BORDER_COLOR),
            "warning": (theme.WARNING, theme.WARNING_LIGHT, theme.BORDER_COLOR),
            "info": (theme.INFO, theme.INFO_LIGHT, theme.BORDER_COLOR),
            "neutral": (theme.TEXT_SECONDARY, theme.SURFACE_MUTED, theme.BORDER_COLOR),
            "primary": (theme.PRIMARY, theme.PRIMARY_LIGHT, theme.BORDER_COLOR),
        }
        color, bg, border = styles.get(variant, styles["neutral"])
        padding = "1px 4px" if self.compact else "2px 10px"
        font_size = "10px" if self.compact else "11px"
        self.setStyleSheet(f"""
            QLabel {{
                background-color: {bg};
                color: {color};
                border: 1px solid {border};
                border-radius: 8px;
                padding: {padding};
                font-weight: 700;
                font-size: {font_size};
            }}
        """)

    @classmethod
    def from_status(cls, status: str, parent=None, compact: bool = False):
        s = status.strip().upper()
        if s in ("ENROLLED", "PRESENT", "ACTIVE", "PAID", "DISBURSED", "PASSED"):
            return cls(status, "success", parent, compact)
        elif s in ("ABSENT", "TERMINATED", "OVERDUE", "FAILED", "HIGH"):
            return cls(status, "danger", parent, compact)
        elif s in ("LEAVE", "LATE", "PENDING", "MEDIUM"):
            return cls(status, "warning", parent, compact)
        elif s in ("TEACHING STAFF", "LOW"):
            return cls(status, "info", parent, compact)
        return cls(status, "neutral", parent, compact)


class MetricCard(ModernCard):
    """Modern KPI metric widget with icon badge, bold stat number, and subtitle."""
    def __init__(self, title: str, value: str, icon_str: str, color_hex: str, bg_hex: str, trend_str: str = "", parent=None):
        super().__init__(parent)
        # Let the card grow with font metrics instead of clipping at high DPI.
        self.setMinimumHeight(100)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 14, 20, 14)
        lay.setSpacing(16)

        # Left: Icon inside rounded pastel pill
        icon_box = QFrame()
        icon_box.setFixedSize(52, 52)
        icon_box.setStyleSheet(f"""
            QFrame {{
                background-color: {bg_hex};
                border-radius: 12px;
                border: 1px solid {color_hex}33;
            }}
        """)
        icon_lay = QVBoxLayout(icon_box)
        icon_lay.setContentsMargins(0, 0, 0, 0)
        icon_lbl = QLabel(icon_str)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setFont(QFont("Segoe UI Emoji", 22))
        icon_lay.addWidget(icon_lbl)
        lay.addWidget(icon_box)

        # Center/Right: Title, Big Value, and Trend
        text_lay = QVBoxLayout()
        text_lay.setSpacing(2)

        lbl_title = QLabel(title)
        lbl_title.setFont(theme.font_small())
        lbl_title.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-weight: 600; background: transparent; text-transform: uppercase; letter-spacing: 0.5px;")
        text_lay.addWidget(lbl_title)

        self.lbl_value = QLabel(value)
        self.lbl_value.setFont(theme.font_title())
        self.lbl_value.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800; background: transparent;")
        text_lay.addWidget(self.lbl_value)

        self.lbl_trend = QLabel(trend_str)
        self.lbl_trend.setFont(theme.font_small())
        self.lbl_trend.setStyleSheet(f"color: {theme.SECONDARY_DARK}; font-weight: 600; background: transparent;")
        self.lbl_trend.setVisible(bool(trend_str))
        text_lay.addWidget(self.lbl_trend)

        lay.addLayout(text_lay)
        lay.addStretch()

    def set_value(self, val: str):
        self.lbl_value.setText(val)

    def set_trend(self, text: str):
        self.lbl_trend.setText(text)
        self.lbl_trend.setVisible(bool(text))


class ModernSearchBar(QLineEdit):
    """Search input styled with search hint and clear capabilities."""
    def __init__(self, placeholder: str = "Search...", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(f"🔍  {placeholder}")
        self.setClearButtonEnabled(True)
        self.setFixedHeight(38)
        self.setStyleSheet(f"""
            QLineEdit {{
                background-color: {theme.SURFACE};
                border: 1.5px solid {theme.BORDER_COLOR};
                border-radius: 8px;
                padding-left: 12px;
                padding-right: 12px;
                font-size: 13px;
                color: {theme.TEXT_PRIMARY};
            }}
            QLineEdit:focus {{
                border-color: {theme.PRIMARY};
                background-color: {theme.SURFACE};
            }}
        """)


class PageHeader(QWidget):
    """Standard modern page header with centered title, subtitle, and balanced action container."""
    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 10)
        self.grid.setSpacing(0)

        # Center Title Box
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        title_box.setAlignment(Qt.AlignCenter)
        self.title_box = title_box

        self.lbl_title = QLabel(title)
        self.lbl_title.setFont(theme.font_title())
        self.lbl_title.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800; background: transparent;")
        self.lbl_title.setAlignment(Qt.AlignCenter)
        title_box.addWidget(self.lbl_title)

        if subtitle:
            self.lbl_sub = QLabel(subtitle)
            self.lbl_sub.setFont(theme.font_regular())
            self.lbl_sub.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; background: transparent;")
            self.lbl_sub.setAlignment(Qt.AlignCenter)
            title_box.addWidget(self.lbl_sub)
        else:
            self.lbl_sub = None

        # Title and actions share one overlay cell: the title stays centred on the
        # page while long action buttons keep their natural width instead of
        # squeezing (and clipping) the header.
        self.grid.addLayout(title_box, 0, 0, Qt.AlignCenter)

        # Right Actions Box
        self.actions_widget = QWidget()
        self.actions_layout = QHBoxLayout(self.actions_widget)
        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(10)
        self.grid.addWidget(self.actions_widget, 0, 0, Qt.AlignRight | Qt.AlignVCenter)
        self._actions_row = 0

    def add_action(self, button: QWidget):
        self.actions_layout.addWidget(button)
        self._relayout_actions()

    def _relayout_actions(self):
        if self.actions_layout.count() == 0 or self.width() <= 0:
            return
        title_width = self.title_box.sizeHint().width()
        actions_width = self.actions_widget.sizeHint().width()
        # Keep breathing room between a centred title and the right-hand actions.
        needs_own_row = title_width + (2 * actions_width) + 24 > self.width()
        target_row = 1 if needs_own_row else 0
        if target_row == self._actions_row:
            return
        self._actions_row = target_row
        self.grid.removeWidget(self.actions_widget)
        alignment = Qt.AlignRight | Qt.AlignVCenter
        if target_row == 0:
            self.grid.addWidget(self.actions_widget, 0, 0, alignment)
        else:
            self.grid.addWidget(self.actions_widget, 1, 0, alignment)
            self.grid.setVerticalSpacing(8)
        self.updateGeometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_actions()


class PaginationBar(QWidget):
    """Consistent paging footer used by all directory/roster tables."""

    page_changed = Signal(int)

    def __init__(self, page_size: int = 50, item_label: str = "records", parent=None):
        super().__init__(parent)
        self.page_size = max(1, page_size)
        self.item_label = item_label
        self._page = 0
        self._total = 0

        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 6, 4, 0)
        lay.setSpacing(10)

        self.info_lbl = QLabel("")
        self.info_lbl.setFont(theme.font_small())
        self.info_lbl.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; background: transparent;")
        lay.addWidget(self.info_lbl)
        lay.addStretch()

        self.btn_prev = theme.create_outline_button("← Previous")
        self.btn_prev.setFixedHeight(32)
        self.btn_prev.clicked.connect(lambda: self._step(-1))
        lay.addWidget(self.btn_prev)

        self.btn_next = theme.create_outline_button("Next →")
        self.btn_next.setFixedHeight(32)
        self.btn_next.clicked.connect(lambda: self._step(1))
        lay.addWidget(self.btn_next)

        self._refresh()

    @property
    def page(self) -> int:
        return self._page

    @property
    def page_count(self) -> int:
        return max(1, (self._total + self.page_size - 1) // self.page_size)

    def reset(self):
        self._page = 0
        self._refresh()

    def set_total(self, total: int):
        self._total = max(0, int(total))
        self._page = min(self._page, self.page_count - 1)
        self._refresh()

    def _step(self, delta: int):
        target = max(0, min(self._page + delta, self.page_count - 1))
        if target == self._page:
            return
        self._page = target
        self._refresh()
        self.page_changed.emit(self._page)

    def _refresh(self):
        if self._total <= 0:
            self.info_lbl.setText(f"No {self.item_label} found")
        else:
            start = self._page * self.page_size + 1
            end = min((self._page + 1) * self.page_size, self._total)
            self.info_lbl.setText(
                f"Showing {start:,}–{end:,} of {self._total:,} {self.item_label}"
            )
        self.btn_prev.setEnabled(self._page > 0)
        self.btn_next.setEnabled(self._page + 1 < self.page_count)






class CollapsibleNavSection(QWidget):
    """Sidebar section featuring an uppercase heading and collapsible option items."""
    def __init__(self, title: str, on_navigate, parent=None, collapsible: bool = True):
        super().__init__(parent)
        self.title_text = title
        self.on_navigate = on_navigate
        self.collapsible = collapsible
        self.is_expanded = True
        self.buttons: Dict[str, QPushButton] = {}

        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 2, 0, 4)
        self.lay.setSpacing(2)

        # Uppercase Section Heading Bar
        self.header_btn = QPushButton()
        self.header_btn.setCursor(QCursor(Qt.PointingHandCursor) if collapsible else QCursor(Qt.ArrowCursor))
        self.header_btn.setFont(theme.font_small())
        self.header_btn.setFixedHeight(26)
        self.header_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {theme.SIDEBAR_TEXT};
                font-weight: 700;
                font-size: 10px;
                letter-spacing: 0.8px;
                text-align: left;
                padding-left: 10px;
                padding-top: 6px;
                padding-bottom: 2px;
            }}
            QPushButton:hover {{
                color: {theme.SIDEBAR_TEXT_ACTIVE};
            }}
        """)
        self.update_header_text()
        if collapsible:
            self.header_btn.clicked.connect(self.toggle_expanded)
        self.lay.addWidget(self.header_btn)

        # Options Container
        self.options_container = QWidget()
        self.options_lay = QVBoxLayout(self.options_container)
        self.options_lay.setContentsMargins(0, 0, 0, 0)
        self.options_lay.setSpacing(2)
        self.lay.addWidget(self.options_container)

    def update_header_text(self):
        if self.collapsible:
            arrow = "▾" if self.is_expanded else "▸"
            self.header_btn.setText(f"{theme.escape_mnemonics(self.title_text)}   {arrow}")
        else:
            self.header_btn.setText(theme.escape_mnemonics(self.title_text))

    def toggle_expanded(self):
        self.set_expanded(not self.is_expanded)

    def set_expanded(self, expanded: bool):
        self.is_expanded = expanded
        self.update_header_text()
        self.options_container.setVisible(expanded)

    def add_option(self, label: str, icon: str, route: str) -> QPushButton:
        btn = QPushButton(f"  {icon}   {theme.escape_mnemonics(label)}")
        btn.setFont(theme.font_regular())
        btn.setCursor(QCursor(Qt.PointingHandCursor))
        btn.setFixedHeight(36)
        btn.clicked.connect(lambda: self.on_navigate(route))
        self.options_lay.addWidget(btn)
        self.buttons[route] = btn
        self.set_btn_active(btn, False)
        return btn

    def set_btn_active(self, btn: QPushButton, is_active: bool):
        if is_active:
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {theme.PRIMARY};
                    color: #FFFFFF;
                    border-radius: 8px;
                    text-align: left;
                    padding-left: 14px;
                    font-weight: 700;
                    font-size: 12px;
                    border: none;
                }}
            """)
        else:
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {theme.SIDEBAR_TEXT};
                    border-radius: 8px;
                    text-align: left;
                    padding-left: 14px;
                    font-size: 12px;
                    font-weight: 500;
                    border: none;
                }}
                QPushButton:hover {{
                    background-color: {theme.SIDEBAR_HOVER};
                    color: {theme.SIDEBAR_TEXT_ACTIVE};
                }}
            """)


class FormHeaderCard(ModernCard):
    """Unified top banner for admission, enrollment, and registration forms."""
    def __init__(self, title: str, subtitle: str, icon_str: str = "📝", parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            ModernCard {{
                background-color: {theme.SURFACE};
                border: 1px solid {theme.BORDER_COLOR};
                border-left: 5px solid {theme.PRIMARY};
                border-radius: 12px;
            }}
        """)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(16)

        # Left: Icon pill
        icon_box = QFrame()
        icon_box.setFixedSize(50, 50)
        icon_box.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.PRIMARY_LIGHT};
                border: 1px solid #C7D2FE;
                border-radius: 12px;
            }}
        """)
        ib_lay = QVBoxLayout(icon_box)
        ib_lay.setContentsMargins(0, 0, 0, 0)
        i_lbl = QLabel(icon_str)
        i_lbl.setAlignment(Qt.AlignCenter)
        i_lbl.setFont(QFont("Segoe UI Emoji", 22))
        ib_lay.addWidget(i_lbl)
        lay.addWidget(icon_box)

        # Center: Titles
        t_lay = QVBoxLayout()
        t_lay.setSpacing(3)
        self.title_lbl = QLabel(title)
        self.title_lbl.setFont(theme.font_title())
        self.title_lbl.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800; font-size: 18px; background: transparent;")
        t_lay.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setFont(theme.font_small())
        self.sub_lbl.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 12px; background: transparent;")
        self.sub_lbl.setWordWrap(True)
        t_lay.addWidget(self.sub_lbl)
        lay.addLayout(t_lay, 1)

        # Right: Badges / Tags Layout
        self.badges_lay = QHBoxLayout()
        self.badges_lay.setSpacing(8)
        lay.addLayout(self.badges_lay)

    def add_badge(self, badge: QWidget):
        self.badges_lay.addWidget(badge)


class FormSectionHeader(QWidget):
    """Section title bar with icon badge, title, subtitle, and divider line."""
    def __init__(self, title: str, icon_str: str = "📁", subtitle: str = "", parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 8)
        lay.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        icon_lbl = QLabel(icon_str)
        icon_lbl.setFont(QFont("Segoe UI Emoji", 15))
        top_row.addWidget(icon_lbl)

        title_lbl = QLabel(title)
        title_lbl.setFont(theme.font_h2())
        title_lbl.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 700; font-size: 14px; background: transparent;")
        top_row.addWidget(title_lbl)

        if subtitle:
            sub_lbl = QLabel(f"— {subtitle}")
            sub_lbl.setFont(theme.font_small())
            sub_lbl.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; background: transparent;")
            top_row.addWidget(sub_lbl)

        top_row.addStretch()
        lay.addLayout(top_row)

        # Hairline divider
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Plain)
        line.setStyleSheet(f"background-color: {theme.BORDER_COLOR}; max-height: 1px; border: none;")
        lay.addWidget(line)


class FormFieldGroup(QWidget):
    """Consistent vertical container for a form input paired with a bold label and required mark."""
    def __init__(self, label_text: str, input_widget: QWidget, required: bool = False, helper_text: str = "", parent=None):
        super().__init__(parent)
        self.input_widget = input_widget
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)

        lbl = QLabel()
        lbl.setFont(theme.font_bold())
        if required:
            lbl.setText(f"{label_text} <span style='color: {theme.DANGER}; font-weight: bold;'>*</span>")
        else:
            lbl.setText(label_text)
        lbl.setTextFormat(Qt.RichText)
        lbl.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-size: 12px; font-weight: 600; background: transparent;")
        lay.addWidget(lbl)

        lay.addWidget(input_widget)

        if helper_text:
            h_lbl = QLabel(helper_text)
            h_lbl.setFont(theme.font_small())
            h_lbl.setStyleSheet(f"color: {theme.TEXT_TERTIARY}; font-size: 11px; background: transparent;")
            lay.addWidget(h_lbl)


class LogoutModalOverlay(QWidget):
    """Modern enterprise in-window modal overlay for sign-out confirmation."""
    def __init__(self, on_confirm_logout, parent=None):
        super().__init__(parent)
        self.on_confirm = on_confirm_logout
        self.init_ui()

    def init_ui(self):
        self.setStyleSheet("background-color: rgba(15, 23, 42, 0.65);")
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setAlignment(Qt.AlignCenter)

        card = QFrame()
        card.setFixedSize(430, 260)
        card.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.SURFACE};
                border: 1px solid {theme.BORDER_COLOR};
                border-radius: 16px;
            }}
        """)
        theme.apply_card_shadow(card)
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(32, 28, 32, 28)
        card_lay.setSpacing(14)

        icon_box = QHBoxLayout()
        icon_lbl = QLabel("🚪")
        icon_lbl.setFixedSize(54, 54)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setFont(QFont("Segoe UI Emoji", 24))
        icon_lbl.setStyleSheet(f"""
            background-color: {theme.DANGER_LIGHT};
            border: 1px solid {theme.BORDER_COLOR};
            border-radius: 27px;
        """)
        icon_box.addStretch()
        icon_box.addWidget(icon_lbl)
        icon_box.addStretch()
        card_lay.addLayout(icon_box)

        title_lbl = QLabel("Sign Out of Console?")
        title_lbl.setAlignment(Qt.AlignCenter)
        title_lbl.setFont(theme.font_title())
        title_lbl.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-weight: 800; font-size: 17px; background: transparent; border: none;")
        card_lay.addWidget(title_lbl)

        desc_lbl = QLabel("Are you sure you want to end your administrative session? You will need to sign in again to access school records.")
        desc_lbl.setAlignment(Qt.AlignCenter)
        desc_lbl.setWordWrap(True)
        desc_lbl.setFont(theme.font_regular())
        desc_lbl.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 12.5px; background: transparent; border: none; line-height: 1.4;")
        card_lay.addWidget(desc_lbl)

        card_lay.addSpacing(6)

        btn_box = QHBoxLayout()
        btn_box.setSpacing(12)

        btn_cancel = QPushButton("Stay Signed In")
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.setFixedHeight(38)
        btn_cancel.setFont(theme.font_bold())
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.SURFACE_MUTED};
                color: {theme.TEXT_PRIMARY};
                border: 1px solid {theme.BORDER_COLOR};
                border-radius: 8px;
                padding: 0 16px;
                font-size: 12.5px;
            }}
            QPushButton:hover {{
                background-color: {theme.BORDER_COLOR};
                color: {theme.TEXT_PRIMARY};
            }}
        """)
        btn_cancel.clicked.connect(self.hide)
        btn_box.addWidget(btn_cancel, 1)

        btn_confirm = QPushButton("Yes, Sign Out")
        btn_confirm.setCursor(Qt.PointingHandCursor)
        btn_confirm.setFixedHeight(38)
        btn_confirm.setFont(theme.font_bold())
        btn_confirm.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.DANGER};
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                padding: 0 16px;
                font-size: 12.5px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {theme.DANGER_DARK};
            }}
        """)
        btn_confirm.clicked.connect(self.handle_confirm)
        btn_box.addWidget(btn_confirm, 1)

        card_lay.addLayout(btn_box)
        root_lay.addWidget(card)

    def handle_confirm(self):
        self.hide()
        if self.on_confirm:
            self.on_confirm()

    def mousePressEvent(self, event):
        child = self.childAt(event.position().toPoint())
        if child == self:
            self.hide()
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.hide()
        super().keyPressEvent(event)



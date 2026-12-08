"""
Theme and styling definitions for the School Management System using PySide6.
Modern Slate & Indigo Enterprise Design System.
"""
import base64
import os
import re
from PySide6.QtWidgets import QPushButton, QComboBox, QTableWidget, QWidget, QHBoxLayout, QGraphicsDropShadowEffect
from PySide6.QtGui import QFont, QColor, QCursor, QPalette, QPixmap, QPainter, QPainterPath, QImage
from PySide6.QtCore import Qt, QPoint, QRectF, QBuffer, QIODevice

# Icon Assets
CHEVRON_DOWN_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets", "chevron_down.svg")).replace("\\", "/")
CHEVRON_UP_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets", "chevron_up.svg")).replace("\\", "/")
CHECK_ICON_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets", "check.svg")).replace("\\", "/")


# Color Palette: Slate & Indigo Enterprise System
PRIMARY = "#4F46E5"          # Indigo 600 - Brand Primary
PRIMARY_DARK = "#4338CA"     # Indigo 700 - Hover / Pressed
PRIMARY_LIGHT = "#EEF2FF"    # Indigo 50 - Active Pill / Subtle Background
PRIMARY_RING = "rgba(99, 102, 241, 0.25)" # Focus glow

SECONDARY = "#10B981"        # Emerald 500 - Success
SECONDARY_DARK = "#059669"   # Emerald 600
SECONDARY_LIGHT = "#ECFDF5"  # Emerald 50

DANGER = "#EF4444"           # Rose/Red 500 - Errors & Critical Actions
DANGER_DARK = "#DC2626"      # Rose/Red 600
DANGER_LIGHT = "#FEF2F2"     # Rose/Red 50

WARNING = "#F59E0B"          # Amber 500 - Attention
WARNING_LIGHT = "#FFFBEB"    # Amber 50

INFO = "#3B82F6"             # Blue 500 - Informational
INFO_LIGHT = "#EFF6FF"       # Blue 50

# Neutral Surfaces & Canvas
BACKGROUND = "#F8FAFC"       # Slate 50 - Crisp App Canvas
SURFACE = "#FFFFFF"          # Pure White Surface for Cards
SURFACE_MUTED = "#F1F5F9"    # Slate 100 - Table Header / Input Fill
BORDER_COLOR = "#E2E8F0"     # Slate 200 - Clean 1px Hairline Border
BORDER_FOCUS = "#6366F1"     # Indigo 500 Focus Border

# Typography Colors
TEXT_PRIMARY = "#0F172A"     # Slate 900 - High Contrast Charcoal
TEXT_SECONDARY = "#64748B"   # Slate 500 - Body & Label Gray
TEXT_TERTIARY = "#94A3B8"    # Slate 400 - Muted Placeholders

# Sidebar Midnight Slate Theme
SIDEBAR_BG = "#0F172A"       # Midnight Slate 900
SIDEBAR_SECTION = "#334155"  # Slate 700
SIDEBAR_HOVER = "#1E293B"    # Slate 800
SIDEBAR_TEXT = "#94A3B8"     # Slate 400
SIDEBAR_TEXT_ACTIVE = "#FFFFFF"
SIDEBAR_ACTIVE = "#4F46E5"   # Active Nav Pill


# Global QSS Stylesheet
GLOBAL_QSS = f"""
QMainWindow {{
    background-color: {BACKGROUND};
}}

QWidget {{
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Arial, sans-serif;
    color: {TEXT_PRIMARY};
}}

/* Labels must stay transparent; page backgrounds are painted on their root only. */
QLabel {{
    background: transparent;
}}

/* Clean Custom Scrollbars */
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_COLOR};
    min-height: 28px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical:hover {{
    background: {TEXT_TERTIARY};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 6px;
    margin: 0px;
}}
QScrollBar::handle:horizontal {{
    background: #CBD5E1;
    min-width: 28px;
    border-radius: 3px;
}}
QScrollBar::handle:horizontal:hover {{
    background: #94A3B8;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

/* Modern Borderless Striped Tables */
QTableWidget {{
    background-color: {SURFACE};
    alternate-background-color: {SURFACE_MUTED};
    gridline-color: {BORDER_COLOR};
    border: 1px solid {BORDER_COLOR};
    border-radius: 10px;
    selection-background-color: {PRIMARY_LIGHT};
    selection-color: {PRIMARY_DARK};
    font-size: 13px;
    outline: none;
}}
QTableWidget::item {{
    padding: 4px 12px;
    border-bottom: 1px solid {BORDER_COLOR};
}}
QTableWidget::item:selected {{
    background-color: {PRIMARY_LIGHT};
    color: {PRIMARY_DARK};
    font-weight: 600;
}}
QHeaderView::section {{
    background-color: {BACKGROUND};
    color: {TEXT_SECONDARY};
    font-weight: 700;
    font-size: 11.5px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    padding: 10px 12px;
    border: none;
    border-bottom: 2px solid {BORDER_COLOR};
}}


/* Line Edit & Inputs */
QLineEdit {{
    background-color: {SURFACE};
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    color: {TEXT_PRIMARY};
    selection-background-color: {PRIMARY_LIGHT};
    selection-color: {PRIMARY_DARK};
}}
QLineEdit:hover {{
    border-color: {TEXT_TERTIARY};
}}
QLineEdit:focus {{
    border: 1.5px solid {PRIMARY};
    background-color: {SURFACE};
}}
QLineEdit:disabled {{
    background-color: {SURFACE_MUTED};
    color: {TEXT_TERTIARY};
}}

/* Text Areas */
QTextEdit, QPlainTextEdit {{
    background-color: {SURFACE};
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    color: {TEXT_PRIMARY};
    selection-background-color: {PRIMARY_LIGHT};
    selection-color: {PRIMARY_DARK};
}}
QTextEdit:hover, QPlainTextEdit:hover {{
    border-color: {TEXT_TERTIARY};
}}
QTextEdit:focus, QPlainTextEdit:focus {{
    border: 1.5px solid {PRIMARY};
}}

/* ComboBox */
QComboBox {{
    background-color: {SURFACE};
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
    padding: 6px 32px 6px 12px;
    font-size: 13px;
    color: {TEXT_PRIMARY};
}}
QComboBox:hover {{
    border-color: {TEXT_TERTIARY};
}}
QComboBox:focus {{
    border: 1.5px solid {PRIMARY};
}}
QComboBox:disabled {{
    background-color: {SURFACE_MUTED};
    color: {TEXT_TERTIARY};
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 28px;
    border-left: none;
    background: transparent;
}}
QComboBox::down-arrow {{
    image: url("{CHEVRON_DOWN_PATH}");
    width: 11px;
    height: 11px;
}}
QComboBox QAbstractItemView {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
    selection-background-color: {PRIMARY_LIGHT};
    selection-color: {PRIMARY_DARK};
    padding: 4px;
    outline: none;
}}
QComboBox QAbstractItemView::item {{
    padding: 6px 8px;
    min-height: 22px;
}}

/* Spin Boxes, Date & Time Editors */
QSpinBox, QDoubleSpinBox, QDateEdit, QTimeEdit, QDateTimeEdit {{
    background-color: {SURFACE};
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
    font-size: 13px;
    color: {TEXT_PRIMARY};
    selection-background-color: {PRIMARY_LIGHT};
    selection-color: {PRIMARY_DARK};
}}
QSpinBox, QDoubleSpinBox, QTimeEdit {{
    padding: 6px 28px 6px 12px;
}}
QDateEdit, QDateTimeEdit {{
    padding: 6px 30px 6px 12px;
}}
QSpinBox:hover, QDoubleSpinBox:hover, QDateEdit:hover, QTimeEdit:hover, QDateTimeEdit:hover {{
    border-color: {TEXT_TERTIARY};
}}
QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTimeEdit:focus, QDateTimeEdit:focus {{
    border: 1.5px solid {PRIMARY};
    background-color: {SURFACE};
}}
QSpinBox:disabled, QDoubleSpinBox:disabled, QDateEdit:disabled, QTimeEdit:disabled, QDateTimeEdit:disabled {{
    background-color: {SURFACE_MUTED};
    color: {TEXT_TERTIARY};
    border-color: {BORDER_COLOR};
}}
QDateEdit::drop-down, QDateTimeEdit::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 28px;
    border-left: none;
    background: transparent;
}}
QDateEdit::down-arrow, QDateTimeEdit::down-arrow {{
    image: url("{CHEVRON_DOWN_PATH}");
    width: 11px;
    height: 11px;
}}
QSpinBox::up-button, QDoubleSpinBox::up-button, QTimeEdit::up-button, QDateTimeEdit::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 24px;
    margin: 1px 1px 0px 0px;
    background-color: {SURFACE};
    border: none;
    border-left: 1px solid {BORDER_COLOR};
    border-bottom: 1px solid {BORDER_COLOR};
    border-top-right-radius: 7px;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button, QTimeEdit::down-button, QDateTimeEdit::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 24px;
    margin: 0px 1px 1px 0px;
    background-color: {SURFACE};
    border: none;
    border-left: 1px solid {BORDER_COLOR};
    border-bottom-right-radius: 7px;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover, QTimeEdit::up-button:hover,
QDateTimeEdit::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover,
QTimeEdit::down-button:hover, QDateTimeEdit::down-button:hover {{
    background-color: {SURFACE_MUTED};
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QTimeEdit::up-arrow, QDateTimeEdit::up-arrow {{
    image: url("{CHEVRON_UP_PATH}");
    width: 8px;
    height: 8px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QTimeEdit::down-arrow, QDateTimeEdit::down-arrow {{
    image: url("{CHEVRON_DOWN_PATH}");
    width: 8px;
    height: 8px;
}}

/* Calendar Popup */
QCalendarWidget {{
    background-color: {SURFACE};
    border: 1px solid {BORDER_COLOR};
    border-radius: 10px;
}}
QCalendarWidget QWidget {{
    background-color: {SURFACE};
    alternate-background-color: {BACKGROUND};
    color: {TEXT_PRIMARY};
}}
QCalendarWidget QWidget#qt_calendar_navigationbar {{
    background-color: {SURFACE};
    border-bottom: 1px solid {BORDER_COLOR};
    padding: 4px;
}}
QCalendarWidget QToolButton {{
    background-color: transparent;
    color: {TEXT_PRIMARY};
    border: none;
    border-radius: 6px;
    padding: 4px 8px;
    font-weight: 600;
}}
QCalendarWidget QToolButton:hover {{
    background-color: {PRIMARY_LIGHT};
    color: {PRIMARY_DARK};
}}
QCalendarWidget QToolButton:pressed {{
    background-color: {PRIMARY_LIGHT};
}}
QCalendarWidget QToolButton::menu-indicator {{
    image: none;
}}
QCalendarWidget QSpinBox {{
    background-color: {SURFACE};
    border: 1px solid {BORDER_COLOR};
    border-radius: 6px;
    padding: 2px 22px 2px 6px;
}}
QCalendarWidget QMenu {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
    padding: 4px;
}}
QCalendarWidget QMenu::item {{
    padding: 6px 14px;
    border-radius: 5px;
}}
QCalendarWidget QMenu::item:selected {{
    background-color: {PRIMARY_LIGHT};
    color: {PRIMARY_DARK};
}}
QCalendarWidget QAbstractItemView {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    selection-background-color: {PRIMARY};
    selection-color: #FFFFFF;
    outline: none;
}}
QCalendarWidget QAbstractItemView:enabled {{
    color: {TEXT_PRIMARY};
    background-color: {SURFACE};
    selection-background-color: {PRIMARY};
    selection-color: #FFFFFF;
}}
QCalendarWidget QAbstractItemView:disabled {{
    color: {TEXT_TERTIARY};
}}
QCalendarWidget QTableView::item:selected {{
    background-color: {PRIMARY};
    color: #FFFFFF;
    border-radius: 6px;
    font-weight: 700;
}}
QCalendarWidget QTableView::item:hover {{
    background-color: {PRIMARY_LIGHT};
    color: {PRIMARY_DARK};
    border-radius: 6px;
}}

/* CheckBoxes, RadioButtons, Menus & Tooltips */
QCheckBox, QRadioButton {{
    color: {TEXT_PRIMARY};
    spacing: 8px;
    background: transparent;
}}
QCheckBox::indicator {{
    width: 17px;
    height: 17px;
    border: 1.5px solid {TEXT_TERTIARY};
    border-radius: 4px;
    background-color: {SURFACE};
}}
QCheckBox::indicator:hover {{
    border-color: {PRIMARY};
}}
QCheckBox::indicator:checked {{
    background-color: {PRIMARY};
    border-color: {PRIMARY};
    image: url("{CHECK_ICON_PATH}");
}}
QCheckBox::indicator:disabled {{
    background-color: {SURFACE_MUTED};
    border-color: {BORDER_COLOR};
}}
QRadioButton::indicator {{
    width: 14px;
    height: 14px;
    border: 2px solid {TEXT_TERTIARY};
    border-radius: 9px;
    background-color: {SURFACE};
}}
QRadioButton::indicator:hover {{
    border-color: {PRIMARY};
}}
QRadioButton::indicator:checked {{
    width: 8px;
    height: 8px;
    border: 5px solid {PRIMARY};
    border-radius: 9px;
    background-color: {SURFACE};
}}
QMenu {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 14px;
    border-radius: 5px;
}}
QMenu::item:selected {{
    background-color: {PRIMARY_LIGHT};
    color: {PRIMARY_DARK};
}}
QToolTip {{
    background-color: {TEXT_PRIMARY};
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 5px 9px;
    font-size: 11.5px;
}}

/* Tab Widget */
QTabWidget::pane {{
    border: 1px solid {BORDER_COLOR};
    border-radius: 10px;
    background-color: {SURFACE};
    padding: 14px;
}}
QTabBar::tab {{
    background: transparent;
    color: {TEXT_SECONDARY};
    padding: 10px 20px;
    font-weight: 600;
    font-size: 13px;
    border-bottom: 2px solid transparent;
    margin-right: 8px;
}}
QTabBar::tab:hover {{
    color: {PRIMARY};
}}
QTabBar::tab:selected {{
    color: {PRIMARY};
    border-bottom: 2.5px solid {PRIMARY};
}}

/* Progress Bar */
QProgressBar {{
    background-color: {BORDER_COLOR};
    border: none;
    border-radius: 5px;
    height: 10px;
    text-align: right;
    font-size: 10px;
    color: transparent;
}}
QProgressBar::chunk {{
    background-color: {PRIMARY};
    border-radius: 5px;
}}
"""


# Standard Typography
FONT_FAMILY = "Segoe UI"


def escape_mnemonics(text: str) -> str:
    """Escape lone '&' characters so Qt buttons/tabs show them literally.

    Qt treats '&' as a keyboard-mnemonic marker in QPushButton/QTabBar text.
    A single '&' followed by a space is rendered as an underlined space, which
    looks like a stray underscore (e.g. 'FINANCE _ACCOUNTS'). Existing '&&'
    escapes are left untouched.
    """
    return re.sub(r"(?<!&)&(?!&)", "&&", text)


def apply_page_background(widget: QWidget, color: str = BACKGROUND) -> None:
    """Paint a page background without leaking it into every child widget.

    Calling ``widget.setStyleSheet("background-color: ...")`` makes Qt apply
    that colour to all descendants, which paints grey boxes behind labels and
    inputs. Scoping the rule to the page root keeps child backgrounds intact.
    """
    widget.setObjectName("appPageRoot")
    # Custom QWidget subclasses need this flag before a QSS background is painted.
    widget.setAttribute(Qt.WA_StyledBackground, True)
    widget.setStyleSheet(f"QWidget#appPageRoot {{ background-color: {color}; }}")


def create_light_palette() -> QPalette:
    """Return a fixed light palette independent of the operating system theme."""
    palette = QPalette()
    for group in (QPalette.Active, QPalette.Inactive):
        palette.setColor(group, QPalette.Window, QColor(BACKGROUND))
        palette.setColor(group, QPalette.WindowText, QColor(TEXT_PRIMARY))
        palette.setColor(group, QPalette.Base, QColor(SURFACE))
        palette.setColor(group, QPalette.AlternateBase, QColor(SURFACE_MUTED))
        palette.setColor(group, QPalette.Text, QColor(TEXT_PRIMARY))
        palette.setColor(group, QPalette.Button, QColor(SURFACE))
        palette.setColor(group, QPalette.ButtonText, QColor(TEXT_PRIMARY))
        palette.setColor(group, QPalette.BrightText, QColor("#FFFFFF"))
        palette.setColor(group, QPalette.Highlight, QColor(PRIMARY))
        palette.setColor(group, QPalette.HighlightedText, QColor("#FFFFFF"))
        palette.setColor(group, QPalette.ToolTipBase, QColor(SURFACE))
        palette.setColor(group, QPalette.ToolTipText, QColor(TEXT_PRIMARY))
        palette.setColor(group, QPalette.PlaceholderText, QColor(TEXT_TERTIARY))
    palette.setColor(QPalette.Disabled, QPalette.Base, QColor(SURFACE_MUTED))
    palette.setColor(QPalette.Disabled, QPalette.Button, QColor(SURFACE_MUTED))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(TEXT_TERTIARY))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(TEXT_TERTIARY))
    return palette


def apply_light_theme(app) -> None:
    """Force light color scheme, light palette, and GLOBAL_QSS on the QApplication."""
    hints = app.styleHints() if hasattr(app, "styleHints") else None
    if hints is not None and hasattr(hints, "setColorScheme") and hasattr(Qt, "ColorScheme"):
        hints.setColorScheme(Qt.ColorScheme.Light)
    app.setPalette(create_light_palette())
    app.setStyleSheet(GLOBAL_QSS)


def image_to_data_uri(path: str, max_width: int = 320, max_height: int = 140) -> str:
    """Load an image file, scale within bounds, and encode as a PNG data URI."""
    if not path or not os.path.isfile(path):
        return ""
    image = QImage(path)
    if image.isNull():
        return ""
    if image.width() > max_width or image.height() > max_height:
        image = image.scaled(
            max_width, max_height, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    ok = image.save(buf, "PNG")
    buf.close()
    if not ok:
        return ""
    encoded = base64.b64encode(bytes(buf.data())).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def circular_pixmap(source: QPixmap, size: int) -> QPixmap:
    """Scale a logo into a transparent circular pixmap."""
    if source.isNull() or size <= 0:
        return QPixmap()
    scaled = source.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    result = QPixmap(size, size)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addEllipse(QRectF(0, 0, size, size))
    painter.setClipPath(clip)
    painter.drawPixmap(QPoint((size - scaled.width()) // 2, (size - scaled.height()) // 2), scaled)
    painter.end()
    return result

def font_title():
    f = QFont(FONT_FAMILY, 20)
    f.setBold(True)
    return f

def font_h1():
    f = QFont("Segoe UI", 16)
    f.setBold(True)
    return f

def font_h2():
    f = QFont("Segoe UI", 13)
    f.setBold(True)
    return f

def font_bold():
    f = QFont("Segoe UI", 10)
    f.setBold(True)
    return f

def font_regular():
    return QFont("Segoe UI", 10)

def font_small():
    return QFont("Segoe UI", 9)


# Elevation & Drop Shadows
def apply_card_shadow(widget: QWidget, blur_radius: int = 14, y_offset: int = 3, opacity: int = 15):
    """Applies a subtle, elegant drop shadow to any card container."""
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur_radius)
    shadow.setXOffset(0)
    shadow.setYOffset(y_offset)
    shadow.setColor(QColor(15, 23, 42, opacity))  # Slate 900 tinted shadow
    widget.setGraphicsEffect(shadow)


# Reusable Card Frame


# Modern Button Helpers
def create_primary_button(text: str) -> QPushButton:
    btn = QPushButton(escape_mnemonics(text))
    btn.setCursor(QCursor(Qt.PointingHandCursor))
    btn.setFont(font_bold())
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {PRIMARY};
            color: #FFFFFF;
            border-radius: 8px;
            padding: 8px 18px;
            font-weight: 600;
            border: none;
            min-height: 22px;
        }}
        QPushButton:hover {{
            background-color: {PRIMARY_DARK};
        }}
        QPushButton:pressed {{
            background-color: {PRIMARY_DARK};
        }}
    """)
    return btn


def create_secondary_button(text: str) -> QPushButton:
    btn = QPushButton(escape_mnemonics(text))
    btn.setCursor(QCursor(Qt.PointingHandCursor))
    btn.setFont(font_bold())
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {SECONDARY};
            color: #FFFFFF;
            border-radius: 8px;
            padding: 8px 18px;
            font-weight: 600;
            border: none;
            min-height: 22px;
        }}
        QPushButton:hover {{
            background-color: {SECONDARY_DARK};
        }}
    """)
    return btn




def create_outline_button(text: str) -> QPushButton:
    btn = QPushButton(escape_mnemonics(text))
    btn.setCursor(QCursor(Qt.PointingHandCursor))
    btn.setFont(font_bold())
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {SURFACE};
            color: {TEXT_PRIMARY};
            border: 1px solid {BORDER_COLOR};
            border-radius: 8px;
            padding: 8px 16px;
            font-weight: 600;
            min-height: 22px;
        }}
        QPushButton:hover {{
            background-color: {SURFACE_MUTED};
            border-color: {TEXT_TERTIARY};
            color: {PRIMARY};
        }}
        QPushButton:pressed {{
            background-color: {SURFACE_MUTED};
        }}
        QPushButton:disabled {{
            background-color: {SURFACE_MUTED};
            border-color: {BORDER_COLOR};
            color: {TEXT_TERTIARY};
        }}
    """)
    return btn


def create_danger_outline_button(text: str) -> QPushButton:
    btn = QPushButton(escape_mnemonics(text))
    btn.setCursor(QCursor(Qt.PointingHandCursor))
    btn.setFont(font_bold())
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {SURFACE};
            color: {DANGER};
            border: 1px solid {DANGER_LIGHT};
            border-radius: 8px;
            padding: 8px 16px;
            font-weight: 600;
            min-height: 22px;
        }}
        QPushButton:hover {{
            background-color: {DANGER_LIGHT};
            border-color: {DANGER};
        }}
    """)
    return btn


def create_ghost_button(text: str) -> QPushButton:
    btn = QPushButton(escape_mnemonics(text))
    btn.setCursor(QCursor(Qt.PointingHandCursor))
    btn.setFont(font_bold())
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: transparent;
            color: {TEXT_SECONDARY};
            border-radius: 8px;
            padding: 8px 14px;
            font-weight: 600;
            border: none;
            min-height: 22px;
        }}
        QPushButton:hover {{
            background-color: #F1F5F9;
            color: {TEXT_PRIMARY};
        }}
    """)
    return btn




def create_table_button(text: str, variant: str = "primary") -> QPushButton:
    """Compact button specifically styled for table cells to avoid clipping."""
    btn = QPushButton(escape_mnemonics(text))
    btn.setCursor(QCursor(Qt.PointingHandCursor))
    btn.setFixedHeight(28)
    if variant == "primary":
        bg, fg, border, hbg = PRIMARY, "#FFFFFF", "transparent", PRIMARY_DARK
    elif variant == "secondary":
        bg, fg, border, hbg = SECONDARY, "#FFFFFF", "transparent", SECONDARY_DARK
    elif variant == "danger":
        bg, fg, border, hbg = SURFACE, DANGER, DANGER_LIGHT, DANGER_LIGHT
    elif variant == "outline":
        bg, fg, border, hbg = SURFACE, TEXT_PRIMARY, BORDER_COLOR, SURFACE_MUTED
    elif variant == "success":
        bg, fg, border, hbg = SECONDARY, "#FFFFFF", "transparent", SECONDARY_DARK
    else:
        bg, fg, border, hbg = SURFACE, TEXT_PRIMARY, BORDER_COLOR, SURFACE_MUTED
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {bg};
            color: {fg};
            border: 1px solid {border};
            border-radius: 6px;
            padding: 2px 10px;
            font-size: 11.5px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background-color: {hbg};
        }}
    """)
    return btn


def format_table(table: QTableWidget, row_height: int = 46,
                 header_alignment=Qt.AlignLeft | Qt.AlignVCenter):
    """Applies standardized enterprise styling and row height to any QTableWidget."""
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.setShowGrid(False)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QTableWidget.SelectRows)
    table.setSelectionMode(QTableWidget.SingleSelection)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    table.horizontalHeader().setHighlightSections(False)
    table.horizontalHeader().setDefaultAlignment(header_alignment)


def create_cell_widget(*widgets, spacing: int = 6) -> QWidget:
    """Wraps one or more widgets (badges, action buttons) in a centered table cell container."""
    container = QWidget()
    lay = QHBoxLayout(container)
    lay.setContentsMargins(6, 4, 6, 4)
    lay.setSpacing(spacing)
    lay.setAlignment(Qt.AlignCenter)
    for w in widgets:
        lay.addWidget(w)
    return container


def create_table_combobox(items: list, current_text: str = None) -> QComboBox:
    """Compact QComboBox styled specifically for table cells to avoid clipping and ensure full border visibility."""
    cb = QComboBox()
    cb.addItems(items)
    if current_text:
        idx = cb.findText(current_text)
        if idx >= 0:
            cb.setCurrentIndex(idx)
    cb.setFixedHeight(30)
    cb.setStyleSheet(f"""
        QComboBox {{
            background-color: #FFFFFF;
            border: 1px solid {BORDER_COLOR};
            border-radius: 6px;
            padding: 2px 24px 2px 10px;
            font-size: 11.5px;
            font-weight: 700;
            color: {TEXT_PRIMARY};
        }}
        QComboBox:hover {{
            border-color: #94A3B8;
        }}
        QComboBox:focus {{
            border: 1.5px solid {PRIMARY};
        }}
        QComboBox::drop-down {{
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 20px;
            border-left: none;
        }}
        QComboBox::down-arrow {{
            image: url("{CHEVRON_DOWN_PATH}");
            width: 9px;
            height: 9px;
        }}
    """)
    return cb


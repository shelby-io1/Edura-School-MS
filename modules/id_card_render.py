"""
ID card rendering and A4 sheet export for Edura.

The cards follow ISO/IEC 7810 ID-1 dimensions (86 x 54 mm) and are painted in
0.1 mm logical units so the on-screen preview and printed PDF share one layout.
Classes 1-5 receive landscape cards, Classes 6-10 portrait cards.
"""
import os
import re
from dataclasses import dataclass
from datetime import date
from typing import List, Optional, Tuple

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPageLayout,
    QPageSize, QPainter, QPainterPath, QPen, QPdfWriter
)
from PySide6.QtPrintSupport import QPrinter

import core.database as db
import core.theme as theme
from core.models import Student

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTO_DIR = os.path.join(BASE_DIR, "assets", "student_photos")

LANDSCAPE_SIZE = (860, 540)
PORTRAIT_SIZE = (540, 860)
CARD_GAP_MM = 8.0
PRINT_DPI = 600

_PHOTO_CACHE = {}
_LOGO_CACHE = {}
_ASSET_CACHE = {}


@dataclass
class CardBranding:
    school_name: str
    session: str
    logo_path: str = ""
    issue_date: str = ""
    stamp_path: str = ""
    signature_path: str = ""

    @property
    def initials(self) -> str:
        words = [w for w in re.split(r"\s+", self.school_name.strip()) if w]
        return "".join(w[0] for w in words[:3]).upper() or "ID"


def load_branding(stamp_id: str = "", signature_id: str = "") -> CardBranding:
    """Read the school identity and official stamp/signature shown on cards."""
    school = db.get_app_data("systemName", "EXCELLENCE SCHOOL SYSTEM") or "EXCELLENCE SCHOOL SYSTEM"
    logo = db.get_app_data("logoPath", "") or ""
    stamp = db.get_institution_asset("stamp", stamp_id) or {}
    signature = db.get_institution_asset("signature", signature_id) or {}
    try:
        session = db.get_progression_policy().get("academic_session") or "2025-2026"
    except Exception:
        session = "2025-2026"
    return CardBranding(
        school_name=school,
        session=str(session),
        logo_path=logo,
        issue_date=date.today().strftime("%d %b %Y"),
        stamp_path=str(stamp.get("path") or ""),
        signature_path=str(signature.get("path") or ""),
    )


def populate_asset_combo(combo, kind: str, preferred_id: str = "") -> None:
    """Fill a QComboBox with the stamps or signatures configured in IT Settings."""
    items = db.get_institution_assets(kind)
    default_item = db.get_default_institution_asset(kind)
    current = preferred_id if preferred_id is not None else (combo.currentData() or "")
    combo.blockSignals(True)
    combo.clear()
    if not items:
        combo.addItem(f"No {kind} in IT Settings", "")
        combo.setToolTip(f"Upload official {kind}s in IT Settings")
    else:
        default_name = default_item["name"] if default_item else items[0]["name"]
        combo.addItem(f"Default ({default_name})", "")
        for item in items:
            combo.addItem(item["name"], item["id"])
        idx = combo.findData(current) if current else 0
        combo.setCurrentIndex(idx if idx >= 0 else 0)
        combo.setToolTip(f"Choose any saved {kind} from IT Settings")
    combo.blockSignals(False)


def class_number(class_name) -> int:
    try:
        return int(str(class_name).strip())
    except (TypeError, ValueError):
        return 0


def is_landscape_class(class_name) -> bool:
    """Classes 1-5 use the horizontal card; Classes 6-10 use the vertical card."""
    return 1 <= class_number(class_name) <= 5


def card_size(landscape: bool) -> Tuple[int, int]:
    return LANDSCAPE_SIZE if landscape else PORTRAIT_SIZE


# ---------------------------------------------------------------------------
# Cached image loading
# ---------------------------------------------------------------------------

def _cached_image(path: str, cache: dict, max_side: int = 900) -> QImage:
    """Load an image once per file version.

    Images are kept as QImage because QPdfWriter's paint engine renders
    QPixmap sources inconsistently under nested clipping.
    """
    if not path or not os.path.isfile(path):
        return QImage()
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return QImage()
    key = (os.path.abspath(path), mtime)
    if key in cache:
        return cache[key]
    image = QImage(path)
    if not image.isNull() and max(image.width(), image.height()) > max_side:
        image = image.scaled(
            max_side, max_side, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
    if len(cache) > 200:
        cache.clear()
    cache[key] = image
    return image


def clear_photo_cache():
    _PHOTO_CACHE.clear()


def clear_asset_cache():
    _ASSET_CACHE.clear()
    _LOGO_CACHE.clear()


def _cover_source(image: QImage, target_aspect: float) -> QRectF:
    w, h = max(1, image.width()), max(1, image.height())
    src_aspect = w / h
    if src_aspect > target_aspect:
        new_w = h * target_aspect
        return QRectF((w - new_w) / 2, 0, new_w, h)
    new_h = w / target_aspect
    return QRectF(0, (h - new_h) / 2, w, new_h)


def _contain_target(rect: QRectF, image_aspect: float) -> QRectF:
    """Aspect-fit an image inside rect without cropping (keeps transparent edges)."""
    if rect.width() / max(1.0, rect.height()) > image_aspect:
        height = rect.height()
        width = height * image_aspect
    else:
        width = rect.width()
        height = width / max(0.001, image_aspect)
    return QRectF(
        rect.center().x() - width / 2,
        rect.center().y() - height / 2,
        width,
        height,
    )


# ---------------------------------------------------------------------------
# Painter helpers
# ---------------------------------------------------------------------------

def _font(size: float, weight=QFont.Weight.Normal, spacing: float = 0.0) -> QFont:
    f = QFont("Segoe UI")
    f.setPixelSize(max(1, int(round(size))))
    f.setWeight(weight)
    if spacing:
        # Absolute letter spacing is not consistently transformed by the PDF
        # paint engine; percentage spacing scales with the font at every DPI.
        f.setLetterSpacing(
            QFont.SpacingType.PercentageSpacing,
            100.0 + (spacing * 100.0 / max(1.0, size)),
        )
    return f


def _text(painter, rect, value, size, color, weight=QFont.Weight.Normal,
          align=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
          wrap=False, spacing=0.0):
    painter.setFont(_font(size, weight, spacing))
    painter.setPen(QColor(color))
    flags = align
    if wrap:
        flags = flags | Qt.TextFlag.TextWordWrap
    painter.drawText(rect, flags, str(value if value not in (None, "") else "—"))


def _elided_text(painter, rect, value, size, color, weight=QFont.Weight.Normal,
                 align=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter):
    f = _font(size, weight)
    metrics = QFontMetricsF(f)
    text = str(value if value not in (None, "") else "—")
    text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, rect.width())
    painter.setFont(f)
    painter.setPen(QColor(color))
    painter.drawText(rect, align, text)


def _fitted_font(value, width, height, max_size, min_size, weight, wrap=True) -> QFont:
    text = str(value or "")
    size = max_size
    while size > min_size:
        f = _font(size, weight)
        metrics = QFontMetricsF(f)
        flags = Qt.AlignmentFlag.AlignLeft
        if wrap:
            flags = flags | Qt.TextFlag.TextWordWrap
        bounds = metrics.boundingRect(QRectF(0, 0, width, 10000), flags, text)
        if bounds.height() <= height and bounds.width() <= width + 1:
            break
        size -= 2
    return _font(size, weight)


def _draw_fitted(painter, rect, value, max_size, min_size, color, weight,
                 align=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                 wrap=True):
    f = _fitted_font(value, rect.width(), rect.height(), max_size, min_size, weight, wrap)
    painter.setFont(f)
    painter.setPen(QColor(color))
    flags = align
    if wrap:
        flags = flags | Qt.TextFlag.TextWordWrap
    painter.drawText(rect, flags, str(value or "—"))


def _pill(painter, rect, value, bg, fg, size=15.0, border=None):
    painter.save()
    if border:
        painter.setPen(QPen(QColor(border), 1.5))
    else:
        painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(bg))
    painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
    _text(painter, rect, value, size, fg, QFont.Weight.Bold,
          Qt.AlignmentFlag.AlignCenter)
    painter.restore()


def _divider(painter, x1, x2, y, color="#E2E8F0", width=1.0):
    painter.setPen(QPen(QColor(color), width))
    painter.drawLine(QPointF(x1, y), QPointF(x2, y))


def _status_colors(status: str):
    status = (status or "ENROLLED").upper()
    if status == "ENROLLED":
        return theme.SECONDARY, theme.SECONDARY_LIGHT
    if status == "TRANSFERRED":
        return theme.WARNING, theme.WARNING_LIGHT
    return theme.TEXT_SECONDARY, "#F1F5F9"


def _reset_image_state(painter):
    """Flush QPdfWriter's leaked alpha state before drawing an image.

    The PDF paint engine keeps the alpha of a translucent fill active for the
    next image inside the same clip, which washes photos and logos out. An
    opaque fill at the card's rounded corner resets that state and is clipped
    away by the card outline, so nothing is visible.
    """
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#FFFFFF"))
    painter.fillRect(QRectF(0, 0, 1, 1), QColor("#FFFFFF"))


def _draw_logo(painter, rect: QRectF, branding: CardBranding, on_dark=True):
    path = QPainterPath()
    path.addEllipse(rect)
    _reset_image_state(painter)
    painter.save()
    painter.setClipPath(path)
    painter.fillRect(rect, QColor("#FFFFFF") if on_dark else QColor(theme.PRIMARY_LIGHT))
    image = _cached_image(branding.logo_path, _LOGO_CACHE, 512)
    if not image.isNull():
        painter.drawImage(rect, image, _cover_source(image, rect.width() / rect.height()))
    else:
        painter.fillRect(
            rect,
            QColor(255, 255, 255, 38) if on_dark else QColor(theme.PRIMARY)
        )
        _text(painter, rect, branding.initials, rect.height() * 0.34, "#FFFFFF",
              QFont.Weight.Bold, Qt.AlignmentFlag.AlignCenter)
    painter.restore()
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(
        QColor(255, 255, 255, 110) if on_dark else QColor("#C7D2FE"), 2
    ))
    painter.drawEllipse(rect)


def _draw_photo(painter, rect: QRectF, student: Student):
    diameter = min(rect.width(), rect.height())
    photo_rect = QRectF(
        rect.center().x() - diameter / 2,
        rect.center().y() - diameter / 2,
        diameter,
        diameter,
    )
    path = QPainterPath()
    path.addEllipse(photo_rect)
    _reset_image_state(painter)
    painter.save()
    painter.setClipPath(path)
    painter.fillRect(photo_rect, QColor(theme.PRIMARY_LIGHT))
    image = _cached_image(student.photo_path, _PHOTO_CACHE) if student else QImage()
    if not image.isNull():
        painter.drawImage(photo_rect, image, _cover_source(image, 1.0))
    else:
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#CBD5E1"))
        head_r = diameter * 0.155
        head_y = photo_rect.top() + diameter * 0.34
        cx = photo_rect.center().x()
        painter.drawEllipse(QPointF(cx, head_y), head_r, head_r)
        painter.drawRoundedRect(
            QRectF(cx - head_r * 1.9, head_y + head_r * 1.25,
                   head_r * 3.8, head_r * 3.4),
            head_r * 0.8, head_r * 0.8,
        )
    painter.restore()
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor("#C7D2FE"), 3))
    painter.drawEllipse(photo_rect)


def _draw_seal(painter, rect: QRectF, branding: CardBranding, color="#FFFFFF"):
    c = QColor(color)
    c.setAlpha(165)
    pen = QPen(c, 2)
    painter.setBrush(Qt.NoBrush)
    painter.setPen(pen)
    painter.drawEllipse(rect)
    inner = rect.adjusted(9, 9, -9, -9)
    pen.setStyle(Qt.DashLine)
    pen.setWidthF(1.2)
    pen.setColor(QColor(color))
    pen.color().setAlpha(90)
    painter.setPen(pen)
    painter.drawEllipse(inner)
    _text(painter, inner, branding.initials, rect.height() * 0.25, color,
          QFont.Weight.Bold, Qt.AlignmentFlag.AlignCenter, spacing=1.2)


def _draw_asset_image(painter, rect: QRectF, path: str, max_side: int = 900) -> bool:
    """Draw an uploaded PNG/JPG asset aspect-fit inside rect. Returns success."""
    image = _cached_image(path, _ASSET_CACHE, max_side)
    if image.isNull():
        return False
    target = _contain_target(rect, image.width() / max(1, image.height()))
    _reset_image_state(painter)
    painter.save()
    painter.drawImage(target, image)
    painter.restore()
    return True


def _draw_official_stamp(painter, rect: QRectF, branding: CardBranding,
                         color="#FFFFFF"):
    """Use the uploaded school stamp, falling back to the decorative seal."""
    if _draw_asset_image(painter, rect, branding.stamp_path):
        return True
    _draw_seal(painter, rect, branding, color)
    return False


def _draw_signature(painter, rect: QRectF, branding: CardBranding,
                    max_side: int = 900) -> bool:
    """Draw the uploaded authorized signature, if one is configured."""
    return _draw_asset_image(painter, rect, branding.signature_path, max_side)


def _draw_empty(painter, width, height, landscape):
    painter.fillRect(QRectF(0, 0, width, height), QColor("#FFFFFF"))
    cx, cy = width / 2, height / 2
    radius = 74 if landscape else 66
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(theme.PRIMARY_LIGHT))
    painter.drawEllipse(QPointF(cx, cy - 46), radius, radius)
    painter.setBrush(QColor("#C7D2FE"))
    painter.drawEllipse(QPointF(cx, cy - 70), 22, 22)
    painter.drawRoundedRect(QRectF(cx - 42, cy - 40, 84, 58), 26, 26)
    _text(painter, QRectF(30, cy + 52, width - 60, 32), "NO STUDENT SELECTED",
          21, theme.TEXT_PRIMARY, QFont.Weight.Bold, Qt.AlignmentFlag.AlignCenter,
          spacing=1.5)
    _text(painter, QRectF(40, cy + 88, width - 80, 28),
          "Adjust the search or filters to choose a student.",
          15, theme.TEXT_SECONDARY, QFont.Weight.Normal, Qt.AlignmentFlag.AlignCenter)


# ---------------------------------------------------------------------------
# Card fronts and backs
# ---------------------------------------------------------------------------

def paint_card(painter: QPainter, student: Optional[Student], side: str,
               landscape: bool, branding: CardBranding):
    """Paint one complete card at (0, 0) in 0.1 mm coordinates."""
    width, height = card_size(landscape)
    radius = 28

    painter.save()
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, width, height), radius, radius)
    painter.setClipPath(clip)
    painter.fillRect(QRectF(0, 0, width, height), QColor("#FFFFFF"))

    if student is None:
        _draw_empty(painter, width, height, landscape)
    elif landscape:
        if side == "back":
            _paint_landscape_back(painter, student, branding)
        else:
            _paint_landscape_front(painter, student, branding)
    else:
        if side == "back":
            _paint_portrait_back(painter, student, branding)
        else:
            _paint_portrait_front(painter, student, branding)
    painter.restore()

    painter.save()
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor("#CBD5E1"), 2))
    painter.drawRoundedRect(QRectF(1, 1, width - 2, height - 2), radius, radius)
    painter.restore()


def _landscape_brand_panel(painter, student, branding):
    panel_w, height = 250, 540
    grad = QLinearGradient(0, 0, panel_w, height)
    grad.setColorAt(0, QColor("#312E81"))
    grad.setColorAt(1, QColor("#4F46E5"))
    painter.fillRect(QRectF(0, 0, panel_w, height), grad)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(255, 255, 255, 18))
    painter.drawEllipse(QPointF(224, 474), 132, 132)
    painter.setBrush(QColor(255, 255, 255, 12))
    painter.drawEllipse(QPointF(30, 506), 96, 96)

    _draw_logo(painter, QRectF(89, 42, 72, 72), branding, on_dark=True)
    _draw_fitted(painter, QRectF(22, 126, 206, 66), branding.school_name,
                 21, 13, "#FFFFFF", QFont.Weight.Bold,
                 Qt.AlignmentFlag.AlignCenter, wrap=True)
    _text(painter, QRectF(20, 200, 210, 20), "STUDENT IDENTITY CARD", 13.5,
          "#C7D2FE", QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignCenter, spacing=2.2)
    _divider(painter, 56, 194, 236, "#FFFFFF", 0.8)

    if not (branding.stamp_path and os.path.isfile(branding.stamp_path)):
        _draw_seal(painter, QRectF(78, 296, 94, 94), branding, "#FFFFFF")
    else:
        badge_rect = QRectF(36, 318, 178, 48)
        painter.setPen(QPen(QColor(255, 255, 255, 70), 1.2))
        painter.setBrush(QColor(255, 255, 255, 24))
        painter.drawRoundedRect(badge_rect, 12, 12)
        _text(painter, badge_rect, f"CLASS {student.class_name}", 17.5,
              "#FFFFFF", QFont.Weight.Bold, Qt.AlignmentFlag.AlignCenter, spacing=1.6)

    _text(painter, QRectF(28, 418, 194, 18), "OFFICIAL STUDENT ID", 10.5,
          "#E0E7FF", QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignCenter, spacing=1.4)
    _text(painter, QRectF(24, 452, 202, 20), f"SESSION {branding.session}", 11.5,
          "#C7D2FE", QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignCenter, spacing=1.0)


def _paint_landscape_front(painter, student, branding):
    _landscape_brand_panel(painter, student, branding)
    x, right = 282, 830

    _text(painter, QRectF(x, 30, 300, 22), "STUDENT IDENTITY CARD", 15.5,
          theme.PRIMARY, QFont.Weight.Bold, spacing=1.5)

    status = (student.status or "ENROLLED").upper()
    _pill(painter, QRectF(600, 24, 104, 32), f"CLASS {student.class_name}",
          theme.PRIMARY_LIGHT, theme.PRIMARY, 14.0, "#C7D2FE")
    status_fg, status_bg = _status_colors(status)
    _pill(painter, QRectF(714, 24, 116, 32), status, status_bg, status_fg, 12.5)
    _divider(painter, x, right, 68, "#E2E8F0", 1.0)

    _draw_photo(painter, QRectF(x, 88, 172, 208), student)
    _draw_official_stamp(painter, QRectF(318, 312, 100, 100), branding, theme.PRIMARY)
    _text(painter, QRectF(282, 420, 172, 16), "OFFICIAL STAMP", 9.5,
          theme.TEXT_TERTIARY, QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignCenter,
          spacing=1.2)

    details_x = 480
    details_w = right - details_x
    _draw_fitted(painter, QRectF(details_x, 82, details_w, 74),
                 student.get_full_name(), 35, 20, theme.TEXT_PRIMARY,
                 QFont.Weight.Bold, wrap=True)

    _text(painter, QRectF(details_x, 164, details_w, 16), "FATHER / GUARDIAN",
          12.0, theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=1.2)
    _elided_text(painter, QRectF(details_x, 181, details_w, 24),
                 student.father_name or "Not recorded", 19, theme.TEXT_PRIMARY,
                 QFont.Weight.DemiBold)
    _divider(painter, details_x, right, 218, "#E2E8F0", 0.8)

    col2 = 660
    col1_w = col2 - details_x - 18
    col2_w = right - col2
    rows = [
        ("ADMISSION NO", student.admission_no, "BLOOD GROUP", student.blood_group or "—"),
        ("CONTACT", student.contact or "—", "B-FORM / CNIC", student.cnic or "—"),
    ]
    for row_index, (label1, value1, label2, value2) in enumerate(rows):
        top = 232 + row_index * 62
        _text(painter, QRectF(details_x, top, col1_w, 15), label1, 11.0,
              theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=1.0)
        _elided_text(painter, QRectF(details_x, top + 15, col1_w, 24),
                     value1, 18, theme.TEXT_PRIMARY, QFont.Weight.DemiBold)
        _text(painter, QRectF(col2, top, col2_w, 15), label2, 11.0,
              theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=1.0)
        _elided_text(painter, QRectF(col2, top + 15, col2_w, 24),
                     value2, 18, theme.TEXT_PRIMARY, QFont.Weight.DemiBold)

    _text(painter, QRectF(details_x, 354, details_w, 15), "RESIDENTIAL ADDRESS",
          11.0, theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=1.0)
    _elided_text(painter, QRectF(details_x, 370, details_w, 22),
                 student.address or "Not recorded", 16, theme.TEXT_SECONDARY)

    _footer_band(painter, 250, 470, 610, 70,
                 f"PROPERTY OF {branding.school_name.upper()}",
                 "If found, please return to the school office.",
                 branding, dark_text=True)


def _footer_band(painter, x, y, width, height, line1, line2, branding,
                 dark_text=False, principal=True, show_validity=True):
    painter.save()
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#F8FAFC"))
    painter.drawRect(QRectF(x, y, width, height))
    _divider(painter, x, x + width, y, "#E2E8F0", 1.0)

    text_color = theme.TEXT_SECONDARY if not dark_text else theme.TEXT_SECONDARY
    left_w = width - 252 if principal else width * 0.62
    if show_validity:
        _text(painter, QRectF(x + 28, y + 8, left_w, 16),
              f"VALID · SESSION {branding.session}", 9.5, theme.PRIMARY,
              QFont.Weight.Bold, spacing=0.5)
        _elided_text(painter, QRectF(x + 28, y + 26, left_w, 17),
                     line1, 10.0, text_color, QFont.Weight.DemiBold)
        _elided_text(painter, QRectF(x + 28, y + 43, left_w, 16),
                     line2, 9.5, theme.TEXT_TERTIARY)
    else:
        _elided_text(painter, QRectF(x + 28, y + 14, left_w, 18),
                     line1, 10.5, text_color, QFont.Weight.DemiBold)
        _elided_text(painter, QRectF(x + 28, y + 34, left_w, 18),
                     line2, 10.0, theme.TEXT_TERTIARY)

    if principal:
        line_x2 = x + width - 28
        line_x1 = line_x2 - 176
        _draw_signature(painter, QRectF(line_x1, y + 6, 176, 34), branding)
        _divider(painter, line_x1, line_x2, y + 43, "#94A3B8", 0.8)
        _text(painter, QRectF(line_x1, y + 47, 176, 14), "PRINCIPAL", 9.5,
              theme.TEXT_TERTIARY, QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignCenter,
              spacing=1.2)
    painter.restore()


def _paint_landscape_back(painter, student, branding):
    header_h = 96
    grad = QLinearGradient(0, 0, 860, header_h)
    grad.setColorAt(0, QColor("#312E81"))
    grad.setColorAt(1, QColor("#4338CA"))
    painter.fillRect(QRectF(0, 0, 860, header_h), grad)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(255, 255, 255, 16))
    painter.drawEllipse(QPointF(798, 20), 92, 92)

    _draw_logo(painter, QRectF(32, 22, 52, 52), branding, on_dark=True)
    _elided_text(painter, QRectF(96, 20, 520, 28), branding.school_name, 18,
                 "#FFFFFF", QFont.Weight.Bold)
    _text(painter, QRectF(96, 50, 520, 20), "CARDHOLDER DETAILS & TERMS OF USE",
          12.5, "#C7D2FE", QFont.Weight.DemiBold, spacing=1.7)
    _text(painter, QRectF(620, 36, 212, 20), f"SESSION {branding.session}", 10.5,
          "#E0E7FF", QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignRight, spacing=0.8)

    left_x, left_w = 34, 360
    _text(painter, QRectF(left_x, 114, left_w, 18), "STUDENT DETAILS", 12.5,
          theme.PRIMARY, QFont.Weight.Bold, spacing=1.5)
    _divider(painter, left_x, left_x + left_w, 138, "#E2E8F0", 1.0)

    rows = [
        ("ADMISSION NO", student.admission_no),
        ("CLASS / GRADE", f"Class {student.class_name}"),
        ("FATHER / GUARDIAN", student.father_name or "—"),
        ("CONTACT", student.contact or "—"),
        ("BLOOD GROUP", student.blood_group or "—"),
        ("B-FORM / CNIC", student.cnic or "—"),
    ]
    for index, (label, value) in enumerate(rows):
        top = 152 + index * 36
        _text(painter, QRectF(left_x, top, left_w, 14), label, 10.5,
              theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=0.9)
        _elided_text(painter, QRectF(left_x, top + 14, left_w, 20), value, 16.5,
                     theme.TEXT_PRIMARY, QFont.Weight.DemiBold)

    _text(painter, QRectF(left_x, 380, left_w, 14), "RESIDENTIAL ADDRESS",
          10.5, theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=0.9)
    _text(painter, QRectF(left_x, 396, left_w, 38), student.address or "Not recorded",
          14.5, theme.TEXT_SECONDARY, QFont.Weight.Normal, wrap=True)

    right_x, right_w = 430, 396
    _text(painter, QRectF(right_x, 114, right_w, 18), "EMERGENCY CONTACT", 12.5,
          theme.PRIMARY, QFont.Weight.Bold, spacing=1.5)
    _divider(painter, right_x, right_x + right_w, 138, "#E2E8F0", 1.0)
    panel = QRectF(right_x, 147, right_w, 66)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(theme.PRIMARY_LIGHT))
    painter.drawRoundedRect(panel, 10, 10)
    _elided_text(painter, QRectF(right_x + 14, 154, right_w - 90, 22),
                 student.father_name or "Not recorded", 16.5, theme.TEXT_PRIMARY,
                 QFont.Weight.DemiBold)
    _text(painter, QRectF(right_x + right_w - 80, 156, 66, 16), "GUARDIAN", 9.5,
          theme.PRIMARY, QFont.Weight.Bold, Qt.AlignmentFlag.AlignRight, spacing=1.0)
    _elided_text(painter, QRectF(right_x + 14, 178, right_w - 28, 22),
                 student.contact or "—", 14.5, theme.TEXT_SECONDARY)

    _text(painter, QRectF(right_x, 236, right_w, 18), "TERMS OF USE", 12.5,
          theme.PRIMARY, QFont.Weight.Bold, spacing=1.5)
    _divider(painter, right_x, right_x + right_w, 260, "#E2E8F0", 1.0)
    terms = [
        "Carry this card during school hours.",
        "Non-transferable and remains school property.",
        "Report loss or damage to the school office.",
        "Return this card to the school office if found.",
    ]
    for index, term in enumerate(terms):
        top = 278 + index * 29
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.PRIMARY))
        painter.drawEllipse(QPointF(right_x + 6, top + 8), 3, 3)
        _elided_text(painter, QRectF(right_x + 18, top, right_w - 18, 20), term,
                     14.5, theme.TEXT_SECONDARY)

    _footer_band(painter, 0, 470, 860, 70,
                 f"ISSUED {branding.issue_date.upper()}  ·  RETURN TO THE SCHOOL OFFICE IF FOUND",
                 f"This card is the property of {branding.school_name}.",
                 branding, principal=True, show_validity=False)


def _paint_portrait_front(painter, student, branding):
    grad = QLinearGradient(0, 0, 540, 210)
    grad.setColorAt(0, QColor("#312E81"))
    grad.setColorAt(1, QColor("#4F46E5"))
    painter.fillRect(QRectF(0, 0, 540, 210), grad)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(255, 255, 255, 18))
    painter.drawEllipse(QPointF(506, 36), 106, 106)
    painter.setBrush(QColor(255, 255, 255, 11))
    painter.drawEllipse(QPointF(104, 224), 126, 126)

    _draw_logo(painter, QRectF(32, 30, 64, 64), branding, on_dark=True)
    _draw_fitted(painter, QRectF(112, 26, 396, 54), branding.school_name,
                 21.5, 13, "#FFFFFF", QFont.Weight.Bold,
                 Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                 wrap=True)
    _text(painter, QRectF(112, 88, 360, 18), "STUDENT IDENTITY CARD", 12.5,
          "#C7D2FE", QFont.Weight.DemiBold, spacing=1.8)
    _text(painter, QRectF(112, 110, 360, 18), f"SESSION {branding.session}", 11.0,
          "#C7D2FE", QFont.Weight.Medium, spacing=0.8)

    _pill(painter, QRectF(32, 156, 96, 30), f"CLASS {student.class_name}",
          "#FFFFFF", theme.PRIMARY_DARK, 13.0)
    status = (student.status or "ENROLLED").upper()
    status_fg, status_bg = _status_colors(status)
    _pill(painter, QRectF(380, 156, 112, 30), status, status_bg, status_fg, 11.5)

    _draw_photo(painter, QRectF(180, 154, 180, 222), student)

    _draw_fitted(painter, QRectF(38, 396, 464, 48), student.get_full_name(),
                 32, 19, theme.TEXT_PRIMARY, QFont.Weight.Bold,
                 Qt.AlignmentFlag.AlignCenter, wrap=True)
    _elided_text(painter, QRectF(48, 448, 444, 24), student.father_name or "Not recorded",
                 17, theme.TEXT_SECONDARY, QFont.Weight.Medium,
                 Qt.AlignmentFlag.AlignCenter)
    _divider(painter, 48, 492, 486, "#E2E8F0", 1.0)

    left_x, right_x = 48, 288
    col_w = 204
    rows = [
        ("ADMISSION NO", student.admission_no, "BLOOD GROUP", student.blood_group or "—"),
        ("CONTACT", student.contact or "—", "ADMISSION DATE", student.admission_date or "—"),
        ("B-FORM / CNIC", student.cnic or "—", "AGE", f"{student.age} years" if student.age else "—"),
    ]
    for row_index, (label1, value1, label2, value2) in enumerate(rows):
        top = 506 + row_index * 56
        _text(painter, QRectF(left_x, top, col_w, 15), label1, 10.5,
              theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=0.8)
        _elided_text(painter, QRectF(left_x, top + 16, col_w, 22), value1, 17.5,
                     theme.TEXT_PRIMARY, QFont.Weight.DemiBold)
        _text(painter, QRectF(right_x, top, col_w, 15), label2, 10.5,
              theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=0.8)
        _elided_text(painter, QRectF(right_x, top + 16, col_w, 22), value2, 17.5,
                     theme.TEXT_PRIMARY, QFont.Weight.DemiBold)

    _divider(painter, 48, 238, 694, "#94A3B8", 0.8)
    _draw_signature(painter, QRectF(48, 660, 190, 32), branding)
    _text(painter, QRectF(48, 700, 190, 15), "PRINCIPAL", 9.5,
          theme.TEXT_TERTIARY, QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignCenter,
          spacing=1.2)
    _draw_official_stamp(painter, QRectF(354, 670, 100, 100), branding, theme.PRIMARY)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#F8FAFC"))
    painter.drawRect(QRectF(0, 782, 540, 78))
    _divider(painter, 0, 540, 782, "#E2E8F0", 1.0)
    _text(painter, QRectF(48, 794, 250, 18), f"VALID · SESSION {branding.session}",
          10.5, theme.PRIMARY, QFont.Weight.Bold, spacing=0.6)
    _text(painter, QRectF(48, 814, 300, 18),
          "If found, please return to the school office.", 10.0,
          theme.TEXT_TERTIARY, QFont.Weight.Normal)
    _text(painter, QRectF(320, 794, 172, 18), f"ISSUED {branding.issue_date.upper()}",
          9.0, theme.TEXT_SECONDARY, QFont.Weight.DemiBold,
          Qt.AlignmentFlag.AlignRight, spacing=0.5)


def _paint_portrait_back(painter, student, branding):
    grad = QLinearGradient(0, 0, 540, 112)
    grad.setColorAt(0, QColor("#312E81"))
    grad.setColorAt(1, QColor("#4338CA"))
    painter.fillRect(QRectF(0, 0, 540, 112), grad)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(255, 255, 255, 16))
    painter.drawEllipse(QPointF(512, 4), 92, 92)

    _draw_logo(painter, QRectF(28, 26, 58, 58), branding, on_dark=True)
    _draw_fitted(painter, QRectF(100, 22, 412, 46), branding.school_name,
                 18.5, 12, "#FFFFFF", QFont.Weight.Bold,
                 Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                 wrap=True)
    _text(painter, QRectF(100, 72, 400, 18), "CARD DETAILS & TERMS OF USE",
          11.5, "#C7D2FE", QFont.Weight.DemiBold, spacing=1.6)

    left_x, width = 36, 468
    _text(painter, QRectF(left_x, 136, width, 18), "STUDENT DETAILS", 12.5,
          theme.PRIMARY, QFont.Weight.Bold, spacing=1.5)
    _divider(painter, left_x, left_x + width, 160, "#E2E8F0", 1.0)

    rows = [
        ("ADMISSION NO", student.admission_no),
        ("CLASS / GRADE", f"Class {student.class_name}"),
        ("FATHER / GUARDIAN", student.father_name or "—"),
        ("CONTACT", student.contact or "—"),
        ("BLOOD GROUP", student.blood_group or "—"),
        ("B-FORM / CNIC", student.cnic or "—"),
    ]
    for index, (label, value) in enumerate(rows):
        top = 174 + index * 45
        _text(painter, QRectF(left_x, top, width, 14), label, 10.5,
              theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=0.9)
        _elided_text(painter, QRectF(left_x, top + 15, width, 22), value, 17.0,
                     theme.TEXT_PRIMARY, QFont.Weight.DemiBold)

    _text(painter, QRectF(left_x, 448, width, 14), "RESIDENTIAL ADDRESS",
          10.5, theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=0.9)
    _text(painter, QRectF(left_x, 464, width, 40), student.address or "Not recorded",
          15.0, theme.TEXT_SECONDARY, QFont.Weight.Normal, wrap=True)

    panel = QRectF(left_x, 518, width, 72)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(theme.PRIMARY_LIGHT))
    painter.drawRoundedRect(panel, 10, 10)
    _text(painter, QRectF(left_x + 16, 526, 220, 16), "EMERGENCY CONTACT", 10.0,
          theme.PRIMARY, QFont.Weight.Bold, spacing=1.2)
    _elided_text(painter, QRectF(left_x + 16, 544, width - 32, 22),
                 student.father_name or "Not recorded", 16.5, theme.TEXT_PRIMARY,
                 QFont.Weight.DemiBold)
    _elided_text(painter, QRectF(left_x + 16, 566, width - 32, 18),
                 student.contact or "—", 14.0, theme.TEXT_SECONDARY)

    _text(painter, QRectF(left_x, 612, width, 18), "TERMS OF USE", 12.5,
          theme.PRIMARY, QFont.Weight.Bold, spacing=1.5)
    _divider(painter, left_x, left_x + width, 636, "#E2E8F0", 1.0)
    terms = [
        "Carry this card at all times during school hours.",
        "The card is non-transferable and remains school property.",
        "Report loss or damage immediately to the school office.",
        "Return this card to the school office if found.",
    ]
    for index, term in enumerate(terms):
        top = 652 + index * 34
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.PRIMARY))
        painter.drawEllipse(QPointF(left_x + 6, top + 8), 3, 3)
        _text(painter, QRectF(left_x + 18, top, width - 18, 24), term, 14.0,
              theme.TEXT_SECONDARY, QFont.Weight.Normal)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#F8FAFC"))
    painter.drawRect(QRectF(0, 806, 540, 54))
    _divider(painter, 0, 540, 806, "#E2E8F0", 1.0)
    _text(painter, QRectF(left_x, 818, 300, 16),
          f"ISSUED {branding.issue_date.upper()} · SESSION {branding.session}",
          9.0, theme.TEXT_SECONDARY, QFont.Weight.DemiBold, spacing=0.3)
    _text(painter, QRectF(300, 818, 204, 16), "RETURN IF FOUND", 9.0,
          theme.PRIMARY, QFont.Weight.Bold, Qt.AlignmentFlag.AlignRight, spacing=0.8)


# ---------------------------------------------------------------------------
# A4 sheet / PDF / printer export
# ---------------------------------------------------------------------------

def plan_sheets(students: List[Student]) -> List[Tuple[List[Student], bool, str]]:
    """Split cards into front/back sheet pairs, grouped by orientation."""
    groups = [
        (True, sorted(
            [s for s in students if is_landscape_class(s.class_name)],
            key=lambda s: (class_number(s.class_name), s.get_full_name().lower()))),
        (False, sorted(
            [s for s in students if not is_landscape_class(s.class_name)],
            key=lambda s: (class_number(s.class_name), s.get_full_name().lower()))),
    ]
    sheets = []
    for landscape, group in groups:
        capacity = 8 if landscape else 9
        for start in range(0, len(group), capacity):
            chunk = group[start:start + capacity]
            sheets.append((chunk, landscape, "front"))
            sheets.append((chunk, landscape, "back"))
    return sheets


def _grid_rects(page_w, page_h, landscape, count):
    card_w, card_h = (86.0, 54.0) if landscape else (54.0, 86.0)
    cols, rows = (2, 4) if landscape else (3, 3)
    gap = CARD_GAP_MM
    block_w = cols * card_w + (cols - 1) * gap
    block_h = rows * card_h + (rows - 1) * gap
    start_x = (page_w - block_w) / 2
    start_y = (page_h - block_h) / 2
    rects = []
    for index in range(count):
        row, col = divmod(index, cols)
        rects.append(QRectF(
            start_x + col * (card_w + gap),
            start_y + row * (card_h + gap),
            card_w, card_h,
        ))
    return rects


def _paint_sheet(painter, device, students, landscape, side, branding):
    layout = device.pageLayout()
    page_rect = layout.fullRect(QPageLayout.Unit.Millimeter)
    dpi_x = device.logicalDpiX()
    dpi_y = device.logicalDpiY()

    painter.save()
    painter.resetTransform()
    painter.setClipping(False)
    painter.fillRect(page_rect, QColor("#FFFFFF"))
    painter.scale(dpi_x / 25.4, dpi_y / 25.4)

    rects = _grid_rects(page_rect.width(), page_rect.height(), landscape, len(students))
    for student, rect in zip(students, rects):
        painter.save()
        painter.setClipRect(rect)
        painter.translate(rect.topLeft())
        painter.scale(0.1, 0.1)
        paint_card(painter, student, side, landscape, branding)
        painter.restore()

        painter.save()
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#94A3B8"), 0.2, Qt.DashLine))
        painter.drawRect(QRectF(rect.x() - 1.2, rect.y() - 1.2,
                                rect.width() + 2.4, rect.height() + 2.4))
        painter.restore()
    painter.restore()


def _render_sheets(painter, device, students, branding) -> int:
    sheets = plan_sheets(students)
    for index, (chunk, landscape, side) in enumerate(sheets):
        if index:
            device.newPage()
        _paint_sheet(painter, device, chunk, landscape, side, branding)
    return len(sheets)


def render_cards_to_pdf(path: str, students: List[Student], branding: CardBranding) -> int:
    """Write front/back card sheets to a PDF and return the page count."""
    writer = QPdfWriter(path)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageOrientation(QPageLayout.Orientation.Portrait)
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    writer.setResolution(PRINT_DPI)
    writer.setTitle("Student ID Cards")
    writer.setCreator("Edura School Management System")

    painter = QPainter(writer)
    if not painter.isActive():
        raise RuntimeError("Could not start the PDF renderer.")
    try:
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        return _render_sheets(painter, writer, students, branding)
    finally:
        painter.end()


def render_cards_to_printer(printer: QPrinter, students: List[Student],
                            branding: CardBranding) -> int:
    """Send front/back card sheets to an already configured printer."""
    painter = QPainter()
    if not painter.begin(printer):
        raise RuntimeError("Could not start the print job.")
    try:
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        return _render_sheets(painter, printer, students, branding)
    finally:
        painter.end()


def page_count(students: List[Student]) -> int:
    return len(plan_sheets(students))

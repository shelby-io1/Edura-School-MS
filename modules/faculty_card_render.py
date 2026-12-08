"""
Faculty and staff ID card rendering for Edura.

Cards use the same ISO ID-1 geometry as student cards but are always portrait.
Each department gets its own palette so teaching, administrative, security, and
support staff cards are visually distinct while sharing one layout.
"""
import os
from dataclasses import dataclass
from typing import List, Tuple

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QLinearGradient, QPageLayout, QPageSize, QPainter,
    QPainterPath, QPen, QPdfWriter,
)
from PySide6.QtPrintSupport import QPrinter

import core.theme as theme
from core.models import Staff
from modules.id_card_render import (
    BASE_DIR, CardBranding, PRINT_DPI, _cached_image, _cover_source,
    _draw_fitted, _draw_logo, _draw_official_stamp, _draw_signature,
    _divider, _elided_text, _grid_rects, _pill, _reset_image_state, _text,
    card_size,
)

STAFF_PHOTO_DIR = os.path.join(BASE_DIR, "assets", "staff_photos")
_PHOTO_CACHE = {}


@dataclass(frozen=True)
class StaffCardPalette:
    key: str
    label: str
    dark: str
    mid: str
    light: str
    soft: str
    border: str


_PALETTES = {
    "teaching": StaffCardPalette(
        "teaching", "Teaching",
        "#312E81", "#4F46E5", "#6366F1", "#EEF2FF", "#C7D2FE",
    ),
    "administration": StaffCardPalette(
        "administration", "Administration",
        "#5B21B6", "#7C3AED", "#8B5CF6", "#F5F3FF", "#DDD6FE",
    ),
    "security": StaffCardPalette(
        "security", "Security",
        "#065F46", "#059669", "#10B981", "#ECFDF5", "#A7F3D0",
    ),
    "support": StaffCardPalette(
        "support", "Support",
        "#9A3412", "#EA580C", "#F97316", "#FFF7ED", "#FED7AA",
    ),
    "general": StaffCardPalette(
        "general", "Faculty",
        "#334155", "#475569", "#64748B", "#F1F5F9", "#CBD5E1",
    ),
}


def staff_palette(staff_type: str = "", designation: str = "") -> StaffCardPalette:
    """Resolve a department palette from the staff type, with designation fallback."""
    text = f"{staff_type or ''} {designation or ''}".strip().lower()
    if "teach" in text or "faculty" in text or "lecturer" in text or "teacher" in text:
        return _PALETTES["teaching"]
    if "secur" in text or "guard" in text or "watch" in text:
        return _PALETTES["security"]
    if "support" in text or "maintenance" in text or "transport" in text or "sweeper" in text:
        return _PALETTES["support"]
    if "admin" in text or "office" in text or "account" in text or "clerk" in text:
        return _PALETTES["administration"]
    return _PALETTES["general"]




def _status_colors(status: str):
    status = (status or "ACTIVE").upper()
    if status in ("ACTIVE", "ENROLLED", "PRESENT", "PAID", "DISBURSED"):
        return theme.SECONDARY, theme.SECONDARY_LIGHT
    if status in ("INACTIVE", "TERMINATED", "SUSPENDED"):
        return theme.DANGER, theme.DANGER_LIGHT
    if status in ("ON LEAVE", "LEAVE", "PENDING"):
        return theme.WARNING, theme.WARNING_LIGHT
    return theme.TEXT_SECONDARY, "#F1F5F9"


def _draw_staff_photo(painter, rect: QRectF, staff: Staff,
                      palette: StaffCardPalette):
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
    painter.fillRect(photo_rect, QColor(palette.soft))
    image = _cached_image(staff.photo_path, _PHOTO_CACHE) if staff else None
    if image is not None and not image.isNull():
        painter.drawImage(
            photo_rect, image, _cover_source(image, 1.0)
        )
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
    painter.setPen(QPen(QColor(palette.border), 3))
    painter.drawEllipse(photo_rect)


def clear_staff_photo_cache():
    """Drop cached staff portraits after an upload or removal."""
    _PHOTO_CACHE.clear()


def _draw_staff_empty(painter, width, height, palette: StaffCardPalette):
    painter.fillRect(QRectF(0, 0, width, height), QColor("#FFFFFF"))
    cx, cy = width / 2, height / 2
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(palette.soft))
    painter.drawEllipse(QPointF(cx, cy - 46), 66, 66)
    painter.setBrush(QColor(palette.border))
    painter.drawEllipse(QPointF(cx, cy - 70), 22, 22)
    painter.drawRoundedRect(QRectF(cx - 42, cy - 40, 84, 58), 26, 26)
    _text(painter, QRectF(30, cy + 52, width - 60, 32), "NO STAFF SELECTED",
          21, theme.TEXT_PRIMARY, QFont.Weight.Bold,
          Qt.AlignmentFlag.AlignCenter, spacing=1.5)
    _text(painter, QRectF(40, cy + 88, width - 80, 28),
          "Choose a faculty or staff member from the list.",
          15, theme.TEXT_SECONDARY, QFont.Weight.Normal,
          Qt.AlignmentFlag.AlignCenter)


def paint_staff_card(painter: QPainter, staff: Staff, side: str,
                     landscape: bool, branding: CardBranding):
    """Paint one complete staff card at (0, 0) in 0.1 mm coordinates."""
    width, height = card_size(False)
    radius = 28
    palette = staff_palette(
        getattr(staff, "staff_type", "") if staff else "",
        getattr(staff, "designation", "") if staff else "",
    )

    painter.save()
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, width, height), radius, radius)
    painter.setClipPath(clip)
    painter.fillRect(QRectF(0, 0, width, height), QColor("#FFFFFF"))

    if staff is None:
        _draw_staff_empty(painter, width, height, palette)
    elif side == "back":
        _paint_staff_back(painter, staff, branding, palette)
    else:
        _paint_staff_front(painter, staff, branding, palette)
    painter.restore()

    painter.save()
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor("#CBD5E1"), 2))
    painter.drawRoundedRect(
        QRectF(1, 1, width - 2, height - 2), radius, radius
    )
    painter.restore()


def _paint_staff_front(painter, staff: Staff, branding: CardBranding,
                       palette: StaffCardPalette):
    grad = QLinearGradient(0, 0, 540, 210)
    grad.setColorAt(0, QColor(palette.dark))
    grad.setColorAt(1, QColor(palette.mid))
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
    _text(painter, QRectF(112, 88, 360, 18), "FACULTY IDENTITY CARD", 12.5,
          "#FFFFFF", QFont.Weight.DemiBold, spacing=1.8)
    _text(painter, QRectF(112, 110, 360, 18),
          f"SESSION {branding.session}", 11.0, "#FFFFFF",
          QFont.Weight.Medium, spacing=0.8)

    _pill(painter, QRectF(32, 156, 164, 30), palette.label.upper(),
          "#FFFFFF", palette.dark, 12.0)
    status = (staff.status or "ACTIVE").upper()
    status_fg, status_bg = _status_colors(status)
    _pill(painter, QRectF(380, 156, 112, 30), status, status_bg, status_fg, 11.5)

    _draw_staff_photo(painter, QRectF(180, 154, 180, 222), staff, palette)

    _draw_fitted(painter, QRectF(38, 396, 464, 48), staff.get_full_name(),
                 32, 19, theme.TEXT_PRIMARY, QFont.Weight.Bold,
                 Qt.AlignmentFlag.AlignCenter, wrap=True)
    _elided_text(painter, QRectF(48, 448, 444, 24),
                 staff.designation or staff.staff_type or "Staff",
                 17, palette.mid, QFont.Weight.DemiBold,
                 Qt.AlignmentFlag.AlignCenter)
    _divider(painter, 48, 492, 486, "#E2E8F0", 1.0)

    left_x, right_x = 48, 288
    col_w = 204
    rows = [
        ("STAFF ID", staff.staff_id, "DEPARTMENT", staff.staff_type),
        ("CONTACT", staff.contact or "—", "JOINED", staff.join_date or "—"),
        ("BLOOD GROUP", staff.blood_group or "—", "EXPERIENCE", staff.experience or "—"),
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
    _text(painter, QRectF(48, 700, 190, 15), "AUTHORIZED SIGNATURE", 9.5,
          theme.TEXT_TERTIARY, QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignCenter,
          spacing=1.2)
    _draw_official_stamp(painter, QRectF(354, 670, 100, 100), branding, palette.mid)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#F8FAFC"))
    painter.drawRect(QRectF(0, 782, 540, 78))
    _divider(painter, 0, 540, 782, "#E2E8F0", 1.0)
    _text(painter, QRectF(48, 794, 250, 18),
          f"VALID · SESSION {branding.session}", 10.5, palette.mid,
          QFont.Weight.Bold, spacing=0.6)
    _text(painter, QRectF(48, 814, 300, 18),
          "If found, please return to the school office.", 10.0,
          theme.TEXT_TERTIARY, QFont.Weight.Normal)
    _text(painter, QRectF(320, 794, 172, 18),
          f"ISSUED {branding.issue_date.upper()}", 9.0, theme.TEXT_SECONDARY,
          QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignRight, spacing=0.5)


def _paint_staff_back(painter, staff: Staff, branding: CardBranding,
                      palette: StaffCardPalette):
    grad = QLinearGradient(0, 0, 540, 112)
    grad.setColorAt(0, QColor(palette.dark))
    grad.setColorAt(1, QColor(palette.mid))
    painter.fillRect(QRectF(0, 0, 540, 112), grad)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(255, 255, 255, 16))
    painter.drawEllipse(QPointF(512, 4), 92, 92)

    _draw_logo(painter, QRectF(28, 26, 58, 58), branding, on_dark=True)
    _draw_fitted(painter, QRectF(100, 22, 412, 46), branding.school_name,
                 18.5, 12, "#FFFFFF", QFont.Weight.Bold,
                 Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                 wrap=True)
    _text(painter, QRectF(100, 72, 400, 18),
          "STAFF CARD DETAILS & TERMS OF USE", 11.5, "#FFFFFF",
          QFont.Weight.DemiBold, spacing=1.6)

    left_x, width = 36, 468
    _text(painter, QRectF(left_x, 136, width, 18), "STAFF DETAILS", 12.5,
          palette.mid, QFont.Weight.Bold, spacing=1.5)
    _divider(painter, left_x, left_x + width, 160, "#E2E8F0", 1.0)

    rows = [
        ("STAFF ID", staff.staff_id),
        ("DEPARTMENT", staff.staff_type),
        ("DESIGNATION", staff.designation),
        ("CONTACT", staff.contact or "—"),
        ("EMAIL", staff.email or "—"),
        ("JOINED", staff.join_date or "—"),
        ("QUALIFICATION", staff.qualification or "—"),
    ]
    for index, (label, value) in enumerate(rows):
        top = 174 + index * 40
        _text(painter, QRectF(left_x, top, width, 14), label, 10.5,
              theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=0.9)
        _elided_text(painter, QRectF(left_x, top + 15, width, 22), value,
                     16.5, theme.TEXT_PRIMARY, QFont.Weight.DemiBold)

    _text(painter, QRectF(left_x, 468, width, 14), "RESIDENTIAL ADDRESS",
          10.5, theme.TEXT_TERTIARY, QFont.Weight.DemiBold, spacing=0.9)
    _text(painter, QRectF(left_x, 484, width, 42),
          staff.address or "Not recorded", 14.5, theme.TEXT_SECONDARY,
          QFont.Weight.Normal, wrap=True)

    panel = QRectF(left_x, 540, width, 72)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(palette.soft))
    painter.drawRoundedRect(panel, 10, 10)
    _text(painter, QRectF(left_x + 16, 548, 250, 16), "EMERGENCY CONTACT",
          10.0, palette.mid, QFont.Weight.Bold, spacing=1.2)
    _elided_text(painter, QRectF(left_x + 16, 566, width - 32, 22),
                 staff.father_name or "Not recorded", 16.5,
                 theme.TEXT_PRIMARY, QFont.Weight.DemiBold)
    _elided_text(painter, QRectF(left_x + 16, 588, width - 32, 18),
                 staff.contact or "—", 14.0, theme.TEXT_SECONDARY)

    _text(painter, QRectF(left_x, 632, width, 18), "TERMS OF USE", 12.5,
          palette.mid, QFont.Weight.Bold, spacing=1.5)
    _divider(painter, left_x, left_x + width, 656, "#E2E8F0", 1.0)
    terms = [
        "Wear this card visibly during duty hours.",
        "Non-transferable and remains school property.",
        "Report loss or damage immediately to the school office.",
    ]
    for index, term in enumerate(terms):
        top = 670 + index * 32
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(palette.mid))
        painter.drawEllipse(QPointF(left_x + 6, top + 8), 3, 3)
        _text(painter, QRectF(left_x + 18, top, width - 18, 24), term, 14.0,
              theme.TEXT_SECONDARY, QFont.Weight.Normal)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#F8FAFC"))
    painter.drawRect(QRectF(0, 806, 540, 54))
    _divider(painter, 0, 540, 806, "#E2E8F0", 1.0)
    _text(painter, QRectF(left_x, 818, 330, 16),
          f"ISSUED {branding.issue_date.upper()} · SESSION {branding.session}",
          9.0, theme.TEXT_SECONDARY, QFont.Weight.DemiBold, spacing=0.3)
    _text(painter, QRectF(310, 818, 194, 16), "RETURN IF FOUND", 9.0,
          palette.mid, QFont.Weight.Bold, Qt.AlignmentFlag.AlignRight,
          spacing=0.8)


# ---------------------------------------------------------------------------
# A4 sheet / PDF / printer export
# ---------------------------------------------------------------------------

def plan_staff_sheets(staff_members: List[Staff]) -> List[Tuple[List[Staff], bool, str]]:
    """Split staff cards into front/back A4 sheets (nine portrait cards each)."""
    ordered = sorted(
        staff_members,
        key=lambda s: (
            staff_palette(s.staff_type, s.designation).label,
            s.get_full_name().lower(),
        ),
    )
    sheets = []
    capacity = 9
    for start in range(0, len(ordered), capacity):
        chunk = ordered[start:start + capacity]
        sheets.append((chunk, False, "front"))
        sheets.append((chunk, False, "back"))
    return sheets


def _paint_staff_sheet(painter, device, staff_members, side, branding):
    layout = device.pageLayout()
    page_rect = layout.fullRect(QPageLayout.Unit.Millimeter)
    dpi_x = device.logicalDpiX()
    dpi_y = device.logicalDpiY()

    painter.save()
    painter.resetTransform()
    painter.setClipping(False)
    painter.fillRect(page_rect, QColor("#FFFFFF"))
    painter.scale(dpi_x / 25.4, dpi_y / 25.4)

    rects = _grid_rects(page_rect.width(), page_rect.height(), False,
                        len(staff_members))
    for staff, rect in zip(staff_members, rects):
        painter.save()
        painter.setClipRect(rect)
        painter.translate(rect.topLeft())
        painter.scale(0.1, 0.1)
        paint_staff_card(painter, staff, side, False, branding)
        painter.restore()

        painter.save()
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#94A3B8"), 0.2, Qt.DashLine))
        painter.drawRect(QRectF(rect.x() - 1.2, rect.y() - 1.2,
                                rect.width() + 2.4, rect.height() + 2.4))
        painter.restore()
    painter.restore()


def _render_staff_sheets(painter, device, staff_members, branding) -> int:
    sheets = plan_staff_sheets(staff_members)
    for index, (chunk, _landscape, side) in enumerate(sheets):
        if index:
            device.newPage()
        _paint_staff_sheet(painter, device, chunk, side, branding)
    return len(sheets)


def render_staff_cards_to_pdf(path: str, staff_members: List[Staff],
                              branding: CardBranding) -> int:
    writer = QPdfWriter(path)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageOrientation(QPageLayout.Orientation.Portrait)
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    writer.setResolution(PRINT_DPI)
    writer.setTitle("Faculty ID Cards")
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
        return _render_staff_sheets(painter, writer, staff_members, branding)
    finally:
        painter.end()


def render_staff_cards_to_printer(printer: QPrinter,
                                  staff_members: List[Staff],
                                  branding: CardBranding) -> int:
    painter = QPainter()
    if not painter.begin(printer):
        raise RuntimeError("Could not start the print job.")
    try:
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        return _render_staff_sheets(painter, printer, staff_members, branding)
    finally:
        painter.end()


def staff_page_count(staff_members: List[Staff]) -> int:
    return len(plan_staff_sheets(staff_members))

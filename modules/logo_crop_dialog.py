"""Image crop dialog for positioning the school logo before saving settings."""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget,
)

import core.theme as theme


class LogoCropCanvas(QWidget):
    """Draggable, zoomable square crop with a circular display guide."""

    def __init__(self, image: QPixmap, parent=None):
        super().__init__(parent)
        self.image = image
        self.zoom = 1.0
        self.offset = QPointF()
        self._drag_origin = None
        self.setFixedSize(320, 320)
        self.setCursor(Qt.OpenHandCursor)

    def _image_rect(self):
        width, height = self.width(), self.height()
        scale = max(width / self.image.width(), height / self.image.height()) * self.zoom
        draw_width = self.image.width() * scale
        draw_height = self.image.height() * scale
        left = (width - draw_width) / 2 + self.offset.x()
        top = (height - draw_height) / 2 + self.offset.y()
        return left, top, draw_width, draw_height

    def _clamp_offset(self):
        left, top, draw_width, draw_height = self._image_rect()
        width, height = self.width(), self.height()
        min_x, max_x = width - draw_width, 0
        min_y, max_y = height - draw_height, 0
        self.offset.setX(min(max(self.offset.x(), min_x - (width - draw_width) / 2),
                             max_x - (width - draw_width) / 2))
        self.offset.setY(min(max(self.offset.y(), min_y - (height - draw_height) / 2),
                             max_y - (height - draw_height) / 2))

    def set_zoom(self, value: int):
        self.zoom = max(1.0, value / 100)
        self._clamp_offset()
        self.update()

    def reset_crop(self):
        self.zoom = 1.0
        self.offset = QPointF()
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor("#0B1120"))

        left, top, width, height = self._image_rect()
        painter.drawPixmap(
            int(left), int(top), int(width), int(height), self.image
        )

        guide = self.rect().adjusted(4, 4, -4, -4)
        overlay = QPainterPath()
        overlay.setFillRule(Qt.OddEvenFill)
        overlay.addRect(self.rect())
        overlay.addEllipse(guide)
        painter.fillPath(overlay, QColor(0, 0, 0, 135))
        painter.setPen(QPen(QColor(theme.PRIMARY), 2))
        painter.drawEllipse(guide)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_origin = event.position()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_origin is not None:
            delta = event.position() - self._drag_origin
            self.offset += delta
            self._drag_origin = event.position()
            self._clamp_offset()
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_origin = None
            self.setCursor(Qt.OpenHandCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def cropped_pixmap(self, output_size: int = 512) -> QPixmap:
        left, top, width, height = self._image_rect()
        factor = output_size / self.width()
        output = QPixmap(output_size, output_size)
        output.fill(Qt.transparent)
        painter = QPainter(output)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(
            int(left * factor), int(top * factor),
            int(width * factor), int(height * factor), self.image,
        )
        painter.end()
        return output


class LogoCropDialog(QDialog):
    def __init__(self, image: QPixmap, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Crop School Logo")
        self.setModal(True)
        self.setMinimumWidth(390)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        title = QLabel("Position your logo")
        title.setFont(theme.font_h2())
        title.setStyleSheet(f"color: {theme.TEXT_PRIMARY};")
        layout.addWidget(title)

        instructions = QLabel("Drag to position. The circular guide shows how the logo will appear in Edura.")
        instructions.setWordWrap(True)
        instructions.setStyleSheet(f"color: {theme.TEXT_SECONDARY};")
        layout.addWidget(instructions)

        canvas_row = QHBoxLayout()
        canvas_row.addStretch()
        self.canvas = LogoCropCanvas(image, self)
        canvas_row.addWidget(self.canvas)
        canvas_row.addStretch()
        layout.addLayout(canvas_row)

        zoom_row = QHBoxLayout()
        zoom_row.addWidget(QLabel("Zoom"))
        self.zoom_slider = QSlider(Qt.Horizontal)
        self.zoom_slider.setRange(100, 300)
        self.zoom_slider.setValue(100)
        self.zoom_slider.valueChanged.connect(self.canvas.set_zoom)
        zoom_row.addWidget(self.zoom_slider, 1)
        self.zoom_value = QLabel("100%")
        self.zoom_slider.valueChanged.connect(
            lambda value: self.zoom_value.setText(f"{value}%")
        )
        zoom_row.addWidget(self.zoom_value)
        layout.addLayout(zoom_row)

        buttons = QHBoxLayout()
        reset = theme.create_outline_button("Reset Crop")
        reset.clicked.connect(self.reset_crop)
        buttons.addWidget(reset)
        buttons.addStretch()
        cancel = theme.create_outline_button("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        use_crop = theme.create_primary_button("Use Crop")
        use_crop.clicked.connect(self.accept)
        buttons.addWidget(use_crop)
        layout.addLayout(buttons)

    def reset_crop(self):
        self.zoom_slider.setValue(100)
        self.canvas.reset_crop()

    def cropped_pixmap(self) -> QPixmap:
        return self.canvas.cropped_pixmap()

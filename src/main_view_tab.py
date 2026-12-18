from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtGui import QCursor, QPainter, QPixmap, QColor, QPen, QFont
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QComboBox,
    QGridLayout,
    QApplication,
)

from src.status_manager import StatusManager
from src.main_view_tab_section.camera_widget import CameraWidget

from src.styles import (
    drag_preview_size,
    drag_preview_background,
    drag_preview_overlay,
    drag_preview_label_background,
    drag_preview_text_color,
    drag_preview_border_color,
    drag_preview_border_width,
    drag_preview_label_height,
    drag_preview_font_family,
    drag_preview_font_size,
)

class DragPreviewWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.camera = None

        self.setFixedSize(260, 160)
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )

    def set_camera(self, camera):
        self.camera = camera
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.SmoothPixmapTransform
        )

        painter.fillRect(
            self.rect(),
            QColor(25, 30, 38, 220),
        )

        if self.camera is None:
            return

        image = self.camera.video_frame.image

        if image is not None:
            pixmap = QPixmap.fromImage(image)

            pixmap = pixmap.scaled(
                self.width() - 8,
                self.height() - 8,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

            x = (self.width() - pixmap.width()) // 2
            y = (self.height() - pixmap.height()) // 2

            painter.drawPixmap(x, y, pixmap)

            # Oscurecimiento sutil para distinguir la vista flotante.
            painter.fillRect(
                self.rect(),
                QColor(10, 14, 20, 75),
            )

        channel = str(self.camera.current_channel)

        if channel == "Vacío":
            status = "DESCONECTADO"
        elif image is None:
            status = self.camera.status_label.text().strip()
            if not status:
                status = "CONECTANDO"
        else:
            status = f"CAM {channel}"

        # Etiqueta inferior.
        label_rect = self.rect().adjusted(
            0,
            self.height() - 30,
            0,
            0,
        )

        painter.fillRect(
            label_rect,
            QColor(15, 18, 24, 190),
        )

        painter.setPen(QColor(255, 255, 255))
        painter.setFont(QFont("Arial", 9, QFont.Weight.Bold))

        painter.drawText(
            label_rect,
            Qt.AlignmentFlag.AlignCenter,
            f"DRAGGING  |  {status}",
        )

        # Borde rojo del elemento arrastrado.
        painter.setPen(
            QPen(QColor(210, 65, 65), 3)
        )

        painter.drawRect(
            self.rect().adjusted(1, 1, -2, -2)
        )

class MainViewTab(QWidget):
    def __init__(self, config, user_id, profile_id, parent=None):
        super().__init__(parent)

        self.config = config
        self.user_id = user_id
        self.profile_id = profile_id
        self.status_manager = StatusManager()
        self.profile_status = self.status_manager.get_profile_status(
            self.user_id,
            self.profile_id,
        )
        self.cameras = []
        self.maximized_cam = None

        # Estado del Drag & Drop
        self.drag_source_camera = None
        self.drag_target_camera = None
        self.drag_preview = None
        self.drag_cursor_active = False

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(6, 6, 6, 6)

        # Grid selector
        self.top_bar = QHBoxLayout()

        self.grid_selector = QComboBox()
        self.grid_selector.setObjectName("grid_selector")
        self.grid_selector.addItems([
            "Grilla 1x1",
            "Grilla 2x2",
            "Grilla 3x3",
            "Grilla 4x4",
        ])

        initial_index = self.profile_status["last_grid_size"] - 1
        self.grid_selector.setCurrentIndex(
            max(0, min(initial_index, 3))
        )
        self.grid_selector.currentIndexChanged.connect(
            self.change_grid_size
        )

        self.top_bar.addWidget(self.grid_selector)
        self.top_bar.addStretch()
        self.main_layout.addLayout(self.top_bar)

        # Camera grid
        self.grid_layout = QGridLayout()
        self.grid_layout.setSpacing(2)
        self.main_layout.addLayout(self.grid_layout)

        self.build_grid(self.profile_status["last_grid_size"])

    def start_drag_preview(self, source_camera, global_pos):
        if self.maximized_cam is not None:
            return

        self.drag_source_camera = source_camera

        if self.drag_preview is None:
            self.drag_preview = DragPreviewWidget(self)

        self.drag_preview.set_camera(source_camera)
        self.drag_preview.show()
        self.drag_preview.raise_()

        if not self.drag_cursor_active:
            QApplication.setOverrideCursor(
                Qt.CursorShape.SizeAllCursor
            )
            self.drag_cursor_active = True

        self.move_drag_preview(global_pos)

    def move_drag_preview(self, global_pos):
        if self.drag_source_camera is None:
            return

        if self.drag_preview is None:
            return

        # Convertir la posición global del cursor a coordenadas
        # de MainViewTab.
        local_pos = self.mapFromGlobal(global_pos)

        # Desplazar ligeramente la vista para no tapar el cursor.
        x = local_pos.x() + 18
        y = local_pos.y() + 18

        max_x = max(0, self.width() - self.drag_preview.width())
        max_y = max(0, self.height() - self.drag_preview.height())

        x = max(0, min(x, max_x))
        y = max(0, min(y, max_y))

        self.drag_preview.move(QPoint(x, y))
        self.update_drag_target(global_pos)

    def update_drag_target(self, global_pos):
        new_target = None

        for camera in self.cameras:
            # No consideramos como destino la propia posición de origen.
            if camera is self.drag_source_camera:
                continue

            local_pos = camera.video_container.mapFromGlobal(
                global_pos
            )

            if camera.video_container.rect().contains(local_pos):
                new_target = camera
                break

        if new_target is self.drag_target_camera:
            return

        # Quitar el borde del destino anterior.
        if self.drag_target_camera is not None:
            self.drag_target_camera.set_drag_target(False)

        self.drag_target_camera = new_target

        # Activar el borde del nuevo destino.
        if self.drag_target_camera is not None:
            self.drag_target_camera.set_drag_target(True)

    def refresh_drag_preview(self):
        if self.drag_preview is not None:
            self.drag_preview.update()


    def cancel_drag_preview(self):
        # Guardar las cámaras involucradas antes de limpiar el estado.
        source_camera = self.drag_source_camera
        target_camera = self.drag_target_camera

        # Recuperar las posiciones originales.
        source_index = (
            source_camera.slot_index
            if source_camera is not None
            else None
        )

        target_index = (
            target_camera.slot_index
            if target_camera is not None
            else None
        )

        # Quitar el borde verde del destino.
        if target_camera is not None:
            target_camera.set_drag_target(False)

        # Limpiar el estado del arrastre.
        self.drag_target_camera = None
        self.drag_source_camera = None

        # Ocultar la representación flotante.
        if self.drag_preview is not None:
            self.drag_preview.hide()

        # Restaurar el cursor normal.
        if self.drag_cursor_active:
            QApplication.restoreOverrideCursor()
            self.drag_cursor_active = False

        # Ejecutar el intercambio únicamente si existe
        # un destino válido y es diferente del origen.
        if (
            source_index is not None
            and target_index is not None
            and source_index != target_index
        ):
            self.swap_camera_positions(
                source_index,
                target_index,
            )

    def save_current_mapping(self):
        current_size = self.grid_selector.currentText()
        size_num = 1

        if "2x2" in current_size:
            size_num = 2
        elif "3x3" in current_size:
            size_num = 3
        elif "4x4" in current_size:
            size_num = 4

        mapping = [cam.current_channel for cam in self.cameras]

        self.status_manager.save_grid_state(
            self.user_id,
            self.profile_id,
            size_num,
            mapping,
        )

    def swap_camera_positions(self, index_a, index_b):
        """
        Intercambia los elementos completos de dos posiciones.

        Los widgets conservan sus reproductores, temporizadores,
        estados y controles. Solamente cambia la posición que ocupan.
        """

        if self.maximized_cam is not None:
            return False

        total_slots = len(self.cameras)
        grid_size = int(total_slots ** 0.5)

        if (
            not isinstance(index_a, int)
            or not isinstance(index_b, int)
            or index_a < 0
            or index_b < 0
            or index_a >= total_slots
            or index_b >= total_slots
        ):
            return False

        if index_a == index_b:
            return False

        camera_a = self.cameras[index_a]
        camera_b = self.cameras[index_b]

        row_a, col_a = divmod(index_a, grid_size)
        row_b, col_b = divmod(index_b, grid_size)

        # Intercambiar los widgets dentro de la grilla.
        self.grid_layout.removeWidget(camera_a)
        self.grid_layout.removeWidget(camera_b)

        self.grid_layout.addWidget(camera_b, row_a, col_a)
        self.grid_layout.addWidget(camera_a, row_b, col_b)

        # Actualizar el orden lógico de las posiciones.
        self.cameras[index_a], self.cameras[index_b] = (
            camera_b,
            camera_a,
        )

        camera_a.slot_index = index_b
        camera_b.slot_index = index_a

        try:
            # Persistir el intercambio completo.
            self.save_current_mapping()

        except Exception:
            # Revertir la operación si falla la persistencia.
            self.grid_layout.removeWidget(camera_a)
            self.grid_layout.removeWidget(camera_b)

            self.grid_layout.addWidget(camera_a, row_a, col_a)
            self.grid_layout.addWidget(camera_b, row_b, col_b)

            self.cameras[index_a], self.cameras[index_b] = (
                camera_a,
                camera_b,
            )

            camera_a.slot_index = index_a
            camera_b.slot_index = index_b

            raise

        return True

    def build_grid(self, size):
        self.maximized_cam = None

        # Stop every stream before releasing any camera widget.
        for cam in self.cameras:
            if not cam.stop_stream():
                return False

        # All camera threads have ended; widgets can now be released.
        for cam in self.cameras:
            if not cam.close_and_release():
                return False

        self.cameras.clear()

        saved_mapping = self.status_manager.get_grid_mapping(
            self.user_id,
            self.profile_id,
            size,
        )

        total_slots = size * size

        for i in range(total_slots):
            if i < len(saved_mapping):
                initial_channel = saved_mapping[i]
            else:
                initial_channel = (
                    str(i + 1)
                    if (i + 1) <= self.config["TOTAL_CHANNELS"]
                    else "Vacío"
                )

            cam_widget = CameraWidget(
                i,
                initial_channel,
                self,
                self.config,
            )

            row = i // size
            col = i % size

            self.grid_layout.addWidget(cam_widget, row, col)
            self.cameras.append(cam_widget)

        self.save_current_mapping()
        return True

    def change_grid_size(self):
        text = self.grid_selector.currentText()
        selected_size = None

        if "1x1" in text:
            selected_size = 1
        elif "2x2" in text:
            selected_size = 2
        elif "3x3" in text:
            selected_size = 3
        elif "4x4" in text:
            selected_size = 4

        if selected_size is None:
            return

        if not self.build_grid(selected_size):
            current_size = int(len(self.cameras) ** 0.5)

            self.grid_selector.blockSignals(True)
            self.grid_selector.setCurrentIndex(current_size - 1)
            self.grid_selector.blockSignals(False)

    def handle_camera_double_click(self, clicked_cam):
        if self.maximized_cam is None:
            self.maximized_cam = clicked_cam
            self.grid_selector.setEnabled(False)

            for cam in self.cameras:
                if cam != clicked_cam:
                    cam.setVisible(False)

            clicked_cam.play_stream("1")

        else:
            for cam in self.cameras:
                cam.setVisible(True)

            self.maximized_cam.play_stream("2")
            self.maximized_cam = None
            self.grid_selector.setEnabled(True)

    def stop_all_streams(self):
        all_stopped = True

        for cam in self.cameras:
            if not cam.stop_stream():
                all_stopped = False

        return all_stopped

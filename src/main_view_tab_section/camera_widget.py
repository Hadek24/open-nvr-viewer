from PyQt6.QtCore import QTimer, Qt, QEvent
from PyQt6.QtGui import QCursor
from urllib.parse import quote 
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton, QComboBox, QLabel, QGraphicsDropShadowEffect
from src.main_view_tab_section.video_thread import FFmpegThread
from src.main_view_tab_section.video_frame import VideoFrame
from src.styles import drag_target_indicator_style

class HoverAwareComboBox(QComboBox):
    def __init__(self, owner, parent=None):
        super().__init__(parent)
        self.owner = owner

    def showPopup(self):
        self.owner.popup_open = True
        super().showPopup()

    def hidePopup(self):
        super().hidePopup()
        self.owner.popup_open = False
        if not self.owner.rect().contains(
            self.owner.mapFromGlobal(self.owner.cursor().pos())):
            self.owner.controls_widget.hide()

class CameraWidget(QWidget):
    def __init__(self, slot_index, initial_channel, parent_grid, config):
        super().__init__()
        self.slot_index = slot_index
        self.current_channel = initial_channel
        self.parent_grid = parent_grid
        self.config = config
        self.ffmpeg_thread = None
        self.is_muted = True
        self.popup_open = False
        # Estado del gesto de arrastre
        self.drag_hold_active = False
        self.drag_hold_timer = QTimer(self)
        self.drag_hold_timer.setSingleShot(True)
        self.drag_hold_timer.timeout.connect(
            self.activate_drag_hold
        )
        self.reconnect_attempts = 0
        self.connection_timer = QTimer(self)
        self.connection_timer.setSingleShot(True)
        self.connection_timer.timeout.connect(self.handle_connection_timeout)
        self.frame_timeout_timer = QTimer(self)
        self.frame_timeout_timer.setSingleShot(True)
        self.frame_timeout_timer.timeout.connect(self.handle_frame_timeout)
        # Temporizador para ocultar el estado Connected
        self.status_connected_timer = QTimer(self)
        self.status_connected_timer.setSingleShot(True)
        self.status_connected_timer.timeout.connect(self.hide_connected_status)
        self.reconnect_timer = QTimer(self)
        self.reconnect_timer.setSingleShot(True)
        self.reconnect_timer.timeout.connect(self.handle_auto_reconnect)
        self.init_ui()
        if self.current_channel != "Vacío":
            self.play_stream("2")

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.video_container = QWidget()
        self.video_container.setObjectName("video_container")
        self.video_frame = VideoFrame(self)
        self.video_frame.installEventFilter(self)
        self.status_label = QLabel("Disconnected", self.video_container)
        self.status_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # Indicador visual de posición de destino.
        self.drag_target_frame = QWidget(self.video_container)
        self.drag_target_frame.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )
        self.drag_target_frame.setStyleSheet(
            drag_target_indicator_style
        )
        self.drag_target_frame.hide()
        self.set_status("Disconnected", "red")
        video_layout = QGridLayout(self.video_container)
        video_layout.setContentsMargins(0, 0, 0, 0)
        video_layout.addWidget(self.video_frame, 0, 0)
        self.status_label.raise_()
        layout.addWidget(self.video_container)
        self.controls_widget = QWidget(self.video_container)
        self.controls_widget.setGeometry(0, 0, self.video_container.width(), 40)
        self.controls_widget.hide()
        controls_layout = QHBoxLayout(self.controls_widget)
        self.cam_selector = HoverAwareComboBox(self)
        self.cam_selector.addItem("Vacío")
        for ch in range(1, self.config["TOTAL_CHANNELS"] + 1):
            self.cam_selector.addItem(f"Cam {ch}", str(ch))
        if self.current_channel == "Vacío":
            self.cam_selector.setCurrentIndex(0)
        else:
            index = self.cam_selector.findData(self.current_channel)
            if index != -1:
                self.cam_selector.setCurrentIndex(index)
        self.cam_selector.currentIndexChanged.connect(self.handle_channel_changed)
        controls_layout.addWidget(self.cam_selector)
        self.audio_btn = QPushButton("🔇")
        self.audio_btn.setFixedWidth(40)
        self.audio_btn.setEnabled(False)
        self.audio_btn.setToolTip("Audio pendiente de implementación")
        controls_layout.addWidget(self.audio_btn)
        self.reconnect_btn = QPushButton("↻")
        self.reconnect_btn.setFixedWidth(40)
        self.reconnect_btn.setToolTip("Reconectar")
        self.reconnect_btn.clicked.connect(self.handle_reconnect)
        controls_layout.addWidget(self.reconnect_btn)
        controls_layout.addStretch()
        self.setLayout(layout)

    def set_status(self, text, color): #Permite centralizar la edicion grafica de los estados de las camaras
        self.status_label.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 20px;")
        self.status_label.setText(text)
        self.status_label.show()
        if not self.status_label.graphicsEffect(): #Agrega sombra a los estados
            shadow = QGraphicsDropShadowEffect(self.status_label)
            shadow.setBlurRadius(20)
            shadow.setOffset(0, 0)
            shadow.setColor(Qt.GlobalColor.white)
            self.status_label.setGraphicsEffect(shadow)

    def play_stream(self, stream_type):
        if self.current_channel == "Vacío":
            return

        # Do not start a new stream until the previous thread has ended.
        if not self.stop_stream():
            return

        self.set_status("Connecting...", "orange")
        stream_index = "0" if stream_type == "1" else "1"
        stream_padded = "01" if stream_type == "1" else "02"
        channel_code = f"{self.current_channel}0{stream_type}"
        template = self.config.get("RTSP_URL_TEMPLATE")

        if not template:
            self.set_status("RTSP Not Configured", "red")
            return

        # Encode credential components so reserved URL characters in a
        # username/password do not corrupt the RTSP URL structure.
        template_values = {
            "username": quote(str(self.config.get("NVR_USER", "")), safe=""),
            "password": quote(str(self.config.get("NVR_PASS", "")), safe=""),
            "ip": str(self.config.get("NVR_IP", "")),
            "port": str(self.config.get("NVR_PORT", "554")),
            "channel": str(self.current_channel),
            "stream": str(stream_type),
            "stream_index": stream_index,
            "stream_padded": stream_padded,
            "channel_code": channel_code,
        }

        try:
            url = template.format_map(template_values)
        except (KeyError, ValueError) as error:
            print(f"Error en plantilla RTSP: {error}")
            self.set_status("Invalid RTSP Template", "red")
            return

        if stream_type == "1":
            width, height = 2560, 1440
        else:
            width, height = 640, 360

        thread = FFmpegThread(url, width, height)
        thread.frame_ready.connect(self.handle_frame)
        thread.stream_ready.connect(self.handle_stream_ready)
        thread.stream_error.connect(self.handle_stream_error)

        self.ffmpeg_thread = thread
        thread.start()
        self.connection_timer.start(10000)

    def stop_stream(self):
        self.connection_timer.stop()
        self.frame_timeout_timer.stop()
        self.status_connected_timer.stop()
        self.reconnect_timer.stop()

        thread = self.ffmpeg_thread

        if thread is not None:
            thread.stop()

            # Wait for the worker to finish before releasing its reference.
            if not thread.wait(5000):
                self.set_status(
                    "Waiting for stream to stop...",
                    "orange",
                )
                return False

            if self.ffmpeg_thread is thread:
                self.ffmpeg_thread = None

        self.video_frame.image = None
        self.video_frame.update()

        return True

    def handle_frame(self, image):
        if self.sender() is not self.ffmpeg_thread:
            return
        self.reconnect_timer.stop()
        """
        #Test frames
        if not hasattr(self, "_debug_frame_count"):
            self._debug_frame_count = 0

        self._debug_frame_count += 1

        if self._debug_frame_count % 30 == 0:
            print(f"CAM {self.slot_index}: {self._debug_frame_count} frames")
        #Test frames
        """
        self.reconnect_attempts = 0
        self.video_frame.set_image(image)
        if self.parent_grid.drag_source_camera is self:
            self.parent_grid.refresh_drag_preview()
        if self.status_label.text() != "Connected":
            self.set_status("Connected", "#00FF00")
            self.status_connected_timer.start(5000)
        self.frame_timeout_timer.start(5000)

    def hide_connected_status(self):
        self.status_label.hide()

    def schedule_reconnect(self):
        self.reconnect_attempts += 1

        if self.reconnect_attempts <= 6:
            interval = 10000
        elif self.reconnect_attempts <= 16:
            interval = 60000
        else:
            interval = 600000

        self.reconnect_timer.start(interval)

    def handle_connection_timeout(self):
        self.set_status("No Signal", "red")

        if not self.stop_stream():
            return

        self.schedule_reconnect()

    def handle_frame_timeout(self):
        self.set_status("No Signal", "red")
        self.video_frame.image = None
        self.video_frame.update()
        self.schedule_reconnect()
    
    def handle_stream_ready(self):
        self.connection_timer.stop()
        self.set_status("Connected", "#00FF00")
        self.status_connected_timer.start(5000)

    def handle_stream_error(self):
        self.set_status("No Signal", "red")

    def handle_channel_changed(self):
        selected_data = self.cam_selector.currentData()
        new_channel = selected_data if selected_data else "Vacío"
        if new_channel != self.current_channel:
            self.current_channel = new_channel
            self.stop_stream()
            if self.current_channel != "Vacío":
                self.play_stream("2")
            else:
                self.set_status("Disconnected", "red")
            self.parent_grid.save_current_mapping()

    def toggle_audio(self):
        pass

    def handle_reconnect(self):
        if self.current_channel == "Vacío":
            return
        self.play_stream("2")

    def handle_auto_reconnect(self):
        if self.current_channel == "Vacío":
            return
        self.play_stream("2")

    def handle_double_click(self):
        if self.current_channel != "Vacío":
            self.parent_grid.handle_camera_double_click(self)

    def close_and_release(self):
        if not self.stop_stream():
            return False
        self.setParent(None)
        self.deleteLater()
        return True
    
    def enterEvent(self, event):
        self.controls_widget.show()
        super().enterEvent(event)

    def eventFilter(self, watched, event):
        if watched is self.video_frame:

            if event.type() == QEvent.Type.MouseButtonPress:
                if event.button() == Qt.MouseButton.LeftButton:

                    if (
                        len(self.parent_grid.cameras) > 1
                        and self.parent_grid.maximized_cam is None
                    ):
                        self.drag_hold_active = False
                        self.drag_hold_timer.start(2000)

            elif event.type() == QEvent.Type.MouseMove:
                if (
                    self.drag_hold_active
                    and event.buttons() & Qt.MouseButton.LeftButton
                ):
                    self.parent_grid.move_drag_preview(
                        event.globalPosition().toPoint()
                    )

            elif event.type() == QEvent.Type.MouseButtonRelease:
                if event.button() == Qt.MouseButton.LeftButton:
                    self.drag_hold_timer.stop()

                    if self.drag_hold_active:
                        self.drag_hold_active = False
                        self.parent_grid.cancel_drag_preview()

        return super().eventFilter(watched, event)

    def activate_drag_hold(self):
        self.drag_hold_active = True

        self.parent_grid.start_drag_preview(
            self,
            QCursor.pos(),
        )

    def set_drag_target(self, active):
        self.drag_target_frame.setGeometry(
            self.video_container.rect()
        )

        if active:
            self.drag_target_frame.show()
            self.drag_target_frame.raise_()
        else:
            self.drag_target_frame.hide()

    def leaveEvent(self, event):
        if not self.popup_open:
            self.controls_widget.hide()
        super().leaveEvent(event)

    def resizeEvent(self, event):
        self.controls_widget.setGeometry( 0,
        self.video_container.height() - 40,
        self.video_container.width(), 40)
        
        self.status_label.setGeometry(0, 0,
        self.video_container.width(),
        self.video_container.height())
        super().resizeEvent(event)

        self.drag_target_frame.setGeometry(
            self.video_container.rect()
        )

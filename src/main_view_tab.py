from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QComboBox,
    QGridLayout,
)

from src.status_manager import StatusManager
from src.main_view_tab_section.camera_widget import CameraWidget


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

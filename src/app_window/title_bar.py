from PyQt6.QtCore import Qt, QPoint, QSize
from PyQt6.QtGui import QPixmap, QIcon
from PyQt6.QtWidgets import QWidget, QGridLayout, QLabel, QHBoxLayout, QPushButton
from src.app_window.resource_utils import resource_path

class LogoutButton(QPushButton):
    def __init__(self, normal_icon, hover_icon, parent=None):
        super().__init__("Logout", parent)

        self.normal_icon = normal_icon
        self.hover_icon = hover_icon

        self.setIcon(self.normal_icon)
        self.setIconSize(QSize(16, 16))
        self.setStyleSheet("font-size: 13px;")

    def enterEvent(self, event):
        self.setIcon(self.hover_icon)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.setIcon(self.normal_icon)
        super().leaveEvent(event)

class TitleBar(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.parent_window = parent
        self.drag_position = QPoint()

        self.setFixedHeight(34)
        self.setObjectName("title_bar")

        layout = QGridLayout(self)
        layout.setContentsMargins(10, 0, 4, 0)
        layout.setHorizontalSpacing(4)

        # Columnas laterales con el mismo peso para centrar
        # el título respecto de toda la ventana.
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(2, 1)
        
        # Icono de barra de título
        self.title_icon = QLabel()
        self.title_icon.setPixmap(
        QPixmap(resource_path("resources/app_icon.png")).scaled(22, 22, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.title_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        layout.addWidget(self.title_icon, 0, 0, alignment=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.title_label = QLabel("Open NVR Viewer")
        self.title_label.setObjectName("title_label")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        layout.addWidget(self.title_label, 0, 1, alignment=Qt.AlignmentFlag.AlignCenter)

        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(4)

        self.logout_button = LogoutButton(
            QIcon(resource_path("resources/log-out.svg")),
            QIcon(resource_path("resources/log-out-hover.svg"))
        )

        self.minimize_button = QPushButton("−")
        self.maximize_button = QPushButton("□")
        self.close_button = QPushButton("×")

        self.minimize_button.setObjectName("title_button")
        self.maximize_button.setObjectName("title_button")
        self.close_button.setObjectName("close_button")
        self.logout_button.setObjectName("title_button")
        self.logout_button.setFixedSize(76, 28)
        self.logout_button.clicked.connect(self.parent_window.logout)

        self.minimize_button.clicked.connect(self.parent_window.showMinimized)
        self.maximize_button.clicked.connect(self.toggle_maximize)
        self.close_button.clicked.connect(self.parent_window.close)

        buttons_layout.addWidget(self.logout_button)

        for button in (
            self.minimize_button,
            self.maximize_button,
            self.close_button
        ):
            button.setFixedSize(32, 28)
            buttons_layout.addWidget(button)

        layout.addLayout(
            buttons_layout,
            0,
            2,
            alignment=Qt.AlignmentFlag.AlignRight
        )

    def toggle_maximize(self):
        if self.parent_window.isMaximized():
            self.parent_window.showNormal()
            self.maximize_button.setText("□")
        else:
            self.parent_window.showMaximized()
            self.maximize_button.setText("❐")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = (
                event.globalPosition().toPoint()
                - self.parent_window.frameGeometry().topLeft()
            )
            event.accept()

    def mouseMoveEvent(self, event):
        if (
            event.buttons() & Qt.MouseButton.LeftButton
            and not self.parent_window.isMaximized()
        ):
            self.parent_window.move(
                event.globalPosition().toPoint()
                - self.drag_position
            )
            event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_maximize()
            event.accept()

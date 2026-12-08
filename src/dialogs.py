
"""
dialogs.py

Shared ONV dialog components and helpers.
Provides a consistent title bar, message dialogs
and confirmation dialogs across the application.
"""

from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QDialog,
    QDialogButtonBox,
)

from src.styles import application_dialog_style

class DialogTitleBar(QWidget):
    """Custom title bar shared by ONV dialogs."""

    def __init__(self, dialog, title):
        super().__init__(dialog)

        self.dialog = dialog
        self.drag_position = QPoint()

        self.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )
        self.setObjectName("app_dialog_title_bar")
        self.setFixedHeight(34)

        layout = QGridLayout(self)
        layout.setContentsMargins(10, 0, 4, 0)
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(2, 1)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("app_dialog_title")
        self.title_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.title_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        layout.addWidget(
            self.title_label,
            0, 1,
            alignment=Qt.AlignmentFlag.AlignCenter
        )

        self.close_button = QPushButton("×")
        self.close_button.setObjectName(
            "app_dialog_close_button"
        )
        self.close_button.setFixedSize(32, 28)
        self.close_button.setAutoDefault(False)
        self.close_button.clicked.connect(dialog.reject)

        layout.addWidget(
            self.close_button,
            0, 2,
            alignment=Qt.AlignmentFlag.AlignRight
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = (
                event.globalPosition().toPoint()
                - self.dialog.frameGeometry().topLeft()
            )
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.dialog.move(
                event.globalPosition().toPoint()
                - self.drag_position
            )
            event.accept()


def _build_dialog(parent, title, message, standard_buttons):
    """Create a common ONV-styled dialog."""

    dialog = QDialog(parent)

    dialog.setWindowFlags(
        Qt.WindowType.Dialog
        | Qt.WindowType.FramelessWindowHint
    )

    dialog.setAttribute(
        Qt.WidgetAttribute.WA_StyledBackground, True
    )

    dialog.setWindowTitle(title)
    dialog.setMinimumWidth(350)
    dialog.setStyleSheet(application_dialog_style)

    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(1, 1, 1, 1)
    layout.setSpacing(0)

    layout.addWidget(DialogTitleBar(dialog, title))

    body = QWidget()
    body_layout = QVBoxLayout(body)
    body_layout.setContentsMargins(22, 20, 22, 18)
    body_layout.setSpacing(18)

    message_label = QLabel(message)
    message_label.setWordWrap(True)

    body_layout.addWidget(message_label)

    buttons = QDialogButtonBox(standard_buttons)

    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)

    body_layout.addWidget(buttons)
    layout.addWidget(body)

    return dialog, buttons


def show_message(parent, title, message):
    """Display an information or error dialog."""

    dialog, _ = _build_dialog(
        parent,
        title,
        message,
        QDialogButtonBox.StandardButton.Ok
    )

    dialog.exec()


def ask_yes_no(parent, title, message):
    """Display a Yes/No confirmation dialog."""

    dialog, buttons = _build_dialog(
        parent,
        title,
        message,
        QDialogButtonBox.StandardButton.Yes
        | QDialogButtonBox.StandardButton.No
    )

    buttons.button(
        QDialogButtonBox.StandardButton.No
    ).setDefault(True)

    return dialog.exec() == QDialog.DialogCode.Accepted


def ask_ok_cancel(parent, title, message):
    """Display an OK/Cancel confirmation dialog."""

    dialog, buttons = _build_dialog(
        parent,
        title,
        message,
        QDialogButtonBox.StandardButton.Ok
        | QDialogButtonBox.StandardButton.Cancel
    )

    buttons.button(
        QDialogButtonBox.StandardButton.Cancel
    ).setDefault(True)

    return dialog.exec() == QDialog.DialogCode.Accepted


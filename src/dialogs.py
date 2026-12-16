"""
dialogs.py

Shared ONV dialog components and helpers.
Provides a consistent title bar, message dialogs
and confirmation dialogs across the application.
"""

from PyQt6.QtCore import Qt, QPoint, QSize
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QStyle,
)

from src.styles import (
    application_dialog_style,
    local_user_field_style,
)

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

def _get_message_icon(dialog, message_type):
    """Return the Qt standard icon for a message category."""

    icon_types = {
        "info": QStyle.StandardPixmap.SP_MessageBoxInformation,
        "warning": QStyle.StandardPixmap.SP_MessageBoxWarning,
        "error": QStyle.StandardPixmap.SP_MessageBoxCritical,
        "question": QStyle.StandardPixmap.SP_MessageBoxQuestion,
    }

    standard_icon = icon_types.get(message_type)

    if standard_icon is None:
        return None

    return dialog.style().standardIcon(standard_icon)

def _remove_button_icons(button_box):
    """Keep standard dialog buttons text-only."""

    for button in button_box.buttons():
        button.setIcon(QIcon())

def _build_dialog(
    parent,
    title,
    message,
    standard_buttons,
    message_type=None
):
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

    message_layout = QHBoxLayout()
    message_layout.setContentsMargins(0, 0, 0, 0)
    message_layout.setSpacing(14)

    message_icon = _get_message_icon(dialog, message_type)

    if message_icon is not None:
        icon_label = QLabel()
        icon_label.setObjectName("app_dialog_icon")
        icon_label.setFixedSize(32, 32)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setPixmap(
            message_icon.pixmap(QSize(28, 28))
        )
        message_layout.addWidget(
            icon_label,
            alignment=Qt.AlignmentFlag.AlignTop
        )

    message_label = QLabel(message)
    message_label.setObjectName("app_dialog_message")
    message_label.setWordWrap(True)
    message_layout.addWidget(message_label, 1)

    body_layout.addLayout(message_layout)

    buttons = QDialogButtonBox(standard_buttons)
    _remove_button_icons(buttons)

    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)

    body_layout.addWidget(buttons)
    layout.addWidget(body)

    return dialog, buttons

def _show_message(parent, title, message, message_type):
    """Display a message using its semantic category."""

    dialog, _ = _build_dialog(
        parent,
        title,
        message,
        QDialogButtonBox.StandardButton.Ok,
        message_type
    )

    dialog.exec()

def show_info(parent, title, message):
    """Display an informational message."""
    _show_message(parent, title, message, "info")

def show_warning(parent, title, message):
    """Display a warning message."""
    _show_message(parent, title, message, "warning")

def show_error(parent, title, message):
    """Display an error message."""
    _show_message(parent, title, message, "error")


def show_message(parent, title, message):
    """Temporary compatibility helper; defaults to information."""
    show_info(parent, title, message)


def ask_yes_no(parent, title, message):
    """Display a Yes/No confirmation dialog."""

    dialog, buttons = _build_dialog(
        parent,
        title,
        message,
        QDialogButtonBox.StandardButton.Yes
        | QDialogButtonBox.StandardButton.No,
        "question"
    )

    buttons.button(
        QDialogButtonBox.StandardButton.No
    ).setDefault(True)

    return dialog.exec() == QDialog.DialogCode.Accepted

def ask_ok_cancel(
    parent,
    title,
    message,
    message_type=None
):
    """Display an OK/Cancel confirmation dialog."""

    dialog, buttons = _build_dialog(
        parent,
        title,
        message,
        QDialogButtonBox.StandardButton.Ok
        | QDialogButtonBox.StandardButton.Cancel,
        message_type
    )

    buttons.button(
        QDialogButtonBox.StandardButton.Cancel
    ).setDefault(True)

    return dialog.exec() == QDialog.DialogCode.Accepted

def ask_password(parent, title, message):
    """Display a password prompt using the shared ONV dialog style."""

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
    message_label.setObjectName("app_dialog_message")
    message_label.setWordWrap(True)
    body_layout.addWidget(message_label)

    password_input = QLineEdit()
    password_input.setEchoMode(QLineEdit.EchoMode.Password)
    password_input.setStyleSheet(local_user_field_style)
    body_layout.addWidget(password_input)

    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok
        | QDialogButtonBox.StandardButton.Cancel
    )
    _remove_button_icons(buttons)

    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)

    buttons.button(
        QDialogButtonBox.StandardButton.Cancel
    ).setDefault(True)

    body_layout.addWidget(buttons)
    layout.addWidget(body)

    accepted = dialog.exec() == QDialog.DialogCode.Accepted

    return password_input.text(), accepted

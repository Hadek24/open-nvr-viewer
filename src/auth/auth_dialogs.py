from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QWidget, QGridLayout, QCheckBox,
)

from src.app_window.resource_utils import resource_path
from src.styles import auth_dialog_style
from src.dialogs import show_warning
from src.auth.session_manager import save_persistent_session, SessionStoreError

class _AuthTitleBar(QWidget):
    """Frameless title bar shared by the authentication dialogs."""

    def __init__(self, parent, title):
        super().__init__(parent)
        self.dialog = parent
        self._drag_offset = QPoint()
        self.setObjectName("auth_title_bar")
        self.setFixedHeight(36)

        layout = QGridLayout(self)
        layout.setContentsMargins(10, 0, 5, 0)
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(2, 1)

        app_title = QLabel(title)
        app_title.setObjectName("auth_title_label")
        layout.addWidget(app_title, 0, 1, alignment=Qt.AlignmentFlag.AlignCenter)

        controls = QHBoxLayout()
        controls.setSpacing(3)
        minimize = QPushButton("−")
        minimize.setObjectName("auth_title_button")
        minimize.setFixedSize(30, 28)
        minimize.clicked.connect(parent.showMinimized)
        minimize.setAutoDefault(False) #test
        close = QPushButton("×")
        close.setObjectName("auth_close_button")
        close.setFixedSize(30, 28)
        close.clicked.connect(parent.reject)
        close.setAutoDefault(False) #test
        controls.addWidget(minimize)
        controls.addWidget(close)
        layout.addLayout(controls, 0, 2, alignment=Qt.AlignmentFlag.AlignRight)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.dialog.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.dialog.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()


class _AuthDialog(QDialog):
    def __init__(self, title, size):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setWindowTitle(title)
        self.resize(*size)
        self.setMinimumSize(*size)
        self.setModal(True)
        self.setStyleSheet(auth_dialog_style)

        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)
        self.title_bar = _AuthTitleBar(self, "Open NVR Viewer")
        root.addWidget(self.title_bar)

    def add_brand_panel(self, layout):
        panel = QWidget()
        panel.setObjectName("auth_brand_panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(22, 22, 22, 22)
        panel_layout.setSpacing(12)
        panel_layout.addStretch()

        logo = QLabel()
        logo.setObjectName("auth_logo")
        pixmap = QPixmap(resource_path("resources/login_icon.png"))
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaled(
                176, 176,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))
        else:
            logo.setText("ONV")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel_layout.addWidget(logo, alignment=Qt.AlignmentFlag.AlignCenter)

        brand = QLabel("Open NVR Viewer")
        brand.setObjectName("auth_brand_title")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel_layout.addWidget(brand)
        tagline = QLabel("Network Video Recorder")
        tagline.setObjectName("auth_brand_subtitle")
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel_layout.addWidget(tagline)
        panel_layout.addStretch()
        layout.addWidget(panel)


class InitialSuperadminDialog(_AuthDialog):
    """First-run/bootstrap dialog for the installation Superadmin."""

    def __init__(self, existing_users=False, parent=None):
        super().__init__("Open NVR Viewer - Initial Setup", (680, 430))
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.add_brand_panel(body)

        content = QWidget()
        content.setObjectName("auth_content_panel")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(34, 28, 34, 26)
        layout.setSpacing(15)

        title = QLabel("Initial administrator setup")
        title.setObjectName("auth_heading")
        layout.addWidget(title)

        if existing_users:
            message = (
                "This installation already contains local accounts, but no Superadmin. "
                "Create the Superadmin account now. Existing users and passwords will be preserved."
            )
        else:
            message = "Create the first local account. It will be the installation Superadmin."
        description = QLabel(message)
        description.setObjectName("auth_description")
        description.setWordWrap(True)
        layout.addWidget(description)

        form = QGridLayout()
        form.setVerticalSpacing(12)
        form.setHorizontalSpacing(12)

        self.username = QLineEdit()
        self.username.setPlaceholderText("Superadmin username")

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("At least 8 characters")

        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm.setPlaceholderText("Repeat password")

        username_label = QLabel("Username:")
        password_label = QLabel("Password:")
        confirm_label = QLabel("Confirm password:")

        for label in (username_label, password_label, confirm_label):
            label.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )

        form.addWidget(username_label, 0, 0, Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.username, 0, 1)

        form.addWidget(password_label, 1, 0, Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.password, 1, 1)

        form.addWidget(confirm_label, 2, 0, Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.confirm, 2, 1)

        layout.addLayout(form)
        layout.addStretch()

        buttons = QHBoxLayout()
        buttons.addStretch()
        self.cancel_button = QPushButton("Exit")
        self.cancel_button.setObjectName("auth_secondary_button")
        self.cancel_button.setAutoDefault(False)
        self.create_button = QPushButton("Create Superadmin")
        self.create_button.setObjectName("auth_primary_button")
        self.create_button.setDefault(True)
        self.create_button.clicked.connect(self._validate)
        self.cancel_button.clicked.connect(self.reject)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.create_button)
        layout.addLayout(buttons)

        body.addWidget(content, 1)
        self.layout().addLayout(body, 1)

    def _validate(self):
        username = self.username.text().strip()
        password = self.password.text()
        confirm = self.confirm.text()

        if not username:
            show_warning(
                self,
                "Invalid username",
                "Username is required.",
            )
            return

        if len(password) < 8:
            show_warning(
                self,
                "Invalid password",
                "Password must contain at least 8 characters.",
            )
            return

        if password != confirm:
            show_warning(
                self,
                "Password mismatch",
                "Passwords do not match.",
            )
            return

        self.accept()

    def get_credentials(self):
        return self.username.text().strip(), self.password.text()


class LoginDialog(_AuthDialog):
    """Local application login dialog."""

    def __init__(self, user_manager, parent=None):
        super().__init__("Open NVR Viewer - Login", (680, 410))
        self.user_manager = user_manager
        self.session_user = None
        self.remember_session = False

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.add_brand_panel(body)

        content = QWidget()
        content.setObjectName("auth_content_panel")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(36, 34, 36, 30)
        layout.setSpacing(18)

        title = QLabel("Sign in")
        title.setObjectName("auth_heading")
        layout.addWidget(title)
        description = QLabel("Enter your local account credentials to continue.")
        description.setObjectName("auth_description")
        description.setWordWrap(True)
        layout.addWidget(description)

        form = QGridLayout()
        form.setVerticalSpacing(16)
        form.setHorizontalSpacing(12)

        self.username = QLineEdit()
        self.username.setPlaceholderText("Username")

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Password")
        #self.password.returnPressed.connect(self._login) #Si el programa funciona sin problemas, eliminar en etapa de limpieza.

        username_label = QLabel("Username:")
        password_label = QLabel("Password:")

        username_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        password_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        form.addWidget(username_label, 0, 0, Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.username, 0, 1)
        form.addWidget(password_label, 1, 0, Qt.AlignmentFlag.AlignVCenter)
        form.addWidget(self.password, 1, 1)
        layout.addSpacing(8)
        layout.addLayout(form)

        self.remember_checkbox = QCheckBox("Mantener conectado")
        self.remember_checkbox.setObjectName("auth_remember_checkbox")
        layout.addWidget(self.remember_checkbox)

        self.error_label = QLabel("")
        self.error_label.setObjectName("auth_error_label")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        layout.addStretch()

        buttons = QHBoxLayout()
        buttons.addStretch()
        self.cancel_button = QPushButton("Exit")
        self.cancel_button.setObjectName("auth_secondary_button")
        self.login_button = QPushButton("Login")
        self.login_button.setObjectName("auth_primary_button")
        self.login_button.setDefault(True)
        self.login_button.clicked.connect(self._login)
        self.cancel_button.clicked.connect(self.reject)
        self.cancel_button.setAutoDefault(False) #test
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.login_button)
        layout.addLayout(buttons)

        body.addWidget(content, 1)
        self.layout().addLayout(body, 1)
        self.username.setFocus()

    def _login(self):
        try:
            session, status = self.user_manager.authenticate_with_status(
                self.username.text(),
                self.password.text()
            )

        except (OSError, ValueError) as error:
            self.error_label.setText(
                f"Could not validate local accounts: {error}"
            )
            return

        if status == "disabled":
            self.password.clear()
            self.error_label.setText(
                "This account has been disabled. Contact an administrator."
            )
            return

        if session is None:
            self.password.clear()
            self.error_label.setText(
                "Invalid username or password."
            )
            return

        if self.remember_checkbox.isChecked():
            try:
                marker = self.user_manager.get_persistent_session_marker(
                    session["id"]
                )
            except (OSError, ValueError) as error:
                self.error_label.setText(
                    f"Could not prepare persistent sign-in: {error}"
                )
                self.password.clear()
                return

            if marker is None:
                self.error_label.setText(
                    "The account changed during login. Please try again."
                )
                self.password.clear()
                return

            try:
                save_persistent_session(
                    marker["user_id"],
                    marker["credential_fingerprint"],
                )
                self.remember_session = True
            except SessionStoreError:
                self.remember_checkbox.setChecked(False)
                show_warning(
                    self,
                    "Persistent sign-in unavailable",
                    "Your login will continue, but ONV could not save the "
                    "persistent session in the operating-system credential "
                    "store. You will need to sign in again next time.",
                )

        self.session_user = session
        self.accept()

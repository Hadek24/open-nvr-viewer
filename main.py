import sys
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
from src.app_window.main_window import MainWindow
from src.app_window.resource_utils import resource_path
from src.auth.auth_dialogs import InitialSuperadminDialog, LoginDialog
from src.auth.user_manager import UserManager
from src.config import load_raw_config
from src.dialogs import show_error, show_warning
from src.auth.session_manager import (
    load_persistent_session,
    clear_persistent_session,
    SessionStoreError,
)

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(resource_path("resources/app_icon.png")))

    try:
        user_manager = UserManager()
        administration = user_manager.get_administration_state()
    except (OSError, ValueError) as error:
        show_error(
            None,
            "Local account storage error",
            f"Open NVR Viewer cannot read users.json:\n{error}\n\n"
            "No account data was changed.",
        )
        return 1

    if administration["status"] in ("first_run", "bootstrap_required"):
        existing_users = administration["status"] == "bootstrap_required"
        setup = InitialSuperadminDialog(existing_users=existing_users)
        if not setup.exec():
            return 0
        username, password = setup.get_credentials()
        try:
            user_manager.create_initial_superadmin(username, password)
        except (OSError, ValueError) as error:
            show_error(
                None,
                "Superadmin creation failed",
                str(error),
            )
            return 1

    elif administration["status"] == "recovery_required":
        show_error(
            None,
            "Account recovery required",
            "The local account database has an inconsistent Superadmin state. "
            "For safety, the application will not modify users.json automatically.",
        )
        return 1

    session_user = None
    persistent_session = False

    try:
        session_marker = load_persistent_session()
        if session_marker is not None:
            session_user, _session_status = user_manager.restore_persistent_session(
                session_marker
            )
            if session_user is None:
                # Disabled, deleted, or password-changed accounts must sign in again.
                clear_persistent_session()
            else:
                persistent_session = True
    except (OSError, ValueError) as error:
        show_error(
            None,
            "Local account storage error",
            f"Open NVR Viewer cannot validate the remembered account:\n{error}",
        )
        return 1
    except SessionStoreError as error:
        show_error(
            None,
            "Secure session storage unavailable",
            f"Open NVR Viewer cannot safely check the remembered session:\n{error}\n\n"
            "Unlock or repair the operating-system credential store, then try again.",
        )
        return 1

    if session_user is None:
        login = LoginDialog(user_manager)
        if not login.exec():
            return 0
        session_user = login.session_user
        persistent_session = login.remember_session

    raw_config = load_raw_config()
    has_profiles = (
        isinstance(raw_config, dict)
        and isinstance(raw_config.get("profiles"), dict)
        and bool(raw_config.get("profiles"))
    )
    if not has_profiles and session_user["role"] != "Superadmin":
        if persistent_session:
            clear_persistent_session()
            persistent_session = False

        login = LoginDialog(user_manager)
        if not login.exec():
            return 0

        session_user = login.session_user
        persistent_session = login.remember_session

        if session_user["role"] != "Superadmin":
            show_warning(
                None,
                "Configuration required",
                "The Superadmin must create the first NVR profile before "
                "Administrator or Viewer accounts can access the application.",
            )
            return 0

    window = MainWindow(session_user, persistent_session=persistent_session)
    window.show()
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())

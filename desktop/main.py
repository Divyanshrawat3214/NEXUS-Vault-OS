"""NEXUS Vault desktop application entry point."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QMessageBox, QVBoxLayout, QLabel, QPushButton

from nexus_core.auth import AuthManager, AuthenticationError
from nexus_core.database import Database, default_database_path
from nexus_core.hardware import ArduinoController, HardwareError
from nexus_core.vault_service import VaultService
from nexus_ui.main_window import MainWindow


class PasswordDialog(QDialog):
    def __init__(self, setup: bool = False):
        super().__init__()
        self.setup_mode = setup
        self.setWindowTitle("Set master password" if setup else "Unlock NEXUS")
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        heading = QLabel("Create your master password" if setup else "Enter master password")
        heading.setObjectName("dialogHeading")
        layout.addWidget(heading)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("At least 10 characters" if setup else "Master password")
        layout.addWidget(self.password)
        self.confirm = None
        if setup:
            self.confirm = QLineEdit()
            self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
            self.confirm.setPlaceholderText("Confirm master password")
            layout.addWidget(self.confirm)
        submit = QPushButton("Create vault password" if setup else "Unlock")
        submit.setObjectName("primaryButton")
        submit.clicked.connect(self.accept)
        layout.addWidget(submit)

    def values(self):
        return self.password.text(), self.confirm.text() if self.confirm else None


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("NEXUS Vault")
    app.setStyle("Fusion")
    app.setStyleSheet(
        """
        QWidget { background: #111116; color: #f1eff7; font-family: Segoe UI; font-size: 10pt; }
        QMainWindow, QDialog { background: #111116; }
        QLabel#dialogHeading { font-size: 18pt; font-weight: 600; padding: 8px 0 14px; }
        QLineEdit { background: #1d1c25; border: 1px solid #393643; border-radius: 8px; padding: 12px; }
        QLineEdit:focus { border: 1px solid #9b83e8; }
        QPushButton { background: #292632; border: 1px solid #403b4c; border-radius: 8px; padding: 10px 16px; }
        QPushButton:hover { background: #373143; }
        QPushButton#primaryButton { background: #8d75dc; color: #100d18; font-weight: 600; border: 0; }
        QPushButton#primaryButton:hover { background: #a18be9; }
        QListWidget { background: #191820; border: 1px solid #302d39; border-radius: 10px; padding: 8px; }
        QStatusBar { color: #aaa5b8; }
        """
    )

    database = Database(default_database_path())
    database.initialize()
    timeout_value = database.get_setting("session_timeout_seconds", "900")
    try:
        session_timeout = int(timeout_value)
    except (TypeError, ValueError):
        session_timeout = 900
    if not 60 <= session_timeout <= 3600:
        session_timeout = 900
    auth = AuthManager(database, session_timeout_seconds=session_timeout)

    if not auth.is_configured():
        setup = PasswordDialog(setup=True)
        if setup.exec() != QDialog.DialogCode.Accepted:
            return 0
        password, confirmation = setup.values()
        if password != confirmation:
            QMessageBox.warning(None, "Password mismatch", "The passwords do not match.")
            return 1
        try:
            auth.configure_master_password(password)
        except (ValueError, AuthenticationError) as exc:
            QMessageBox.warning(None, "Setup failed", str(exc))
            return 1
        database.log_event("security.password_configured", "Master password configured")

    login = PasswordDialog()
    if login.exec() != QDialog.DialogCode.Accepted:
        return 0
    try:
        session = auth.authenticate(login.values()[0])
    except AuthenticationError as exc:
        database.log_event("security.authentication_failed", "Master password authentication failed")
        QMessageBox.critical(None, "Unlock failed", str(exc))
        return 1
    database.log_event("security.authentication_succeeded", "Master password authentication succeeded")

    try:
        hardware = ArduinoController(port="COM11", baud=9600)
        hardware.verify_presence()
    except HardwareError as exc:
        database.log_event("security.device_verification_failed", "Arduino USB presence verification failed")
        auth.logout(session.token)
        QMessageBox.critical(
            None,
            "Hardware verification failed",
            f"{exc}\n\nNEXUS remains locked. Connect the configured Arduino UNO R3 and try again.",
        )
        return 2

    database.log_event("security.device_verified", "Arduino UNO R3 USB presence verified")
    storage_root = default_database_path().parent / "encrypted-files"
    vault_service = VaultService(database, storage_root)
    window = MainWindow(database, auth, session.token, vault_service)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

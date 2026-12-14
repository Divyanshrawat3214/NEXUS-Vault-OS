"""Minimal premium NEXUS dashboard built with PySide6 widgets."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
    QListWidget,
    QListWidgetItem,
)


class MainWindow(QMainWindow):
    def __init__(self, database, auth_manager, session_token: str):
        super().__init__()
        self.database = database
        self.auth_manager = auth_manager
        self.session_token = session_token
        self.setWindowTitle("NEXUS Vault")
        self.resize(1040, 700)
        self.setMinimumSize(760, 520)

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(34, 28, 34, 28)
        root_layout.setSpacing(18)

        top = QHBoxLayout()
        brand = QVBoxLayout()
        eyebrow = QLabel("PERSONAL SECURITY ENVIRONMENT")
        eyebrow.setStyleSheet("color: #a18be9; letter-spacing: 2px; font-size: 8pt;")
        title = QLabel("NEXUS <span style='color:#a18be9'>VAULT</span>")
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setStyleSheet("font-size: 25pt; font-weight: 700;")
        subtitle = QLabel("Your private workspace. Locally stored.")
        subtitle.setStyleSheet("color: #a7a2b2;")
        brand.addWidget(eyebrow)
        brand.addWidget(title)
        brand.addWidget(subtitle)
        top.addLayout(brand)
        top.addStretch()
        self.lock_button = QPushButton("Lock session")
        self.lock_button.clicked.connect(self.lock_session)
        top.addWidget(self.lock_button)
        root_layout.addLayout(top)

        status = QWidget()
        status.setStyleSheet(
            "background:#1a1922; border:1px solid #393444; border-radius:12px;"
        )
        status_layout = QHBoxLayout(status)
        status_layout.setContentsMargins(18, 14, 18, 14)
        status_label = QLabel("●  DEVICE VERIFIED")
        status_label.setStyleSheet("color:#a995f0; font-weight:600;")
        status_layout.addWidget(status_label)
        status_layout.addStretch()
        status_layout.addWidget(QLabel("Arduino UNO R3  ·  USB Presence  ·  COM11"))
        root_layout.addWidget(status)

        section = QHBoxLayout()
        heading = QLabel("Your vaults")
        heading.setStyleSheet("font-size:16pt; font-weight:600;")
        section.addWidget(heading)
        section.addStretch()
        create_button = QPushButton("+  New vault")
        create_button.setObjectName("primaryButton")
        create_button.clicked.connect(self.create_vault)
        section.addWidget(create_button)
        root_layout.addLayout(section)

        self.vault_list = QListWidget()
        self.vault_list.setSpacing(5)
        root_layout.addWidget(self.vault_list, 1)

        footer = QLabel(
            "FOUNDATION BUILD  ·  Local SQLite metadata  ·  AES-GCM cryptography core"
        )
        footer.setStyleSheet("color:#777283; font-size:8pt; letter-spacing:1px;")
        root_layout.addWidget(footer)
        self.setCentralWidget(root)
        self.refresh_vaults()
        self.session_timer = QTimer(self)
        self.session_timer.setInterval(1000)
        self.session_timer.timeout.connect(self.check_session)
        self.session_timer.start()
        self.statusBar().showMessage("Session unlocked · automatic timeout enabled")

    def refresh_vaults(self):
        self.vault_list.clear()
        for vault in self.database.list_vaults():
            item = QListWidgetItem(f"  ◈   {vault['name']}     ·     Created {vault['created_at']}")
            item.setSizeHint(item.sizeHint())
            self.vault_list.addItem(item)
        if self.vault_list.count() == 0:
            self.vault_list.addItem("  No vaults yet — create one to get started.")

    def create_vault(self):
        name, accepted = QInputDialog.getText(self, "Create vault", "Vault name:")
        if not accepted:
            return
        try:
            self.database.create_vault(name)
            self.database.log_event("vault.created", "A vault was created")
            self.refresh_vaults()
        except Exception as exc:
            QMessageBox.warning(self, "Could not create vault", str(exc))

    def check_session(self):
        if not self.auth_manager.is_session_valid(self.session_token):
            self.session_timer.stop()
            self.statusBar().showMessage("Session expired · vault locked")
            self.close()

    def lock_session(self):
        self.auth_manager.logout(self.session_token)
        self.close()

    def closeEvent(self, event):
        self.auth_manager.logout(self.session_token)
        event.accept()

"""NEXUS dashboard and encrypted file-vault controls."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFileDialog, QInputDialog, QLabel, QMainWindow, QMessageBox, QPushButton,
    QVBoxLayout, QHBoxLayout, QWidget, QListWidget, QListWidgetItem,
)

from nexus_core.vault_service import VaultService


class MainWindow(QMainWindow):
    def __init__(self, database, auth_manager, session_token: str, vault_service: VaultService):
        super().__init__()
        self.database = database
        self.auth_manager = auth_manager
        self.session_token = session_token
        self.vault_service = vault_service
        self.selected_vault_id = None
        self.setWindowTitle("NEXUS Vault")
        self.resize(1080, 760)
        self.setMinimumSize(780, 560)

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(34, 28, 34, 28)
        root_layout.setSpacing(16)

        top = QHBoxLayout()
        brand = QVBoxLayout()
        eyebrow = QLabel("PERSONAL SECURITY ENVIRONMENT")
        eyebrow.setStyleSheet("color:#a18be9; letter-spacing:2px; font-size:8pt;")
        title = QLabel("NEXUS <span style='color:#a18be9'>VAULT</span>")
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setStyleSheet("font-size:25pt; font-weight:700;")
        subtitle = QLabel("Encrypted files. Local-first storage.")
        subtitle.setStyleSheet("color:#a7a2b2;")
        brand.addWidget(eyebrow)
        brand.addWidget(title)
        brand.addWidget(subtitle)
        top.addLayout(brand)
        top.addStretch()
        self.lock_button = QPushButton("Lock session")
        self.lock_button.clicked.connect(self.lock_session)
        top.addWidget(self.lock_button)
        root_layout.addLayout(top)

        status = QLabel("●  DEVICE VERIFIED     Arduino UNO R3  ·  USB Presence  ·  COM11")
        status.setStyleSheet(
            "background:#1a1922; border:1px solid #393444; border-radius:10px;"
            "padding:14px; color:#b5a3f4;"
        )
        root_layout.addWidget(status)

        columns = QHBoxLayout()
        left = QVBoxLayout()
        vault_heading = QLabel("Your vaults")
        vault_heading.setStyleSheet("font-size:16pt; font-weight:600;")
        left.addWidget(vault_heading)
        self.vault_list = QListWidget()
        self.vault_list.setMinimumWidth(250)
        self.vault_list.currentItemChanged.connect(self.on_vault_selected)
        left.addWidget(self.vault_list, 1)
        create_button = QPushButton("+  New vault")
        create_button.setObjectName("primaryButton")
        create_button.clicked.connect(self.create_vault)
        left.addWidget(create_button)
        columns.addLayout(left, 1)

        right = QVBoxLayout()
        file_header = QHBoxLayout()
        files_heading = QLabel("Encrypted files")
        files_heading.setStyleSheet("font-size:16pt; font-weight:600;")
        file_header.addWidget(files_heading)
        file_header.addStretch()
        self.import_button = QPushButton("Import file")
        self.import_button.setObjectName("primaryButton")
        self.import_button.clicked.connect(self.import_file)
        file_header.addWidget(self.import_button)
        right.addLayout(file_header)
        self.file_list = QListWidget()
        self.file_list.setSpacing(4)
        right.addWidget(self.file_list, 1)
        actions = QHBoxLayout()
        export_button = QPushButton("Export selected")
        export_button.clicked.connect(self.export_file)
        delete_button = QPushButton("Delete encrypted copy")
        delete_button.clicked.connect(self.delete_file)
        actions.addWidget(export_button)
        actions.addWidget(delete_button)
        right.addLayout(actions)
        columns.addLayout(right, 2)
        root_layout.addLayout(columns, 1)

        footer = QLabel("AES-256-GCM  ·  Scrypt key derivation  ·  Local encrypted storage")
        footer.setStyleSheet("color:#777283; font-size:8pt; letter-spacing:1px;")
        root_layout.addWidget(footer)
        self.setCentralWidget(root)
        self.refresh_vaults()

        self.session_timer = QTimer(self)
        self.session_timer.setInterval(1000)
        self.session_timer.timeout.connect(self.check_session)
        self.session_timer.start()
        self.statusBar().showMessage("Unlocked · master password is requested for file operations")

    def refresh_vaults(self):
        self.vault_list.clear()
        for vault in self.database.list_vaults():
            item = QListWidgetItem(f"◈  {vault['name']}")
            item.setData(Qt.ItemDataRole.UserRole, vault["id"])
            self.vault_list.addItem(item)
        if self.vault_list.count():
            self.vault_list.setCurrentRow(0)
        else:
            self.selected_vault_id = None
            self.file_list.clear()
            self.file_list.addItem("Create a vault to start adding encrypted files.")

    def on_vault_selected(self, current, previous):
        self.selected_vault_id = (
            current.data(Qt.ItemDataRole.UserRole) if current else None
        )
        self.refresh_files()

    def refresh_files(self, password=None):
        self.file_list.clear()
        if self.selected_vault_id is None:
            self.file_list.addItem("Select a vault.")
            return
        if password is None:
            self.file_list.addItem("Unlock file names when you import or export.")
            return
        try:
            records = self.vault_service.list_files(self.selected_vault_id, password)
            if not records:
                self.file_list.addItem("No encrypted files in this vault.")
            for record in records:
                item = QListWidgetItem(
                    f"{record['name']}   ·   {record['size']:,} bytes"
                )
                item.setData(Qt.ItemDataRole.UserRole, record["id"])
                self.file_list.addItem(item)
        except Exception as exc:
            QMessageBox.warning(self, "Could not read vault", str(exc))

    def ask_password(self):
        password, accepted = QInputDialog.getText(
            self, "Verify master password", "Master password:",
            QInputDialog.EchoMode.Password,
        )
        return password if accepted else None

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

    def import_file(self):
        if self.selected_vault_id is None:
            QMessageBox.information(self, "Select a vault", "Create or select a vault first.")
            return
        source, _ = QFileDialog.getOpenFileName(self, "Choose a file to encrypt")
        if not source:
            return
        password = self.ask_password()
        if password is None:
            return
        try:
            self.vault_service.import_file(self.selected_vault_id, source, password)
            self.refresh_files(password)
            QMessageBox.information(self, "Import complete", "File encrypted and added to this vault.")
        except Exception as exc:
            QMessageBox.critical(self, "Import failed", str(exc))

    def selected_record_id(self):
        item = self.file_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def export_file(self):
        record_id = self.selected_record_id()
        if record_id is None:
            QMessageBox.information(self, "Select a file", "Choose an encrypted file first.")
            return
        password = self.ask_password()
        if password is None:
            return
        destination_dir = QFileDialog.getExistingDirectory(self, "Choose export folder")
        if not destination_dir:
            return
        try:
            output = self.vault_service.export_with_original_name(
                record_id, destination_dir, password
            )
            QMessageBox.information(self, "Export complete", f"Decrypted file saved to:\n{output}")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

    def delete_file(self):
        record_id = self.selected_record_id()
        if record_id is None:
            QMessageBox.information(self, "Select a file", "Choose an encrypted file first.")
            return
        answer = QMessageBox.question(
            self, "Delete encrypted copy",
            "Remove this encrypted copy and its vault record? This does not securely erase SSD remnants.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.vault_service.delete_file(record_id)
            self.refresh_files()
        except Exception as exc:
            QMessageBox.critical(self, "Delete failed", str(exc))

    def check_session(self):
        if not self.auth_manager.is_session_valid(self.session_token):
            self.session_timer.stop()
            QMessageBox.information(self, "Session expired", "NEXUS has locked this session.")
            self.close()

    def lock_session(self):
        self.auth_manager.logout(self.session_token)
        self.close()

    def closeEvent(self, event):
        self.auth_manager.logout(self.session_token)
        event.accept()

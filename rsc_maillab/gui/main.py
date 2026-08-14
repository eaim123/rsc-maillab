from __future__ import annotations

import html
import re
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal, Slot, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QInputDialog,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QScrollArea,
    QTabWidget,
    QTextBrowser,
    QListWidget,
    QVBoxLayout,
    QWidget,
)

from rsc_maillab.core.email_validator import (
    validate_recipient,
)

from rsc_maillab.core.gmail_sender import (
    send_html_email,
    send_plain_email,
)


EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


def load_recipients(
    path: Path,
) -> tuple[list[str], list[str]]:

    valid: list[str] = []
    invalid: list[str] = []
    seen: set[str] = set()

    text = path.read_text(
        encoding="utf-8",
        errors="replace",
    )

    for raw_line in text.splitlines():
        address = raw_line.strip()

        if not address:
            continue

        normalized = address.lower()

        if not EMAIL_RE.fullmatch(
            address
        ):
            invalid.append(
                address
            )
            continue

        if normalized in seen:
            continue

        seen.add(
            normalized
        )

        valid.append(
            address
        )

    return valid, invalid


class SendWorker(QObject):
    progress = Signal(dict)
    finished = Signal(dict)

    def __init__(
        self,
        gmail: str,
        password: str,
        recipients: list[str],
        subject: str,
        body: str,
        message_type: str,
        sender_name: str,
        attachments: list[Path],
    ):
        super().__init__()

        self.gmail = gmail
        self.password = password
        self.recipients = recipients
        self.subject = subject
        self.body = body
        self.message_type = message_type
        self.sender_name = sender_name
        self.attachments = attachments

    @Slot()
    def run(self):
        sent = 0
        failed = 0
        failures: list[dict] = []

        total = len(
            self.recipients
        )

        for index, recipient in enumerate(
            self.recipients,
            start=1,
        ):
            try:
                if self.message_type == "html":
                    send_html_email(
                        gmail_address=self.gmail,
                        app_password=self.password,
                        recipient=recipient,
                        subject=self.subject,
                        html_body=self.body,
                        sender_name=self.sender_name,
                        attachments=self.attachments,
                    )

                else:
                    send_plain_email(
                        gmail_address=self.gmail,
                        app_password=self.password,
                        recipient=recipient,
                        subject=self.subject,
                        body=self.body,
                        sender_name=self.sender_name,
                        attachments=self.attachments,
                    )

                sent += 1
                status = "accepted"

            except Exception as exc:
                failed += 1
                status = "error"

                failures.append(
                    {
                        "recipient": recipient,
                        "error": str(exc),
                    }
                )

            self.progress.emit(
                {
                    "current": index,
                    "total": total,
                    "recipient": recipient,
                    "status": status,
                    "sent": sent,
                    "failed": failed,
                }
            )

            if total > 1:
                time.sleep(
                    0.20
                )

        self.finished.emit(
            {
                "total": total,
                "sent": sent,
                "failed": failed,
                "failures": failures,
            }
        )


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.send_thread: QThread | None = None
        self.send_worker: SendWorker | None = None

        self.recipient_list_path: Path | None = None
        self.loaded_recipients: list[str] = []

        self.validated_recipients: list[str] = []
        self.validation_results: list[dict] = []

        self.attachments: list[Path] = []

        self.templates_dir = (
            Path(__file__).resolve().parent.parent
            / "templates"
        )

        self.templates_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.current_template_path: Path | None = None

        self.setWindowTitle(
            "RSC MailLab"
        )

        self.logo_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "rsc-maillab.png"
        )

        if self.logo_path.is_file():
            self.setWindowIcon(
                QIcon(
                    str(self.logo_path)
                )
            )

        self.resize(
            980,
            860,
        )

        self.build_ui()

    def build_ui(self):
        scroll = QScrollArea()

        scroll.setWidgetResizable(
            True
        )

        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarAlwaysOff
        )

        scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarAsNeeded
        )

        self.setCentralWidget(
            scroll
        )

        central = QWidget()

        scroll.setWidget(
            central
        )

        root = QVBoxLayout(
            central
        )

        root.setContentsMargins(
            24,
            24,
            24,
            36,
        )

        root.setSpacing(
            14
        )

        title = QLabel(
            "RSC MailLab"
        )

        title.setStyleSheet(
            "font-size: 28px; "
            "font-weight: bold;"
        )

        subtitle = QLabel(
            "Laboratorio educativo de envío de "
            "correo mediante Gmail SMTP"
        )

        root.addWidget(
            title
        )

        root.addWidget(
            subtitle
        )

        form = QFormLayout()

        self.gmail_edit = QLineEdit()

        self.gmail_edit.setPlaceholderText(
            "usuario@gmail.com"
        )

        form.addRow(
            "Cuenta Gmail:",
            self.gmail_edit,
        )

        self.sender_name_edit = QLineEdit()

        self.sender_name_edit.setPlaceholderText(
            "Ejemplo: RSC MailLab"
        )

        form.addRow(
            "Nombre visible:",
            self.sender_name_edit,
        )

        self.password_edit = QLineEdit()

        self.password_edit.setEchoMode(
            QLineEdit.Password
        )

        self.password_edit.setPlaceholderText(
            "App Password de Google"
        )

        form.addRow(
            "App Password:",
            self.password_edit,
        )

        root.addLayout(
            form
        )

        root.addWidget(
            QLabel(
                "Destinatarios"
            )
        )

        recipient_mode_row = QHBoxLayout()

        self.single_radio = QRadioButton(
            "Un correo"
        )

        self.list_radio = QRadioButton(
            "Lista .txt"
        )

        self.single_radio.setChecked(
            True
        )

        self.recipient_mode_group = QButtonGroup(
            self
        )

        self.recipient_mode_group.addButton(
            self.single_radio
        )

        self.recipient_mode_group.addButton(
            self.list_radio
        )

        recipient_mode_row.addWidget(
            self.single_radio
        )

        recipient_mode_row.addWidget(
            self.list_radio
        )

        recipient_mode_row.addStretch()

        root.addLayout(
            recipient_mode_row
        )

        self.recipient_edit = QLineEdit()

        self.recipient_edit.setPlaceholderText(
            "destinatario@ejemplo.com"
        )

        root.addWidget(
            self.recipient_edit
        )

        list_row = QHBoxLayout()

        self.list_edit = QLineEdit()

        self.list_edit.setReadOnly(
            True
        )

        self.list_edit.setPlaceholderText(
            "Seleccione una lista .txt..."
        )

        self.list_button = QPushButton(
            "Seleccionar lista"
        )

        self.list_button.clicked.connect(
            self.select_recipient_list
        )

        list_row.addWidget(
            self.list_edit,
            1,
        )

        list_row.addWidget(
            self.list_button
        )

        root.addLayout(
            list_row
        )

        self.list_info_label = QLabel(
            "Correos cargados: 0"
        )

        root.addWidget(
            self.list_info_label
        )

        validation_row = QHBoxLayout()

        self.validate_button = QPushButton(
            "Validar destinatarios"
        )

        self.validate_button.clicked.connect(
            self.validate_recipients
        )

        validation_row.addWidget(
            self.validate_button
        )

        validation_row.addStretch()

        root.addLayout(
            validation_row
        )

        self.recipient_table = QTableWidget()

        self.recipient_table.setColumnCount(
            2
        )

        self.recipient_table.setHorizontalHeaderLabels(
            [
                "Correo",
                "Validación",
            ]
        )

        self.recipient_table.setEditTriggers(
            QAbstractItemView.NoEditTriggers
        )

        self.recipient_table.setSelectionBehavior(
            QAbstractItemView.SelectRows
        )

        self.recipient_table.setAlternatingRowColors(
            True
        )

        self.recipient_table.verticalHeader().setVisible(
            False
        )

        header = (
            self.recipient_table
            .horizontalHeader()
        )

        header.setSectionResizeMode(
            0,
            QHeaderView.Stretch,
        )

        header.setSectionResizeMode(
            1,
            QHeaderView.ResizeToContents,
        )

        self.recipient_table.setMinimumHeight(
            190
        )

        root.addWidget(
            self.recipient_table
        )

        self.validation_summary = QLabel(
            "Sin validar"
        )

        root.addWidget(
            self.validation_summary
        )

        self.single_radio.toggled.connect(
            self.update_recipient_mode
        )

        self.list_radio.toggled.connect(
            self.update_recipient_mode
        )

        self.update_recipient_mode()

        message_form = QFormLayout()

        self.subject_edit = QLineEdit()

        self.subject_edit.setPlaceholderText(
            "Asunto del correo"
        )

        message_form.addRow(
            "Asunto:",
            self.subject_edit,
        )

        self.type_combo = QComboBox()

        self.type_combo.addItem(
            "Texto plano",
            "plain",
        )

        self.type_combo.addItem(
            "HTML",
            "html",
        )

        message_form.addRow(
            "Formato:",
            self.type_combo,
        )

        root.addLayout(
            message_form
        )

        #
        # PLANTILLAS HTML
        #
        root.addWidget(
            QLabel(
                "Plantillas HTML"
            )
        )

        template_row = QHBoxLayout()

        self.template_combo = QComboBox()

        self.template_combo.setMinimumWidth(
            260
        )

        self.template_load_button = QPushButton(
            "Cargar"
        )

        self.template_save_button = QPushButton(
            "Guardar como..."
        )

        self.template_update_button = QPushButton(
            "Actualizar"
        )

        self.template_delete_button = QPushButton(
            "Eliminar"
        )

        self.template_load_button.clicked.connect(
            self.load_template
        )

        self.template_save_button.clicked.connect(
            self.save_template_as
        )

        self.template_update_button.clicked.connect(
            self.update_template
        )

        self.template_delete_button.clicked.connect(
            self.delete_template
        )

        template_row.addWidget(
            self.template_combo,
            1,
        )

        template_row.addWidget(
            self.template_load_button
        )

        template_row.addWidget(
            self.template_save_button
        )

        template_row.addWidget(
            self.template_update_button
        )

        template_row.addWidget(
            self.template_delete_button
        )

        root.addLayout(
            template_row
        )

        self.template_status_label = QLabel(
            "Sin plantilla cargada"
        )

        root.addWidget(
            self.template_status_label
        )

        self.refresh_templates()

        root.addWidget(
            QLabel(
                "Contenido del mensaje"
            )
        )

        self.message_tabs = QTabWidget()

        self.body_edit = QPlainTextEdit()

        self.body_edit.setPlaceholderText(
            "Escriba o pegue aquí el correo.\n\n"
            "Enter agrega una nueva línea.\n"
            "El mensaje solo se envía al pulsar Enviar."
        )

        self.html_preview = QTextBrowser()

        self.html_preview.setOpenExternalLinks(
            False
        )

        self.message_tabs.addTab(
            self.body_edit,
            "Editor"
        )

        self.message_tabs.addTab(
            self.html_preview,
            "Vista previa HTML"
        )

        root.addWidget(
            self.message_tabs,
            1,
        )

        self.body_edit.textChanged.connect(
            self.update_html_preview
        )

        self.type_combo.currentIndexChanged.connect(
            self.update_html_preview
        )

        self.message_tabs.currentChanged.connect(
            self.update_html_preview
        )

        #
        # ADJUNTOS
        #
        root.addWidget(
            QLabel(
                "Archivos adjuntos"
            )
        )

        attachment_row = QHBoxLayout()

        self.attachment_button = QPushButton(
            "Agregar adjunto"
        )

        self.attachment_button.clicked.connect(
            self.add_attachment
        )

        self.remove_attachment_button = QPushButton(
            "Quitar seleccionado"
        )

        self.remove_attachment_button.clicked.connect(
            self.remove_attachment
        )

        attachment_row.addWidget(
            self.attachment_button
        )

        attachment_row.addWidget(
            self.remove_attachment_button
        )

        attachment_row.addStretch()

        root.addLayout(
            attachment_row
        )

        self.attachment_list = QListWidget()

        self.attachment_list.setMaximumHeight(
            110
        )

        root.addWidget(
            self.attachment_list
        )

        self.progress_bar = QProgressBar()

        self.progress_bar.setRange(
            0,
            100
        )

        self.progress_bar.setValue(
            0
        )

        root.addWidget(
            self.progress_bar
        )

        self.progress_label = QLabel(
            "Listo"
        )

        root.addWidget(
            self.progress_label
        )

        buttons = QHBoxLayout()

        self.clear_button = QPushButton(
            "Limpiar"
        )

        self.clear_button.clicked.connect(
            self.clear_message
        )

        self.send_button = QPushButton(
            "Enviar"
        )

        self.send_button.setStyleSheet(
            "font-weight: bold; "
            "padding: 8px 20px;"
        )

        self.send_button.clicked.connect(
            self.send_message
        )

        buttons.addStretch()

        buttons.addWidget(
            self.clear_button
        )

        buttons.addWidget(
            self.send_button
        )

        root.addLayout(
            buttons
        )

        #
        # FOOTER
        #
        footer = QLabel(
            "RSC MailLab\n"
            "Desarrollado por Eddy Infante M\n"
            "© 2026 RSC • Routing • Switching • Cyber\n"
            "Herramienta educativa para entornos controlados y autorizados."
        )

        footer.setAlignment(
            Qt.AlignCenter
        )

        footer.setWordWrap(
            True
        )

        footer.setStyleSheet(
            "margin-top: 28px; "
            "padding: 18px; "
            "color: #93a9bb; "
            "border-top: 1px solid rgba(67, 186, 255, 0.20); "
            "font-size: 12px;"
        )

        root.addWidget(
            footer
        )

    def update_recipient_mode(self):
        single = (
            self.single_radio
            .isChecked()
        )

        self.recipient_edit.setEnabled(
            single
        )

        self.list_edit.setEnabled(
            not single
        )

        self.list_button.setEnabled(
            not single
        )

        self.list_info_label.setEnabled(
            not single
        )

        self.validated_recipients = []
        self.validation_results = []

        self.recipient_table.setRowCount(
            0
        )

        self.validation_summary.setText(
            "Sin validar"
        )

    def select_recipient_list(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar lista de correos",
            str(Path.home()),
            "Archivos de texto (*.txt);;"
            "Todos los archivos (*)",
        )

        if not filename:
            return

        path = Path(
            filename
        )

        try:
            valid, invalid = load_recipients(
                path
            )

        except Exception as exc:
            QMessageBox.critical(
                self,
                "Error",
                f"No se pudo leer la lista:\n{exc}",
            )
            return

        self.recipient_list_path = path
        self.loaded_recipients = valid

        self.validated_recipients = []
        self.validation_results = []

        self.list_edit.setText(
            str(path)
        )

        text = (
            f"Correos cargados: {len(valid)}"
        )

        if invalid:
            text += (
                f" | Formato inválido: {len(invalid)}"
            )

        self.list_info_label.setText(
            text
        )

        self.recipient_table.setRowCount(
            0
        )

        self.validation_summary.setText(
            "Lista cargada. Pendiente de validación."
        )

        if invalid:
            preview = "\n".join(
                invalid[:10]
            )

            QMessageBox.warning(
                self,
                "Direcciones inválidas",
                (
                    f"Se encontraron {len(invalid)} "
                    "direcciones con formato inválido.\n\n"
                    f"{preview}"
                ),
            )

    def get_raw_recipients(self) -> list[str]:
        if self.single_radio.isChecked():
            recipient = (
                self.recipient_edit
                .text()
                .strip()
            )

            if not recipient:
                raise ValueError(
                    "Debe indicar el destinatario."
                )

            return [
                recipient
            ]

        if not self.loaded_recipients:
            raise ValueError(
                "Debe seleccionar una lista con "
                "al menos un correo."
            )

        return list(
            self.loaded_recipients
        )

    def validate_recipients(self):
        try:
            recipients = self.get_raw_recipients()

        except ValueError as exc:
            QMessageBox.warning(
                self,
                "Destinatarios",
                str(exc),
            )
            return

        self.recipient_table.setRowCount(
            0
        )

        self.validated_recipients = []
        self.validation_results = []

        QApplication.setOverrideCursor(
            Qt.WaitCursor
        )

        try:
            for row, address in enumerate(
                recipients
            ):
                result = validate_recipient(
                    address
                )

                self.validation_results.append(
                    result
                )

                self.recipient_table.insertRow(
                    row
                )

                email_item = QTableWidgetItem(
                    address
                )

                if result["format_valid"]:
                    validation_text = (
                        "✓ Formato válido"
                    )

                    self.validated_recipients.append(
                        address
                    )

                else:
                    validation_text = (
                        "✗ Formato inválido"
                    )

                validation_item = QTableWidgetItem(
                    validation_text
                )

                self.recipient_table.setItem(
                    row,
                    0,
                    email_item,
                )

                self.recipient_table.setItem(
                    row,
                    1,
                    validation_item,
                )

        finally:
            QApplication.restoreOverrideCursor()

        total = len(
            recipients
        )

        valid = len(
            self.validated_recipients
        )

        invalid = total - valid

        self.validation_summary.setText(
            f"Total: {total}  |  "
            f"Válidos: {valid}  |  "
            f"No válidos: {invalid}"
        )

        if valid:
            QMessageBox.information(
                self,
                "Validación completada",
                (
                    f"Destinatarios analizados: {total}\n"
                    f"Válidos para envío: {valid}\n"
                    f"No válidos: {invalid}"
                ),
            )

        else:
            QMessageBox.warning(
                self,
                "Validación completada",
                "No se encontró ningún destinatario válido.",
            )


    def validate_fields(self) -> list[str] | None:
        gmail_address = (
            self.gmail_edit
            .text()
            .strip()
        )

        if not gmail_address:
            QMessageBox.warning(
                self,
                "Cuenta Gmail",
                "Debe indicar la cuenta Gmail.",
            )
            return None

        if not EMAIL_RE.fullmatch(
            gmail_address
        ):
            QMessageBox.warning(
                self,
                "Cuenta Gmail",
                "La cuenta Gmail no tiene un formato válido.",
            )
            return None

        if not self.password_edit.text():
            QMessageBox.warning(
                self,
                "App Password",
                "Debe indicar el App Password.",
            )
            return None

        try:
            recipients = self.get_raw_recipients()

        except ValueError as exc:
            QMessageBox.warning(
                self,
                "Destinatarios",
                str(exc),
            )
            return None

        if not self.subject_edit.text().strip():
            QMessageBox.warning(
                self,
                "Asunto",
                "Debe indicar el asunto.",
            )
            return None

        if not self.body_edit.toPlainText().strip():
            QMessageBox.warning(
                self,
                "Mensaje",
                "El contenido del mensaje está vacío.",
            )
            return None

        #
        # Si todavía no validó, validar automáticamente.
        #
        if not self.validation_results:
            self.validate_recipients()

        if not self.validated_recipients:
            QMessageBox.warning(
                self,
                "Destinatarios",
                "No hay destinatarios válidos para enviar.",
            )
            return None

        #
        # Si cambió el destinatario individual después
        # de validar, forzamos nueva validación.
        #
        current = {
            item.lower()
            for item in recipients
        }

        validated = {
            item.lower()
            for item in self.validated_recipients
        }

        if not validated.issubset(
            current
        ):
            self.validation_results = []
            self.validated_recipients = []

            QMessageBox.warning(
                self,
                "Validación requerida",
                "Los destinatarios cambiaron. "
                "Valídelos nuevamente.",
            )

            return None

        return list(
            self.validated_recipients
        )

    def refresh_templates(self):
        current_name = (
            self.template_combo.currentText()
            if hasattr(
                self,
                "template_combo",
            )
            else ""
        )

        if not hasattr(
            self,
            "template_combo",
        ):
            return

        self.template_combo.clear()

        templates = sorted(
            self.templates_dir.glob(
                "*.html"
            ),
            key=lambda item: item.name.lower(),
        )

        for template_path in templates:
            self.template_combo.addItem(
                template_path.stem,
                str(template_path),
            )

        if current_name:
            index = self.template_combo.findText(
                current_name
            )

            if index >= 0:
                self.template_combo.setCurrentIndex(
                    index
                )

    def selected_template_path(
        self,
    ) -> Path | None:

        data = self.template_combo.currentData()

        if not data:
            return None

        return Path(
            str(data)
        )

    def load_template(self):
        template_path = (
            self.selected_template_path()
        )

        if (
            template_path is None
            or not template_path.is_file()
        ):
            QMessageBox.warning(
                self,
                "Plantillas HTML",
                "No hay una plantilla seleccionada.",
            )
            return

        try:
            content = template_path.read_text(
                encoding="utf-8"
            )

        except Exception as exc:
            QMessageBox.critical(
                self,
                "Plantillas HTML",
                f"No se pudo cargar la plantilla:\n{exc}",
            )
            return

        self.body_edit.setPlainText(
            content
        )

        self.type_combo.setCurrentIndex(
            self.type_combo.findData(
                "html"
            )
        )

        self.current_template_path = (
            template_path
        )

        self.template_status_label.setText(
            f"Plantilla cargada: {template_path.stem}"
        )

        self.update_html_preview()

    def save_template_as(self):
        content = (
            self.body_edit
            .toPlainText()
            .strip()
        )

        if not content:
            QMessageBox.warning(
                self,
                "Plantillas HTML",
                "El editor está vacío.",
            )
            return

        name, ok = QInputDialog.getText(
            self,
            "Guardar plantilla",
            "Nombre de la plantilla:",
        )

        if not ok:
            return

        name = name.strip()

        if not name:
            return

        safe_name = "".join(
            character
            if (
                character.isalnum()
                or character in (
                    "-",
                    "_",
                    " ",
                )
            )
            else "_"
            for character in name
        ).strip()

        if not safe_name:
            QMessageBox.warning(
                self,
                "Plantillas HTML",
                "El nombre de la plantilla no es válido.",
            )
            return

        template_path = (
            self.templates_dir
            / f"{safe_name}.html"
        )

        if template_path.exists():
            QMessageBox.warning(
                self,
                "Plantillas HTML",
                (
                    "Ya existe una plantilla con ese nombre.\n"
                    "Use Actualizar para reemplazarla."
                ),
            )
            return

        try:
            template_path.write_text(
                content,
                encoding="utf-8",
            )

        except Exception as exc:
            QMessageBox.critical(
                self,
                "Plantillas HTML",
                f"No se pudo guardar la plantilla:\n{exc}",
            )
            return

        self.current_template_path = (
            template_path
        )

        self.refresh_templates()

        index = self.template_combo.findText(
            template_path.stem
        )

        if index >= 0:
            self.template_combo.setCurrentIndex(
                index
            )

        self.template_status_label.setText(
            f"Plantilla guardada: {template_path.stem}"
        )

        QMessageBox.information(
            self,
            "Plantillas HTML",
            "Plantilla guardada correctamente.",
        )

    def update_template(self):
        template_path = (
            self.current_template_path
        )

        if (
            template_path is None
            or not template_path.is_file()
        ):
            template_path = (
                self.selected_template_path()
            )

        if (
            template_path is None
            or not template_path.is_file()
        ):
            QMessageBox.warning(
                self,
                "Plantillas HTML",
                "Debe cargar o seleccionar una plantilla.",
            )
            return

        content = (
            self.body_edit
            .toPlainText()
            .strip()
        )

        if not content:
            QMessageBox.warning(
                self,
                "Plantillas HTML",
                "El editor está vacío.",
            )
            return

        answer = QMessageBox.question(
            self,
            "Actualizar plantilla",
            (
                f"Se reemplazará la plantilla:\n\n"
                f"{template_path.stem}\n\n"
                "¿Desea continuar?"
            ),
            QMessageBox.Yes
            | QMessageBox.No,
            QMessageBox.No,
        )

        if answer != QMessageBox.Yes:
            return

        try:
            template_path.write_text(
                content,
                encoding="utf-8",
            )

        except Exception as exc:
            QMessageBox.critical(
                self,
                "Plantillas HTML",
                f"No se pudo actualizar la plantilla:\n{exc}",
            )
            return

        self.current_template_path = (
            template_path
        )

        self.template_status_label.setText(
            f"Plantilla actualizada: {template_path.stem}"
        )

        QMessageBox.information(
            self,
            "Plantillas HTML",
            "Plantilla actualizada correctamente.",
        )

    def delete_template(self):
        template_path = (
            self.selected_template_path()
        )

        if (
            template_path is None
            or not template_path.is_file()
        ):
            QMessageBox.warning(
                self,
                "Plantillas HTML",
                "No hay una plantilla seleccionada.",
            )
            return

        answer = QMessageBox.question(
            self,
            "Eliminar plantilla",
            (
                f"Se eliminará la plantilla:\n\n"
                f"{template_path.stem}\n\n"
                "Esta acción no se puede deshacer.\n\n"
                "¿Desea continuar?"
            ),
            QMessageBox.Yes
            | QMessageBox.No,
            QMessageBox.No,
        )

        if answer != QMessageBox.Yes:
            return

        try:
            template_path.unlink()

        except Exception as exc:
            QMessageBox.critical(
                self,
                "Plantillas HTML",
                f"No se pudo eliminar la plantilla:\n{exc}",
            )
            return

        if (
            self.current_template_path
            == template_path
        ):
            self.current_template_path = None

        self.refresh_templates()

        self.template_status_label.setText(
            "Sin plantilla cargada"
        )

        QMessageBox.information(
            self,
            "Plantillas HTML",
            "Plantilla eliminada correctamente.",
        )

    def update_html_preview(self, *args):
        content = (
            self.body_edit
            .toPlainText()
            .strip()
        )

        #
        # Permitir pegar bloques Markdown:
        #
        # ```html
        # <h1>...</h1>
        # ```
        #
        if content.startswith("```html"):
            content = content[
                len("```html"):
            ].lstrip()

        elif content.startswith("```"):
            content = content[
                len("```"):
            ].lstrip()

        if content.endswith("```"):
            content = content[
                :-3
            ].rstrip()

        #
        # Convertir HTML escapado si fuera necesario.
        #
        if (
            "&lt;" in content
            or "&gt;" in content
        ):
            content = html.unescape(
                content
            )

        #
        # La pestaña de vista previa SIEMPRE
        # interpreta el contenido como HTML.
        #
        self.html_preview.clear()

        self.html_preview.setHtml(
            content
        )


    def add_attachment(self):
        filenames, _ = QFileDialog.getOpenFileNames(
            self,
            "Seleccionar archivos adjuntos",
            str(Path.home()),
            "Todos los archivos (*)",
        )

        if not filenames:
            return

        existing = {
            str(path.resolve())
            for path in self.attachments
        }

        for filename in filenames:
            path = Path(
                filename
            )

            resolved = str(
                path.resolve()
            )

            if resolved in existing:
                continue

            self.attachments.append(
                path
            )

            existing.add(
                resolved
            )

            size = path.stat().st_size

            if size >= 1024 * 1024:
                size_text = (
                    f"{size / (1024 * 1024):.2f} MB"
                )

            else:
                size_text = (
                    f"{size / 1024:.1f} KB"
                )

            self.attachment_list.addItem(
                f"{path.name}  ({size_text})"
            )

    def remove_attachment(self):
        row = (
            self.attachment_list
            .currentRow()
        )

        if row < 0:
            return

        self.attachment_list.takeItem(
            row
        )

        if row < len(
            self.attachments
        ):
            self.attachments.pop(
                row
            )

    def send_message(self):
        if self.send_thread:
            return

        recipients = self.validate_fields()

        if recipients is None:
            return

        subject = (
            self.subject_edit
            .text()
            .strip()
        )

        message_type = (
            self.type_combo
            .currentText()
        )

        answer = QMessageBox.question(
            self,
            "Confirmar envío",
            (
                f"Destinatarios válidos: "
                f"{len(recipients)}\n\n"
                f"Formato: {message_type}\n"
                f"Asunto: {subject}\n\n"
                "Cada destinatario recibirá "
                "un correo individual.\n\n"
                "¿Desea continuar?"
            ),
            QMessageBox.Yes
            | QMessageBox.No,
            QMessageBox.No,
        )

        if answer != QMessageBox.Yes:
            return

        gmail = (
            self.gmail_edit
            .text()
            .strip()
        )

        password = (
            self.password_edit
            .text()
        )

        body = (
            self.body_edit
            .toPlainText()
        )

        message_type_data = (
            self.type_combo
            .currentData()
        )

        self.send_button.setEnabled(
            False
        )

        self.clear_button.setEnabled(
            False
        )

        self.validate_button.setEnabled(
            False
        )

        self.progress_bar.setValue(
            0
        )

        self.progress_label.setText(
            "Iniciando envío..."
        )

        self.send_thread = QThread()

        self.send_worker = SendWorker(
            gmail=gmail,
            password=password,
            recipients=recipients,
            subject=subject,
            body=body,
            message_type=message_type_data,
            sender_name=(
                self.sender_name_edit
                .text()
                .strip()
            ),
            attachments=list(
                self.attachments
            ),
        )

        self.send_worker.moveToThread(
            self.send_thread
        )

        self.send_thread.started.connect(
            self.send_worker.run
        )

        self.send_worker.progress.connect(
            self.update_progress
        )

        self.send_worker.finished.connect(
            self.send_finished
        )

        self.send_worker.finished.connect(
            self.send_thread.quit
        )

        self.send_thread.finished.connect(
            self.thread_finished
        )

        self.send_thread.start()

    def update_progress(
        self,
        data: dict,
    ):
        current = int(
            data.get(
                "current",
                0,
            )
        )

        total = int(
            data.get(
                "total",
                0,
            )
        )

        recipient = str(
            data.get(
                "recipient",
                "",
            )
        )

        status = str(
            data.get(
                "status",
                "",
            )
        )

        percent = (
            current / total * 100
            if total
            else 0
        )

        self.progress_bar.setValue(
            int(percent)
        )

        self.progress_label.setText(
            f"Enviando {current} de {total}: "
            f"{recipient}"
        )

    def send_finished(
        self,
        data: dict,
    ):
        total = int(
            data.get(
                "total",
                0,
            )
        )

        sent = int(
            data.get(
                "sent",
                0,
            )
        )

        failed = int(
            data.get(
                "failed",
                0,
            )
        )

        failures = list(
            data.get(
                "failures",
                [],
            )
        )

        self.progress_bar.setValue(
            100
        )

        if failed == 0:
            self.progress_label.setText(
                "Envío finalizado correctamente"
            )

            QMessageBox.information(
                self,
                "RSC MailLab",
                (
                    "Proceso finalizado.\n\n"
                    f"Enviados correctamente: {sent}"
                ),
            )

            return

        if sent == 0:
            self.progress_label.setText(
                "No se pudo realizar el envío"
            )

            error_text = ""

            if failures:
                error_text = str(
                    failures[0].get(
                        "error",
                        "",
                    )
                )

            message = (
                "No se envió ningún correo.\n\n"
                f"No enviados: {failed}"
            )

            if error_text:
                message += (
                    "\n\nMotivo:\n"
                    f"{error_text}"
                )

            QMessageBox.critical(
                self,
                "RSC MailLab",
                message,
            )

            return

        self.progress_label.setText(
            "Envío finalizado con errores"
        )

        QMessageBox.warning(
            self,
            "RSC MailLab",
            (
                "Proceso finalizado.\n\n"
                f"Enviados correctamente: {sent}\n"
                f"No enviados: {failed}\n"
                f"Total procesados: {total}"
            ),
        )


    def thread_finished(self):
        self.send_worker = None
        self.send_thread = None

        self.send_button.setEnabled(
            True
        )

        self.clear_button.setEnabled(
            True
        )

        self.validate_button.setEnabled(
            True
        )

    def clear_message(self):
        self.recipient_edit.clear()
        self.subject_edit.clear()
        self.body_edit.clear()

        self.current_template_path = None

        self.template_status_label.setText(
            "Sin plantilla cargada"
        )

        self.attachments = []

        self.attachment_list.clear()

        self.recipient_list_path = None
        self.loaded_recipients = []

        self.validated_recipients = []
        self.validation_results = []

        self.list_edit.clear()

        self.list_info_label.setText(
            "Correos cargados: 0"
        )

        self.recipient_table.setRowCount(
            0
        )

        self.validation_summary.setText(
            "Sin validar"
        )

        self.progress_bar.setValue(
            0
        )

        self.progress_label.setText(
            "Listo"
        )

    def closeEvent(
        self,
        event,
    ):
        if (
            self.send_thread
            and self.send_thread.isRunning()
        ):
            QMessageBox.warning(
                self,
                "Envío activo",
                "Espere a que termine el envío antes de cerrar.",
            )

            event.ignore()
            return

        event.accept()


def main():
    app = QApplication(
        sys.argv
    )

    app.setStyle(
        "Fusion"
    )

    window = MainWindow()

    window.show()

    sys.exit(
        app.exec()
    )


if __name__ == "__main__":
    main()

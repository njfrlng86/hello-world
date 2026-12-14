from dataclasses import asdict
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .config import CHOICES, RANGES, Event, matches, password_hash
from .layout import LETTER, PAIR, PDF
from .printing import is_pdf_driver, preview


def authenticate(parent, store):
    saved = store.get("password")
    title = "Operator access" if saved else "Create operator password"
    password, ok = QInputDialog.getText(
        parent,
        title,
        "Password" if saved else "Choose at least 10 characters",
        QLineEdit.Password,
    )
    if not ok:
        return False
    if saved:
        if matches(password, saved):
            return True
        QMessageBox.warning(parent, title, "Incorrect password.")
        return False
    if len(password) >= 10:
        repeat, ok = QInputDialog.getText(
            parent, title, "Confirm password", QLineEdit.Password
        )
        if ok and password == repeat:
            store.set("password", password_hash(password))
            return True
    QMessageBox.warning(
        parent, title, "Use at least 10 characters and enter the same password twice."
    )
    return False


def action(layout, name, callback):
    button = QPushButton(name)
    button.clicked.connect(callback)
    layout.addWidget(button)
    return button


class Dashboard(QDialog):
    def __init__(self, parent, printers):
        super().__init__(parent)
        self.store = parent.store
        self.printers = printers
        self.setWindowTitle("Fundy • Operator")
        self.resize(850, 620)
        root = QVBoxLayout(self)
        root.addWidget(QLabel(parent.hardware()))
        tabs = QTabWidget()
        root.addWidget(tabs)
        settings = QWidget()
        tabs.addTab(settings, "Event && devices")
        self.print_tab = QWidget()
        tabs.addTab(self.print_tab, "Printing")
        print_row = QHBoxLayout(self.print_tab)
        controls = QVBoxLayout()
        print_row.addLayout(controls, 1)
        self.print_form = QFormLayout()
        self.print_form.setRowWrapPolicy(QFormLayout.WrapAllRows)
        self.print_form.setVerticalSpacing(5)
        controls.addLayout(self.print_form)
        self.preview_count = QSpinBox()
        self.preview_count.setRange(1, 10)
        self.print_note = QLabel()
        self.print_note.setWordWrap(True)
        self.print_note.setTextFormat(Qt.PlainText)
        controls.addWidget(self.print_note)
        controls.addStretch()
        action(controls, "Preview sample", self.sample_sheet)
        action(controls, "Save && activate", self.save)
        right = QVBoxLayout()
        print_row.addLayout(right, 1)
        self.sheet = QLabel("Choose Preview sample")
        self.sheet.setAlignment(Qt.AlignCenter)
        self.sheet.setWordWrap(True)
        self.sheet.setTextFormat(Qt.PlainText)
        self.sheet.setStyleSheet("background:#10273b;border-radius:12px;padding:8px")
        right.addWidget(self.sheet, 1)
        self.sheet_label = QLabel()
        self.sheet_label.setStyleSheet("font-size:14px")
        self.sheet_label.setWordWrap(True)
        self.sheet_label.setAlignment(Qt.AlignCenter)
        right.addWidget(self.sheet_label)
        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self.preview_ready)
        self.preview_count.valueChanged.connect(self.clear_sheet)
        self.tabs = tabs
        col = QVBoxLayout(settings)
        self.events = self.store.events()
        self.select = QComboBox()
        for id, event in self.events.items():
            self.select.addItem(event.name, id)
        self.select.addItem("+ Create event", None)
        self.select.setCurrentIndex(self.select.findData(self.store.get("active")))
        col.addWidget(self.select)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        panel = QWidget()
        scroll.setWidget(panel)
        col.addWidget(scroll)
        self.form = QFormLayout(panel)
        self.select.currentIndexChanged.connect(self.load)
        self.load()
        action(col, "Save && activate", self.save)
        gallery = QWidget()
        tabs.addTab(gallery, "Active event • Photos && jobs")
        self.gallery = QVBoxLayout(gallery)
        self.stats = QLabel()
        self.gallery.addWidget(self.stats)
        row = QHBoxLayout()
        self.gallery.addLayout(row, 1)
        self.list = QListWidget()
        row.addWidget(self.list)
        self.preview = QLabel()
        row.addWidget(self.preview)
        self.list.currentRowChanged.connect(self.view)
        self.job_note = QLabel()
        self.job_note.setTextFormat(Qt.PlainText)
        self.job_note.setWordWrap(True)
        self.gallery.addWidget(self.job_note)
        self.refresh()
        tools = QHBoxLayout()
        self.gallery.addLayout(tools)
        action(tools, "Refresh history", self.refresh)
        action(tools, "Preview selected print", self.selected_sheet)
        action(self.gallery, "Reprint selected photo", self.reprint)
        logs = QPlainTextEdit()
        logs.setReadOnly(True)
        path = Path(self.store.path).parent / "booth.log"
        if path.exists():
            logs.setPlainText(
                path.read_text(encoding="utf8", errors="replace")[-30000:]
            )
        tabs.addTab(logs, "Logs")
        buttons = QHBoxLayout()
        root.addLayout(buttons)
        action(buttons, "Return", self.reject)
        action(buttons, "Toggle full screen", lambda: self.done(2))
        action(buttons, "Exit booth", lambda: self.done(3))

    def clear_sheet(self):
        self.preview_timer.stop()
        self.future = None
        self.sheet.setText("Preview a sample here or select a photo in Photos & jobs.")
        self.sheet_label.clear()

    def layout_changed(self):
        self.clear_sheet()
        pair = self.fields["layout"].currentText() == PAIR
        if pair:
            self.fields["paper"].setCurrentText(LETTER)
        self.fields["paper"].setEnabled(not pair)
        limit = self.fields["copies"].value()
        self.preview_count.setMaximum(limit)
        self.preview_count.setValue(min(2, limit) if pair else 1)
        name = self.fields["printer"].currentText()
        note = (
            "Copies count photos. An odd order leaves one space empty."
            if pair
            else "Auto uses the Windows driver default. Load matching media."
        )
        if name in ("Simulation", PDF):
            note = (
                note + " " if pair else "Auto uses 4 × 6. "
            ) + "Local proof only. No paper will be used."
        elif is_pdf_driver(name):
            note += " PDF drivers may open a save dialog. Use Save PDF locally for unattended tests."
        self.print_note.setText(note)

    def sample_sheet(self):
        self.request_sheet(None)

    def selected_sheet(self):
        index = self.list.currentRow()
        if index < 0 or not self.rows[index]["photo"]:
            QMessageBox.warning(self, "Preview", "Choose a processed photo first.")
            return
        self.tabs.setCurrentWidget(self.print_tab)
        self.request_sheet(self.rows[index]["photo"])

    def request_sheet(self, path):
        self.clear_sheet()
        self.sheet.setText("Preparing print preview…")
        self.sheet_label.setText("Selected photo" if path else "Sample photo")
        self.future = self.parent().devices.submit(
            preview,
            self.fields["printer"].currentText(),
            self.fields["paper"].currentText(),
            self.fields["layout"].currentText(),
            path,
            self.preview_count.value(),
        )
        self.preview_timer.start(80)

    def preview_ready(self):
        if not self.future or not self.future.done():
            return
        self.preview_timer.stop()
        try:
            page, caption = self.future.result()
            image = QImage(
                page.tobytes(),
                page.width,
                page.height,
                page.width * 3,
                QImage.Format_RGB888,
            ).copy()
            self.sheet.setPixmap(
                QPixmap.fromImage(image).scaled(
                    340, 350, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
            )
            self.sheet_label.setText(caption)
        except Exception as exc:
            self.sheet.setText(f"Cannot preview this layout. {exc}")
        self.future = None

    def load(self):
        while self.form.rowCount():
            self.form.removeRow(0)
        self.clear_sheet()
        self.fields = {}
        if self.print_form.rowCount():
            old = self.print_form.takeRow(self.preview_count)
            old.labelItem.widget().deleteLater()
        while self.print_form.rowCount():
            self.print_form.removeRow(0)
        event = self.events.get(self.select.currentData(), Event(name="New event"))
        labels = dict(
            paper="Paper size",
            layout="Print layout",
            x="Horizontal crop (%)",
            y="Vertical crop (%)",
            copies="Max copies per order",
            idle="Timeout (seconds)",
            countdown="Countdown (seconds)",
            inbox="JPEG folder",
            remote="Remote utility",
            serial="D500 serial",
            live_view="Guest Live View",
            live_port="Live View port",
        )
        choices = {
            **CHOICES,
            "printer": list(
                dict.fromkeys(["Simulation", PDF, *self.printers, event.printer])
            ),
        }
        for key, value in asdict(event).items():
            if key in choices:
                field = QComboBox()
                field.addItems(choices[key])
                field.setCurrentText(value)
            elif key in RANGES:
                field = QSpinBox()
                field.setRange(*RANGES[key])
                field.setValue(value)
            else:
                field = QLineEdit(value)
            self.fields[key] = field
            label = labels.get(key, key.title())
            if key in ("printer", "paper", "layout", "copies"):
                self.print_form.addRow(label, field)
            elif key in ("inbox", "storage", "logo", "overlay", "remote"):
                row = QHBoxLayout()
                row.addWidget(field)
                action(row, "Browse", lambda _, k=key: self.browse(k))
                self.form.addRow(label, row)
            else:
                self.form.addRow(label, field)

        self.print_form.addRow("Preview copies only", self.preview_count)
        for key in ("printer", "layout"):
            self.fields[key].currentIndexChanged.connect(self.layout_changed)
        self.fields["paper"].currentIndexChanged.connect(self.clear_sheet)
        self.fields["copies"].valueChanged.connect(self.layout_changed)
        self.layout_changed()

    def browse(self, key):
        if key in ("inbox", "storage"):
            value = QFileDialog.getExistingDirectory(self)
        else:
            value = QFileDialog.getOpenFileName(
                self,
                "Select file",
                "",
                "CameraControlRemoteCmd.exe" if key == "remote" else "PNG (*.png)",
            )[0]
        if value:
            self.fields[key].setText(value)

    def save(self):
        try:
            event = Event(
                **{
                    k: w.currentText()
                    if isinstance(w, QComboBox)
                    else w.value()
                    if isinstance(w, QSpinBox)
                    else w.text().strip()
                    for k, w in self.fields.items()
                }
            )
            event.validate()
            self.store.save(event, self.select.currentData())
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self, "Cannot save", str(exc))

    def refresh(self):
        self.list.clear()
        self.rows = self.store.history(self.store.get("active"))
        complete = sum(r["state"] == "complete" for r in self.rows)
        self.stats.setText(
            f"{len(self.rows)} attempts    •    {complete} completed    •    Times in UTC"
        )
        for r in self.rows:
            self.list.addItem(
                f"{r['created']}   {r['state']}\n{r['prints'] or 'No orders'}"
            )
        if self.rows:
            self.list.setCurrentRow(0)

    def view(self, index):
        self.preview.clear()
        self.job_note.clear()
        if index < 0:
            return
        r = self.rows[index]
        job = self.store.db.execute(
            "SELECT * FROM jobs WHERE session=? ORDER BY id DESC LIMIT 1", (r["id"],)
        ).fetchone()
        if job:
            text = (
                f"#{job['id']}  {job['printer']}  •  {job['paper']}  •  {job['layout']}"
            )
            if job["state"] in ("uncertain", "pdf", "blocked") and job["receipt"]:
                text += f"  •  {job['receipt']}"
            self.job_note.setText(text)
        path = r["photo"] or r["original"]
        if path and Path(path).is_file():
            self.preview.setPixmap(
                QPixmap(path).scaled(
                    340, 320, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
            )
            self.preview.setToolTip(path)
        else:
            self.preview.setText("No file available")

    def reprint(self):
        index = self.list.currentRow()
        if index < 0:
            return
        r = self.rows[index]
        event = self.parent().event
        if not r["photo"]:
            return
        count, ok = QInputDialog.getInt(
            self,
            "Reprint",
            f"Check prior output. Saved printer: {event.printer}\n{event.paper} • {event.layout}\nPhoto copies",
            1,
            1,
            event.copies,
        )
        if ok:
            try:
                self.store.enqueue(r["id"], event, count, False)
            except Exception as exc:
                QMessageBox.warning(self, "Cannot queue reprint", str(exc))
            self.refresh()

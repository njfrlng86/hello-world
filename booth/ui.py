import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QRadialGradient
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .admin import Dashboard, authenticate
from .camera import camera_for
from .imaging import record
from .layout import PAIR, PDF
from .live import Preview
from .printing import installed, status
from .store import Store

MARK = str(Path(__file__).resolve().parent.parent / "assets" / "mark.svg")


def capture(path, event_id, event, camera, incoming):
    store = Store(path)
    try:
        return record(store, event_id, event, camera, incoming)
    finally:
        store.db.close()


def probe(camera, watch):
    name = camera.check()
    return name, camera.next_file() if watch else None


def printer_info(name):
    printers = installed()
    try:
        return printers, status(name)
    except Exception as error:
        return printers, str(error)


def label(size, bold=False):
    widget = QLabel()
    widget.setAlignment(Qt.AlignCenter)
    widget.setTextFormat(Qt.PlainText)
    widget.setStyleSheet(f"font-size:{size}px;font-weight:{700 if bold else 400}")
    return widget


class Booth(QWidget):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.setWindowTitle("Fundy Fun Factory")
        self.setWindowIcon(QIcon(MARK))
        self.resize(1100, 760)
        self.pool = ThreadPoolExecutor(1)
        self.devices = ThreadPoolExecutor(1)
        self.checking = self.print_check = self.task = None
        self.view = self.frame_task = None
        self.printers = []
        self.locked = True
        self.paused = False
        self.sid = None
        self.screen = ""
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 22, 34, 20)
        top = QHBoxLayout()
        root.addLayout(top)
        icon = QLabel()
        icon.setPixmap(QIcon(MARK).pixmap(42, 42))
        top.addWidget(icon)
        top.addSpacing(6)
        self.brand = label(21, True)
        top.addWidget(self.brand)
        top.addStretch()
        self.connection = label(14)
        top.addWidget(self.connection)
        top.addSpacing(15)
        self.admin = QPushButton("Operator")
        self.admin.clicked.connect(self.dashboard)
        top.addWidget(self.admin)
        root.addStretch(1)
        self.eyebrow = label(15, True)
        self.title = label(45, True)
        self.note = label(18)
        for widget in (self.eyebrow, self.title, self.note):
            root.addWidget(widget)
        self.picture = label(160, True)
        self.picture.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.picture.setMinimumHeight(120)
        root.addWidget(self.picture, 5)
        self.digit = label(80, True)
        self.digit.setParent(self.picture)
        self.digit.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.counter = QHBoxLayout()
        root.addLayout(self.counter)
        self.counter.addStretch()
        self.minus = QPushButton("−")
        self.quantity = label(20, True)
        self.plus = QPushButton("+")
        for w in (self.minus, self.quantity, self.plus):
            self.counter.addWidget(w)
        self.minus.clicked.connect(lambda: self.adjust(-1))
        self.plus.clicked.connect(lambda: self.adjust(1))
        self.counter.addStretch()
        root.addSpacing(12)
        actions = QHBoxLayout()
        root.addLayout(actions)
        self.secondary = QPushButton()
        self.primary = QPushButton()
        self.primary.setObjectName("main")
        self.secondary.clicked.connect(self.back)
        self.primary.clicked.connect(self.advance)
        actions.addStretch()
        for w in (self.secondary, self.primary):
            w.setMinimumHeight(74)
            actions.addWidget(w)
        actions.addStretch()
        root.addStretch(1)
        self.footer = label(14)
        root.addWidget(self.footer)
        self.reload()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(70)
        QApplication.instance().installEventFilter(self)

    def paintEvent(self, event):
        painter = QPainter(self)
        bg = QColor(self.event.navy)
        painter.fillRect(self.rect(), bg)
        teal = QColor(self.event.teal)
        for x, y, r in [(0, 0, 0.5), (1, 1, 0.55), (0.5, 0.44, 0.34)]:
            gradient = QRadialGradient(
                self.width() * x, self.height() * y, self.width() * r
            )
            teal.setAlpha(31)
            gradient.setColorAt(0, teal)
            teal.setAlpha(0)
            gradient.setColorAt(1, teal)
            painter.fillRect(self.rect(), gradient)
        painter.end()

    def reload(self):
        self.event_id = self.store.get("active")
        self.event = e = self.store.events()[self.event_id]
        self.camera = camera_for(e)
        # digiCamControl activates its own window during Live View.
        visible, fullscreen = self.isVisible(), self.isFullScreen()
        self.setWindowFlag(
            Qt.WindowStaysOnTopHint, e.camera != "Simulation" and e.live_view != "Off"
        )
        if visible:
            if fullscreen:
                self.showFullScreen()
            else:
                self.show()
        self.checking = self.print_check = None
        self.next_check = self.next_print = 0
        self.cam_status = self.printer_status = "Checking…"
        self.online = False
        self.brand.setText(e.brand)
        self.eyebrow.setStyleSheet(
            f"color:{e.teal};font-size:15px;font-weight:700;letter-spacing:3px"
        )
        self.setStyleSheet(f"""
          QWidget {{color:#f5fbff;font:16px 'Segoe UI','DejaVu Sans';}}
          QDialog,QTabWidget::pane,QStackedWidget,QStackedWidget > QWidget,QScrollArea,QScrollArea QWidget,QListView,QPlainTextEdit {{background:{e.navy};}}
          QLineEdit,QComboBox,QSpinBox,QTabBar::tab {{background:#19344b;padding:9px;border-radius:6px;}}
          QTabBar::tab:selected {{color:{e.teal};}}
          QPushButton {{background:#19344b;border:1px solid #305268;border-radius:16px;padding:12px 21px;font-weight:600;}}
          QPushButton:hover {{border-color:{e.teal};}}
          QPushButton:pressed {{background:#286275;}}
          QPushButton#main {{background:{e.teal};color:#071a2a;font-size:23px;border-radius:32px;min-width:275px;}}
          QPushButton#main:pressed {{background:#a5f9ef;}}
          QPushButton:disabled {{color:#8294aa;background:#23374d;}}
        """)
        self.note.setStyleSheet("font-size:18px;color:#bfd1e1")
        self.footer.setStyleSheet("font-size:14px;color:#a0b9cf")
        self.show_page("welcome")

    def eventFilter(self, obj, event):
        if event.type() in (
            QEvent.MouseButtonPress,
            QEvent.KeyPress,
            QEvent.TouchBegin,
        ):
            self.last = time.monotonic()
        return False

    def start_pose(self):
        if self.event.live_view == "Off":
            self.show_page("countdown")
            return
        self.show_page("pose")
        self.view = Preview(self.camera, self.event)
        self.restore_guest_focus = self.event.camera != "Simulation"
        self.last_frame = time.monotonic()
        self.next_frame = 0

    def stop_pose(self):
        if self.view:
            # This executor also runs capture. Hide always runs before shutter.
            self.pool.submit(self.view.stop)
            self.view = self.frame_task = None

    def poll_view(self, now):
        if self.frame_task and self.frame_task.done():
            # Show activates digiCamControl. Ask for focus once, on Qt's
            # GUI thread, after the worker has minimized its windows.
            if self.restore_guest_focus:
                self.restore_guest_focus = False
                self.last_frame = now
                if self.isVisible() and not self.isMinimized():
                    self.raise_()
                    self.activateWindow()
            try:
                frame = self.frame_task.result()
            except Exception:
                logging.exception("Live View startup or rendering failed")
                self.stop_pose()
                self.image = None
                self.picture.clear()
                self.note.setText("Preview unavailable. You can still take a photo.")
                return
            self.frame_task = None
            if frame is not None:
                self.last_frame = now
                self.image = QPixmap.fromImage(frame)
                self.scale_image()
                if self.screen == "pose":
                    self.note.setText(
                        "Simulation • Sample framing"
                        if self.event.camera == "Simulation"
                        else "Stay inside the frame. Tap when everyone is ready."
                    )
        age = now - self.last_frame
        if age > 1.5 and self.image is not None:
            self.image = None
            self.picture.clear()
            self.note.setText("Reconnecting to the camera…")
        if age > 8 and not self.restore_guest_focus:
            logging.warning(
                "No fresh Live View frames on port %s: %s",
                self.event.live_port,
                self.view.error or "unchanged feed",
            )
            self.stop_pose()
            self.note.setText("Preview unavailable. You can still take a photo.")
        elif not self.frame_task and now >= self.next_frame:
            self.frame_task = self.pool.submit(self.view.frame)
            self.next_frame = now + 0.12

    def show_page(self, screen):
        keep_view = screen == "countdown" and self.view is not None
        if not keep_view:
            self.stop_pose()
        self.digit.hide()
        self.screen = screen
        for i in (1, self.layout().count() - 2):
            self.layout().setStretch(
                i, 0 if screen in ("preview", "accepted", "pose", "countdown") else 1
            )
        self.last = time.monotonic()
        self.admin.setEnabled(screen not in ("busy", "countdown"))
        self.primary.setVisible(screen not in ("busy", "countdown"))
        self.secondary.setVisible(screen in ("preview", "accepted", "pose"))
        for widget in (self.minus, self.quantity, self.plus):
            widget.setVisible(screen == "accepted")
        self.eyebrow.setText(self.event.name.upper())
        if not keep_view:
            self.picture.clear()
            self.image = None
        self.primary.setEnabled(True)
        self.secondary.setText(
            "Retake" if screen == "preview" else "Finish without printing"
        )
        if screen == "welcome":
            self.sid = None
            self.title.setText("Ready for your close-up?")
            self.note.setText("Tap below, strike a pose and make it yours.")
            self.primary.setText(
                "Tap to begin" if self.event.live_view != "Off" else "Take a photo"
            )
            self.primary.setEnabled(self.online)
            self.image = QIcon(MARK).pixmap(240, 240)
        elif screen == "pose":
            self.title.setText("Find your pose")
            self.note.setText("Starting Live View…")
            self.secondary.setText("Cancel")
            self.primary.setText("Take a photo")
        elif screen == "countdown":
            self.title.setText("Look at the camera")
            self.note.setText("Get ready!")
            self.deadline = self.last + self.event.countdown
        elif screen == "busy":
            self.title.setText("Making your photo…")
            self.note.setText("Please wait while we save your picture.")
        elif screen in ("preview", "accepted"):
            self.title.setText(
                "How does it look?" if screen == "preview" else "Make it a keepsake"
            )
            self.note.setText(
                "Choose your favourite pose."
                if screen == "preview"
                else "Choose photo copies • Two per sheet"
                if self.event.layout == PAIR
                else "Choose the number of copies."
            )
            self.primary.setText("Use this photo" if screen == "preview" else "Print")
            if screen == "accepted":
                # A second tap on Accept must not accidentally order a print.
                self.print_after = self.last + 0.65
                self.primary.setEnabled(False)
            self.image = QPixmap(self.photo)
            self.count = 1
            self.adjust(0)
        elif screen == "done":
            self.title.setText("Thanks for stopping by!")
            self.note.setText(self.result)
            self.primary.setText("Start again")
            self.sid = None
        elif screen == "error":
            self.title.setText("We need a moment")
            self.note.setText(
                "Please ask the operator to check the equipment and logs."
            )
            self.primary.setText("Back to start")
        self.scale_image()
        self.update()

    def scale_image(self):
        if self.image:
            box = self.picture.size() - QSize(12, 12)
            if self.screen == "welcome":
                box = box.boundedTo(QSize(196, 196))
            if box.isValid():
                self.picture.setPixmap(
                    self.image.scaled(box, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )

    def resizeEvent(self, event):
        self.scale_image()

    def adjust(self, delta):
        self.count = max(1, min(self.event.copies, self.count + delta))
        self.quantity.setText(
            f"   {self.count} " + ("copy" if self.count == 1 else "copies") + "   "
        )
        self.minus.setEnabled(self.count > 1)
        self.plus.setEnabled(self.count < self.event.copies)

    def advance(self):
        if self.screen == "welcome" and self.online:
            self.start_pose()
        elif self.screen == "pose":
            self.show_page("countdown")
        elif self.screen == "preview":
            self.store.update(self.sid, "accepted")
            self.show_page("accepted")
        elif self.screen == "accepted":
            try:
                self.store.enqueue(self.sid, self.event, self.count)
            except Exception:
                logging.exception("Could not queue print")
                self.show_page("error")
                return
            self.result = (
                "PDF proof queued • No paper will be used."
                if self.event.printer == PDF
                else "Your print order is queued."
                if self.event.printer != "Simulation"
                else "Simulation queued • No paper will be used."
            )
            self.show_page("done")
        elif self.screen in ("done", "error"):
            self.show_page("welcome")

    def back(self):
        if self.screen == "pose":
            self.show_page("welcome")
        elif self.screen == "preview":
            self.store.update(self.sid, "retake")
            self.sid = None
            self.start_pose()
        elif self.screen == "accepted":
            self.store.update(self.sid, "complete")
            self.result = "Your photo has been saved."
            self.show_page("done")

    def shoot(self, incoming=None):
        if self.task:
            return
        self.show_page("busy")
        self.task = self.pool.submit(
            capture, self.store.path, self.event_id, self.event, self.camera, incoming
        )

    def hardware(self):
        return f"{self.cam_status}   /   {self.printer_status}"

    def tick(self):
        if self.paused:
            return
        now = time.monotonic()
        if self.view:
            self.poll_view(now)
        if self.screen == "accepted":
            self.primary.setEnabled(now >= self.print_after)
        if self.screen == "countdown":
            left = self.deadline - now
            if left <= 0:
                self.shoot()
            else:
                size = min(150, self.picture.height(), self.picture.width())
                self.digit.setGeometry(
                    (self.picture.width() - size) // 2,
                    (self.picture.height() - size) // 2,
                    size,
                    size,
                )
                self.digit.setStyleSheet(
                    f"background:rgba(5,20,35,180);border-radius:{size // 2}px;font-size:{int(size * (0.50 + 0.16 * (left % 1)))}px;color:{self.event.teal};font-weight:bold"
                )
                self.digit.setText(str(int(left) + 1))
                self.digit.show()
        if self.task and self.task.done():
            task, self.task = self.task, None
            try:
                self.sid, self.photo = task.result()
                self.show_page("preview")
            except Exception:
                logging.exception("Capture failed")
                self.online = False
                self.show_page("error")
        if self.screen in (
            "pose",
            "preview",
            "accepted",
            "done",
            "error",
        ) and now - self.last > (6 if self.screen == "done" else self.event.idle):
            if self.sid:
                self.store.update(self.sid, "expired")
            self.show_page("welcome")
        watch = self.event.mode == "Photographer" and self.screen in (
            "welcome",
            "preview",
        )
        if self.checking and self.checking.done():
            future, self.checking = self.checking, None
            try:
                self.cam_status, incoming = future.result()
                self.online = True
                if incoming and watch:
                    if self.sid:
                        self.store.update(self.sid, "archived")
                    self.sid = None
                    self.shoot(incoming)
            except Exception:
                if self.online or self.cam_status == "Checking…":
                    logging.exception("Camera unavailable")
                self.cam_status = (
                    "Check downloads"
                    if getattr(self.camera, "needs_review", False)
                    else "Camera offline"
                )
                self.online = False
            self.next_check = now + (0.8 if watch and self.online else 3)
        if (
            not self.view
            and not self.task
            and not self.checking
            and now >= self.next_check
        ):
            self.checking = self.pool.submit(probe, self.camera, watch)
        if self.print_check and self.print_check.done():
            try:
                self.printers, self.printer_status = self.print_check.result()
            except Exception:
                self.printer_status = "Printer unavailable"
                logging.exception("Printer discovery failed")
            self.print_check = None
            self.next_print = now + 10
        if not self.print_check and now >= self.next_print:
            self.print_check = self.devices.submit(printer_info, self.event.printer)
        if self.screen == "welcome":
            self.primary.setEnabled(self.online)
        summary = (
            self.cam_status,
            self.online,
            self.event_id,
            self.event.printer,
            self.event.teal,
            self.event.mode,
            self.event.countdown,
        )
        self.scale_image_if_needed()
        if getattr(self, "summary", None) == summary:
            return
        self.summary = summary
        self.connection.setText("●  " + self.cam_status)
        self.connection.setStyleSheet(
            "font-size:14px;color:" + (self.event.teal if self.online else "#ffc184")
        )
        self.footer.setText(
            f"{self.event.mode}    /    {self.event.countdown}s timer    /    "
            + (
                "PDF proofs"
                if self.event.printer == PDF
                else "Simulated prints"
                if self.event.printer == "Simulation"
                else "Photo prints"
            )
        )

    def scale_image_if_needed(self):
        if self.image and self.picture.size() != getattr(self, "last_size", None):
            self.last_size = self.picture.size()
            self.scale_image()

    def dashboard(self):
        if self.paused or self.task:
            return
        # Never leave the guest photo behind a password prompt.
        if self.sid:
            self.store.update(self.sid, "archived")
        self.show_page("welcome")
        self.paused = True
        try:
            if not authenticate(self, self.store):
                return
            result = Dashboard(self, self.printers).exec()
            if result == 1:
                self.reload()
            if result == 2:
                if self.isFullScreen():
                    self.showNormal()
                else:
                    self.showFullScreen()
            if result == 3:
                self.locked = False
                self.close()
        finally:
            self.paused = False

    def closeEvent(self, event):
        if self.locked:
            event.ignore()
        else:
            self.stop_pose()
            self.pool.shutdown(wait=True)
            self.devices.shutdown(wait=False, cancel_futures=True)
            event.accept()

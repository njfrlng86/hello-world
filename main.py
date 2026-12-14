import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QMessageBox

from booth.admin import authenticate
from booth.config import HOME
from booth.printing import spool
from booth.store import Store
from booth.ui import Booth


def main():
    app = QApplication(sys.argv)
    HOME.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(HOME / "station.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.warning(
            None, "Fundy", "Another booth is running or the station folder is locked."
        )
        return 1
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            RotatingFileHandler(
                HOME / "booth.log", maxBytes=2_000_000, backupCount=4, encoding="utf8"
            )
        ],
    )

    def report(kind, value, tb):
        logging.error("Application error", exc_info=(kind, value, tb))
        QMessageBox.critical(
            None, "Fundy", "Please contact the operator and check booth.log."
        )

    sys.excepthook = report
    store = Store(HOME / "station.sqlite")
    store.startup()
    if not store.get("password") and not authenticate(None, store):
        return 1
    booth = Booth(store)
    stop = threading.Event()
    worker = threading.Thread(target=spool, args=(store.path, stop))
    worker.start()
    try:
        booth.showFullScreen()
        return app.exec()
    finally:
        stop.set()
        worker.join()
        store.db.close()


if __name__ == "__main__":
    sys.exit(main())

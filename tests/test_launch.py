"""Drive the real entry point in a clean process, with no station credentials."""

import os
import subprocess
import sys
from pathlib import Path


def test_first_run(tmp_path):
    subprocess.run(
        [sys.executable, str(Path(__file__).resolve())],
        check=True,
        cwd=Path(__file__).resolve().parents[1],
        timeout=30,
        env={
            **os.environ,
            "QT_QPA_PLATFORM": "offscreen",
            "LOCALAPPDATA": str(tmp_path),
            "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
        },
    )
    assert len(list(tmp_path.rglob("proof-*.jpg"))) == 1


if __name__ == "__main__":
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QInputDialog

    import main
    from booth.admin import Dashboard
    from booth.ui import Booth

    password = os.urandom(16).hex()

    def drive():
        modal = QApplication.activeModalWidget()
        if isinstance(modal, QInputDialog):
            modal.setTextValue(password)
            modal.accept()
        elif isinstance(modal, Dashboard):
            assert modal.list.count() == 1
            modal.done(3)
        elif not modal:
            for w in QApplication.topLevelWidgets():
                if isinstance(w, Booth) and w.isVisible():
                    if w.screen == "done" and list(main.HOME.rglob("proof-*.jpg")):
                        w.admin.click()
                    elif (
                        w.screen in ("welcome", "preview", "accepted")
                        and w.primary.isEnabled()
                    ):
                        w.primary.click()

    # Nested dialogs must continue receiving events during their modal loops.
    def schedule():
        QTimer.singleShot(100, schedule)
        drive()

    class AutomatedApplication(QApplication):
        def __init__(self, args):
            super().__init__(args)
            QTimer.singleShot(100, schedule)

    main.QApplication = AutomatedApplication
    sys.exit(main.main())

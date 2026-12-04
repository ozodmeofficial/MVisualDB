"""QVisualDB — kirish nuqtasi.

Rejimlar:
  * Dizayner (standart):      QVisualDB.exe [loyiha.mvdproj]
  * Tayyor dastur (runtime):  exe yonida runtime.json bo'lsa yoki  QVisualDB.exe --run loyiha.mvdproj
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import traceback


def base_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def resource(name: str) -> str:
    root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, name)


def writable(d: str) -> bool:
    try:
        test = os.path.join(d, ".qvdb_write_test")
        with open(test, "w") as fh:
            fh.write("1")
        os.remove(test)
        return True
    except OSError:
        return False


def resolve_runtime_db(app_dir: str, db_name: str, app_name: str) -> str:
    """Dastur papkasi yozish uchun yopiq bo'lsa (Program Files), bazani foydalanuvchi papkasiga ko'chiradi."""
    path = os.path.join(app_dir, db_name)
    if writable(app_dir):
        return path
    root = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~")
    user_dir = os.path.join(root, app_name)
    os.makedirs(user_dir, exist_ok=True)
    user_db = os.path.join(user_dir, db_name)
    if not os.path.exists(user_db) and os.path.exists(path):
        shutil.copy2(path, user_db)
    return user_db


def install_excepthook() -> None:
    def hook(etype, value, tb):
        text = "".join(traceback.format_exception(etype, value, tb))
        sys.stderr.write(text)
        try:
            from PySide6.QtWidgets import QMessageBox, QApplication
            if QApplication.instance():
                QMessageBox.critical(None, "Error", text[-3000:])
        except Exception:
            pass
    sys.excepthook = hook


def run_runtime(app, project_path: str, cfg: dict) -> int:
    from PySide6.QtGui import QIcon
    from app.model import Project
    from app.database import Database
    from app.runtime import Runtime
    from app.i18n import set_lang

    project = Project.load(project_path)
    set_lang(project.language)
    app_dir = os.path.dirname(project_path)
    app_name = cfg.get("app_name") or project.name
    app.setApplicationName(app_name)
    app.setApplicationDisplayName(cfg.get("title") or project.name)
    ico = os.path.join(app_dir, "app.ico")
    if os.path.exists(ico):
        app.setWindowIcon(QIcon(ico))
    db_name = cfg.get("db") or os.path.basename(project.db_path())
    db_path = resolve_runtime_db(app_dir, db_name, app_name) if cfg else project.db_path()
    db = Database(db_path)
    db.sync(project)
    rt = Runtime(project, db, standalone=True)
    if rt.start() is None:
        return 1
    code = app.exec()
    db.close()
    return code


def main() -> int:
    install_excepthook()
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QIcon, QFont
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    f = QFont("Segoe UI", 9)
    app.setFont(f)
    ico = resource("icon.ico")
    if os.path.exists(ico):
        app.setWindowIcon(QIcon(ico))

    args = sys.argv[1:]
    if os.environ.get("QVDB_SELFTEST"):
        # CI uchun: oyna ochilib, 4 soniyadan so'ng xatosiz yopilishini tekshirish
        from PySide6.QtCore import QTimer
        QTimer.singleShot(4000, lambda: os._exit(0))
    # 1) --run rejimi
    if "--run" in args:
        i = args.index("--run")
        if i + 1 < len(args):
            path = os.path.abspath(args[i + 1])
            marker = os.path.join(os.path.dirname(path), "runtime.json")
            cfg = {}
            if os.path.exists(marker):
                with open(marker, encoding="utf-8") as fh:
                    cfg = json.load(fh)
            return run_runtime(app, path, cfg)
    # 2) exe yonida runtime.json -> tayyor dastur
    marker = os.path.join(base_dir(), "runtime.json")
    if os.path.exists(marker):
        with open(marker, encoding="utf-8") as fh:
            cfg = json.load(fh)
        return run_runtime(app, os.path.join(base_dir(), cfg.get("project", "app.mvdproj")), cfg)

    # 3) Dizayner
    from app import APP_NAME
    from app.designer import MainWindow
    app.setApplicationName(APP_NAME)
    w = MainWindow()
    w.show()
    proj = next((a for a in args if a.lower().endswith(".mvdproj") and os.path.exists(a)), None)
    if proj:
        w.open_project(proj)
    else:
        last = w.last_project()
        if not (last and w.open_project(last)):
            w.create_default_sample()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

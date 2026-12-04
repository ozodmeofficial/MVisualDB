"""Asosiy dizayner oynasi."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt, QSettings, QMimeData, QUrl, QSize
from PySide6.QtGui import QAction, QKeySequence, QDesktopServices, QIcon, QActionGroup
from PySide6.QtWidgets import (
    QMainWindow, QDockWidget, QTreeWidget, QTreeWidgetItem, QTabWidget, QScrollArea, QListWidget,
    QListWidgetItem, QFileDialog, QMessageBox, QInputDialog, QMenu, QApplication, QStyle, QLabel,
    QAbstractItemView, QDialog,
)

from . import APP_NAME, APP_VERSION
from .canvas import DesignCanvas, MIME
from .database import Database
from .dialogs import TableEditorDialog, SettingsDialog, ExportDialog, SqlConsole, DataBrowser
from .exporter import export_app, is_frozen
from .i18n import tr, set_lang, get_lang, LANGS
from .model import Project, Form, COMPONENT_TYPES, PROJECT_EXT, valid_ident, sample_project
from .props import PropertyPanel
from .runtime import Runtime

ICONS = {"Label": "🏷", "Edit": "✏", "Memo": "📝", "Number": "🔢", "Date": "📅", "CheckBox": "☑",
         "ComboBox": "▾", "Button": "🔘", "Grid": "▦", "GroupBox": "▭", "Image": "🖼"}


class Palette(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setIconSize(QSize(20, 20))

    def mimeData(self, items):
        md = QMimeData()
        if items:
            md.setData(MIME, items[0].data(Qt.ItemDataRole.UserRole).encode())
        return md

    def mimeTypes(self):
        return [MIME]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings(APP_NAME, APP_NAME)
        set_lang(self.settings.value("lang", "uz"))
        self.project: Project | None = None
        self.db: Database | None = None
        self.modified = False
        self.canvases: dict[str, DesignCanvas] = {}
        self.rt: Runtime | None = None
        self.resize(1400, 860)
        self._build_ui()
        self.retranslate()
        geo = self.settings.value("geometry")
        if geo:
            self.restoreGeometry(geo)

    # =================================================================
    # UI
    # =================================================================
    def _act(self, key, slot, shortcut=None, icon=None) -> QAction:
        a = QAction(self)
        a.setData(key)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        if icon is not None:
            a.setIcon(self.style().standardIcon(icon))
        a.triggered.connect(slot)
        self.actions_[key] = a
        return a

    def _build_ui(self) -> None:
        self.actions_: dict[str, QAction] = {}
        SP = QStyle.StandardPixmap
        A = self._act
        A("new_project", self.new_project, "Ctrl+N", SP.SP_FileIcon)
        A("new_sample", self.new_sample)
        A("open", self.open_project_dialog, "Ctrl+O", SP.SP_DialogOpenButton)
        A("save", self.save_project, "Ctrl+S", SP.SP_DialogSaveButton)
        A("save_as", self.save_project_as, "Ctrl+Shift+S")
        A("export_app", self.export_app, "Ctrl+B", SP.SP_DriveHDIcon)
        A("exit", self.close, "Alt+F4")
        A("undo", lambda: self._cv_call("undo"), "Ctrl+Z", SP.SP_ArrowBack)
        A("redo", lambda: self._cv_call("redo"), "Ctrl+Y", SP.SP_ArrowForward)
        A("copy", lambda: self._cv_call("copy_selected"), "Ctrl+C")
        A("paste", lambda: self._cv_call("paste"), "Ctrl+V")
        A("duplicate", lambda: self._cv_call("duplicate"), "Ctrl+D")
        A("delete", lambda: self._cv_call("delete_selected"), None, SP.SP_TrashIcon)
        A("select_all", lambda: self._cv_call("select_all"), "Ctrl+A")
        A("bring_front", lambda: self._cv_call("bring_front"))
        A("send_back", lambda: self._cv_call("send_back"))
        A("align_left", lambda: self._cv_call("align", "left"))
        A("align_top", lambda: self._cv_call("align", "top"))
        A("same_size", lambda: self._cv_call("align", "size"))
        A("add_table", self.add_table, "Ctrl+T", SP.SP_FileDialogDetailedView)
        A("add_form", self.add_form, "Ctrl+M", SP.SP_FileDialogNewFolder)
        A("run", self.run_project, "F5", SP.SP_MediaPlay)
        A("settings", self.project_settings)
        A("sql_console", self.sql_console, "Ctrl+Q", SP.SP_ComputerIcon)
        A("open_db_folder", self.open_db_folder, None, SP.SP_DirOpenIcon)
        A("guide", self.show_guide, "F1", SP.SP_DialogHelpButton)
        A("about", self.about)
        # Ctrl+C/V/A canvas fokusda bo'lganda ishlasin, matn maydonlariga xalal bermasin
        for k in ("copy", "paste", "select_all", "delete", "duplicate"):
            self.actions_[k].setShortcutContext(Qt.ShortcutContext.WidgetShortcut)

        mb = self.menuBar()
        self.m_file = mb.addMenu("")
        for k in ("new_project", "new_sample", "open"):
            self.m_file.addAction(self.actions_[k])
        self.m_recent = self.m_file.addMenu("")
        for k in ("save", "save_as", None, "export_app", None, "exit"):
            self.m_file.addSeparator() if k is None else self.m_file.addAction(self.actions_[k])
        self.m_edit = mb.addMenu("")
        for k in ("undo", "redo", None, "copy", "paste", "duplicate", "delete", "select_all", None,
                  "bring_front", "send_back", "align_left", "align_top", "same_size"):
            self.m_edit.addSeparator() if k is None else self.m_edit.addAction(self.actions_[k])
        self.m_proj = mb.addMenu("")
        for k in ("add_table", "add_form", None, "run", None, "settings", "sql_console", "open_db_folder"):
            self.m_proj.addSeparator() if k is None else self.m_proj.addAction(self.actions_[k])
        self.m_lang = mb.addMenu("")
        grp = QActionGroup(self)
        self.lang_actions = {}
        for code, name in LANGS.items():
            a = QAction(name, self, checkable=True)
            a.setChecked(code == get_lang())
            a.triggered.connect(lambda _=False, c=code: self.change_lang(c))
            grp.addAction(a)
            self.m_lang.addAction(a)
            self.lang_actions[code] = a
        self.m_help = mb.addMenu("")
        self.m_help.addAction(self.actions_["guide"])
        self.m_help.addAction(self.actions_["about"])

        tb = self.addToolBar("main")
        tb.setObjectName("mainToolbar")
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        for k in ("new_project", "open", "save", None, "undo", "redo", None, "add_table", "add_form",
                  None, "run", "export_app", None, "sql_console"):
            tb.addSeparator() if k is None else tb.addAction(self.actions_[k])

        # Loyiha daraxti
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemDoubleClicked.connect(self._tree_dbl)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        self.dock_tree = QDockWidget(self)
        self.dock_tree.setObjectName("dockTree")
        self.dock_tree.setWidget(self.tree)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock_tree)

        self.palette_ = Palette()
        self.palette_.itemDoubleClicked.connect(lambda it: self._cv_call("add_component", it.data(Qt.ItemDataRole.UserRole)))
        self.dock_pal = QDockWidget(self)
        self.dock_pal.setObjectName("dockPalette")
        self.dock_pal.setWidget(self.palette_)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock_pal)

        self.props = PropertyPanel()
        self.props.modified.connect(self._on_modified)
        self.dock_props = QDockWidget(self)
        self.dock_props.setObjectName("dockProps")
        self.dock_props.setWidget(self.props)
        self.dock_props.setMinimumWidth(300)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock_props)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.empty = QLabel()
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.empty.setTextFormat(Qt.TextFormat.RichText)
        self.setCentralWidget(self.tabs)
        self.statusBar()

    def retranslate(self) -> None:
        for k, a in self.actions_.items():
            a.setText(tr(k))
            a.setToolTip(tr(k).replace("&", "") + (f" ({a.shortcut().toString()})" if not a.shortcut().isEmpty() else ""))
        self.m_file.setTitle(tr("file"))
        self.m_recent.setTitle(tr("recent"))
        self.m_edit.setTitle(tr("edit"))
        self.m_proj.setTitle(tr("project"))
        self.m_lang.setTitle(tr("language"))
        self.m_help.setTitle(tr("help"))
        self.dock_tree.setWindowTitle(tr("project_tree"))
        self.dock_pal.setWindowTitle(tr("components"))
        self.dock_props.setWindowTitle(tr("properties"))
        self.palette_.clear()
        for t in COMPONENT_TYPES:
            it = QListWidgetItem(f"{ICONS.get(t, '')}  {tr('c_' + t)}")
            it.setData(Qt.ItemDataRole.UserRole, t)
            it.setToolTip(t)
            self.palette_.addItem(it)
        self._fill_recent()
        self.refresh_tree()
        self.props._sel_key = None
        self.props.refresh()
        self._update_title()
        self.statusBar().showMessage(tr("ready"))

    def change_lang(self, code: str) -> None:
        set_lang(code)
        self.settings.setValue("lang", code)
        self.retranslate()

    def _update_title(self) -> None:
        if not self.project:
            self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
            return
        star = "*" if self.modified else ""
        self.setWindowTitle(f"{star}{self.project.name} — {os.path.basename(self.project.path)} — {APP_NAME} {APP_VERSION}")

    def _on_modified(self) -> None:
        self.modified = True
        self._update_title()

    # =================================================================
    # Loyiha
    # =================================================================
    def _ask_new_path(self, default_name: str) -> str | None:
        base = self.settings.value("last_dir", os.path.join(os.path.expanduser("~"), "Documents", APP_NAME))
        path, _ = QFileDialog.getSaveFileName(self, tr("new_project"), os.path.join(base, default_name + PROJECT_EXT),
                                              f"{APP_NAME} (*{PROJECT_EXT})")
        if not path:
            return None
        if not path.endswith(PROJECT_EXT):
            path += PROJECT_EXT
        return path

    def new_project(self) -> None:
        if not self.maybe_save():
            return
        path = self._ask_new_path("MyProject")
        if not path:
            return
        p = Project(name=os.path.splitext(os.path.basename(path))[0], language=get_lang())
        p.forms.append(Form("MainForm", p.name, 800, 560))
        p.main_form = "MainForm"
        self._set_project(p, path, new=True)

    def new_sample(self) -> None:
        if not self.maybe_save():
            return
        path = self._ask_new_path("Mijozlar")
        if path:
            self._set_project(sample_project(), path, new=True)

    def create_default_sample(self) -> None:
        """Birinchi ishga tushirishda namuna loyihani avtomatik yaratish."""
        base = os.path.join(os.path.expanduser("~"), "Documents", APP_NAME, "Namuna")
        path = os.path.join(base, "Mijozlar" + PROJECT_EXT)
        if os.path.exists(path):
            self.open_project(path)
        else:
            os.makedirs(base, exist_ok=True)
            self._set_project(sample_project(), path, new=True)

    def _set_project(self, p: Project, path: str, new: bool = False) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if new:
            dbp = os.path.splitext(path)[0] + ".sqlite"
            for s in ("", "-wal", "-shm"):
                if os.path.exists(dbp + s):
                    os.remove(dbp + s)
        p.path = os.path.abspath(path)
        if new:
            p.save()
        self._close_project()
        self.project = p
        try:
            self.db = Database(p.db_path())
            self.db.sync(p)
        except Exception as e:
            QMessageBox.critical(self, tr("error"), str(e))
        self.modified = False
        self._add_recent(p.path)
        self.settings.setValue("last_dir", os.path.dirname(os.path.dirname(p.path)))
        self.refresh_tree()
        mf = p.form(p.main_form) or (p.forms[0] if p.forms else None)
        if mf:
            self.open_form_tab(mf.name)
        self._update_title()

    def _close_project(self) -> None:
        if self.rt:
            self.rt.close_all()
            self.rt = None
        while self.tabs.count():
            w = self.tabs.widget(0)
            self.tabs.removeTab(0)
            w.deleteLater()
        self.canvases.clear()
        if self.db:
            self.db.close()
            self.db = None
        self.project = None
        self.props.set_canvas(None, None)

    def open_project_dialog(self) -> None:
        if not self.maybe_save():
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("open"), self.settings.value("last_dir", ""),
                                              f"{APP_NAME} (*{PROJECT_EXT})")
        if path:
            self.open_project(path)

    def open_project(self, path: str) -> bool:
        try:
            p = Project.load(path)
        except Exception as e:
            QMessageBox.critical(self, tr("error"), f"{path}\n\n{e}")
            return False
        self._set_project(p, path)
        return True

    def save_project(self) -> bool:
        if not self.project:
            return False
        try:
            self.project.save()
        except Exception as e:
            QMessageBox.critical(self, tr("error"), str(e))
            return False
        self.modified = False
        self._update_title()
        self.statusBar().showMessage(tr("saved"), 3000)
        return True

    def save_project_as(self) -> bool:
        if not self.project:
            return False
        path = self._ask_new_path(self.project.name)
        if not path:
            return False
        old_db = self.project.db_path()
        self.project.path = os.path.abspath(path)
        self.project.db_file = ""
        new_db = self.project.db_path()
        if os.path.abspath(old_db) != os.path.abspath(new_db) and self.db:
            import sqlite3
            dst = sqlite3.connect(new_db)
            self.db.conn.backup(dst)
            dst.close()
            self.db.close()
            self.db = Database(new_db)
        self._add_recent(self.project.path)
        return self.save_project()

    def maybe_save(self) -> bool:
        if not self.project or not self.modified:
            return True
        r = QMessageBox.question(self, APP_NAME, tr("unsaved"),
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
        if r == QMessageBox.StandardButton.Cancel:
            return False
        if r == QMessageBox.StandardButton.Yes:
            return self.save_project()
        return True

    def _add_recent(self, path: str) -> None:
        rec = self.settings.value("recent", []) or []
        if isinstance(rec, str):
            rec = [rec]
        rec = [p for p in rec if p != path]
        rec.insert(0, path)
        self.settings.setValue("recent", rec[:10])
        self._fill_recent()

    def _fill_recent(self) -> None:
        self.m_recent.clear()
        rec = self.settings.value("recent", []) or []
        if isinstance(rec, str):
            rec = [rec]
        for p in rec:
            if os.path.exists(p):
                a = self.m_recent.addAction(p)
                a.triggered.connect(lambda _=False, p=p: self.maybe_save() and self.open_project(p))
        self.m_recent.setEnabled(bool(self.m_recent.actions()))

    def last_project(self) -> str | None:
        rec = self.settings.value("recent", []) or []
        if isinstance(rec, str):
            rec = [rec]
        for p in rec:
            if os.path.exists(p):
                return p
        return None

    def project_settings(self) -> None:
        if not self.project:
            return
        d = SettingsDialog(self.project, self)
        if d.exec() == QDialog.DialogCode.Accepted:
            old_db = self.project.db_path()
            d.apply()
            if os.path.abspath(old_db) != os.path.abspath(self.project.db_path()):
                if self.db:
                    self.db.close()
                self.db = Database(self.project.db_path())
                self.db.sync(self.project)
            self._on_modified()
            self.refresh_tree()

    # =================================================================
    # Daraxt
    # =================================================================
    def refresh_tree(self) -> None:
        self.tree.clear()
        if not self.project:
            return
        self.t_root = QTreeWidgetItem([f"🗄  {tr('tables')}"])
        self.t_root.setData(0, Qt.ItemDataRole.UserRole, ("tables", ""))
        self.f_root = QTreeWidgetItem([f"🪟  {tr('forms')}"])
        self.f_root.setData(0, Qt.ItemDataRole.UserRole, ("forms", ""))
        self.tree.addTopLevelItems([self.t_root, self.f_root])
        for t in self.project.tables:
            it = QTreeWidgetItem([f"{t.name}" + (f"  ({t.caption})" if t.caption else "")])
            it.setData(0, Qt.ItemDataRole.UserRole, ("table", t.name))
            for f in t.fields:
                fi = QTreeWidgetItem([f"{f.name} : {tr('t_' + f.type)}" + (" *" if f.required else "")])
                fi.setData(0, Qt.ItemDataRole.UserRole, ("field", t.name))
                it.addChild(fi)
            self.t_root.addChild(it)
        for f in self.project.forms:
            mark = f"  {tr('main_mark')}" if f.name == self.project.main_form else ""
            it = QTreeWidgetItem([f.name + mark])
            it.setData(0, Qt.ItemDataRole.UserRole, ("form", f.name))
            self.f_root.addChild(it)
        self.t_root.setExpanded(True)
        self.f_root.setExpanded(True)

    def _tree_dbl(self, it: QTreeWidgetItem, _col: int) -> None:
        kind, name = it.data(0, Qt.ItemDataRole.UserRole) or ("", "")
        if kind in ("table", "field"):
            self.edit_table(name)
        elif kind == "form":
            self.open_form_tab(name)

    def _tree_menu(self, pos) -> None:
        it = self.tree.itemAt(pos)
        if not it or not self.project:
            return
        kind, name = it.data(0, Qt.ItemDataRole.UserRole) or ("", "")
        m = QMenu(self)
        if kind == "tables":
            m.addAction(tr("add_table"), self.add_table)
        elif kind == "forms":
            m.addAction(tr("add_form"), self.add_form)
        elif kind in ("table", "field"):
            m.addAction(tr("edit_structure"), lambda: self.edit_table(name))
            m.addAction(tr("browse_data"), lambda: self.browse_table(name))
            m.addSeparator()
            m.addAction(tr("delete"), lambda: self.delete_table(name))
        elif kind == "form":
            m.addAction(tr("open_designer"), lambda: self.open_form_tab(name))
            m.addAction(tr("set_main"), lambda: self.set_main_form(name))
            m.addAction(tr("rename"), lambda: self.rename_form(name))
            m.addAction(tr("duplicate"), lambda: self.duplicate_form(name))
            m.addSeparator()
            m.addAction(tr("delete"), lambda: self.delete_form(name))
        m.exec(self.tree.viewport().mapToGlobal(pos))

    # =================================================================
    # Jadvallar
    # =================================================================
    def add_table(self) -> None:
        if self.project:
            self.edit_table(None)

    def edit_table(self, name: str | None) -> None:
        if not self.project:
            return
        t = self.project.table(name) if name else None
        d = TableEditorDialog(self.project, t, self)
        if d.exec() != QDialog.DialogCode.Accepted:
            return
        nt = d.table
        if t is None:
            self.project.tables.append(nt)
        else:
            self._rename_refs_table(t, nt)
            idx = self.project.tables.index(t)
            self.project.tables[idx] = nt
        self._sync_db()
        self._on_modified()
        self.refresh_tree()
        self._refresh_all_canvases()

    def _rename_refs_table(self, old, new) -> None:
        if old.name != new.name:
            for t in self.project.tables:
                for f in t.fields:
                    if f.lookup_table == old.name:
                        f.lookup_table = new.name
            for fm in self.project.forms:
                if fm.table == old.name:
                    fm.table = new.name
                for c in fm.components:
                    for k in ("table", "source_table"):
                        if c.props.get(k) == old.name:
                            c.props[k] = new.name
        old_names = {f.uid: f.name for f in old.fields}
        ren = {old_names[f.uid]: f.name for f in new.fields if f.uid in old_names and old_names[f.uid] != f.name}
        if not ren:
            return
        for t in self.project.tables:
            for f in t.fields:
                if f.lookup_table == new.name and f.lookup_display in ren:
                    f.lookup_display = ren[f.lookup_display]
        for fm in self.project.forms:
            for c in fm.components:
                if fm.table == new.name and c.props.get("field") in ren:
                    c.props["field"] = ren[c.props["field"]]
                if c.props.get("table") == new.name:
                    if c.props.get("link_field") in ren:
                        c.props["link_field"] = ren[c.props["link_field"]]
                    cols = c.props.get("columns", "")
                    if cols:
                        c.props["columns"] = ",".join(ren.get(x.strip(), x.strip()) for x in cols.split(","))

    def delete_table(self, name: str) -> None:
        t = self.project.table(name)
        if not t:
            return
        if QMessageBox.question(self, tr("question"), tr("confirm_delete_table", n=name)) != QMessageBox.StandardButton.Yes:
            return
        self.project.tables.remove(t)
        for tt in self.project.tables:
            for f in tt.fields:
                if f.lookup_table == name:
                    f.type = "integer"
                    f.lookup_table = f.lookup_display = ""
        self._sync_db()
        self._on_modified()
        self.refresh_tree()
        self._refresh_all_canvases()

    def browse_table(self, name: str) -> None:
        t = self.project.table(name)
        if t and self.db:
            DataBrowser(self.db, self.project, t, self).exec()

    def _sync_db(self) -> None:
        if not self.db:
            return
        try:
            log = self.db.sync(self.project)
            if log:
                self.statusBar().showMessage(tr("db_synced") + ": " + "; ".join(log), 8000)
        except Exception as e:
            QMessageBox.critical(self, tr("error"), str(e))

    # =================================================================
    # Formalar
    # =================================================================
    def _ask_form_name(self, default: str) -> str | None:
        while True:
            name, ok = QInputDialog.getText(self, tr("add_form"), tr("enter_name"), text=default)
            if not ok:
                return None
            name = name.strip()
            if not valid_ident(name):
                QMessageBox.warning(self, tr("warning"), tr("invalid_name"))
            elif self.project.form(name):
                QMessageBox.warning(self, tr("warning"), tr("name_exists"))
            else:
                return name

    def add_form(self) -> None:
        if not self.project:
            return
        i = len(self.project.forms) + 1
        while self.project.form(f"Form{i}"):
            i += 1
        name = self._ask_form_name(f"Form{i}")
        if not name:
            return
        self.project.forms.append(Form(name, name, 640, 480))
        if not self.project.main_form:
            self.project.main_form = name
        self._on_modified()
        self.refresh_tree()
        self.open_form_tab(name)

    def duplicate_form(self, name: str) -> None:
        import copy
        f = self.project.form(name)
        nn = self._ask_form_name(name + "Copy")
        if f and nn:
            nf = copy.deepcopy(f)
            nf.name = nn
            self.project.forms.append(nf)
            self._on_modified()
            self.refresh_tree()
            self.open_form_tab(nn)

    def rename_form(self, name: str) -> None:
        f = self.project.form(name)
        nn = self._ask_form_name(name)
        if not f or not nn:
            return
        f.name = nn
        if self.project.main_form == name:
            self.project.main_form = nn
        for fm in self.project.forms:
            for c in fm.components:
                for k in ("target_form", "edit_form"):
                    if c.props.get(k) == name:
                        c.props[k] = nn
        if name in self.canvases:
            cv = self.canvases.pop(name)
            self.canvases[nn] = cv
            for i in range(self.tabs.count()):
                if self.tabs.widget(i).widget() is cv:
                    self.tabs.setTabText(i, nn)
        self._on_modified()
        self.refresh_tree()

    def delete_form(self, name: str) -> None:
        f = self.project.form(name)
        if not f or QMessageBox.question(self, tr("question"), tr("confirm_delete_form", n=name)) != QMessageBox.StandardButton.Yes:
            return
        if name in self.canvases:
            cv = self.canvases[name]
            for i in range(self.tabs.count()):
                if self.tabs.widget(i).widget() is cv:
                    self._close_tab(i)
                    break
        self.project.forms.remove(f)
        if self.project.main_form == name:
            self.project.main_form = self.project.forms[0].name if self.project.forms else ""
        self._on_modified()
        self.refresh_tree()

    def set_main_form(self, name: str) -> None:
        self.project.main_form = name
        self._on_modified()
        self.refresh_tree()

    def open_form_tab(self, name: str) -> None:
        f = self.project.form(name)
        if not f:
            return
        if name in self.canvases:
            cv = self.canvases[name]
            for i in range(self.tabs.count()):
                if self.tabs.widget(i).widget() is cv:
                    self.tabs.setCurrentIndex(i)
                    return
        cv = DesignCanvas(self.project, f)
        cv.selectionChanged.connect(self._on_selection)
        cv.changed.connect(self._on_modified)
        for k in ("copy", "paste", "select_all", "duplicate"):
            cv.addAction(self.actions_[k])
        sa = QScrollArea()
        sa.setWidget(cv)
        sa.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        sa.setStyleSheet("QScrollArea { background: #8a8f99; }")
        self.canvases[name] = cv
        i = self.tabs.addTab(sa, f"🪟 {name}")
        self.tabs.setCurrentIndex(i)
        cv.setFocus()

    def _close_tab(self, i: int) -> None:
        sa = self.tabs.widget(i)
        cv = sa.widget() if sa else None
        for k, v in list(self.canvases.items()):
            if v is cv:
                del self.canvases[k]
        self.tabs.removeTab(i)
        if sa:
            sa.deleteLater()
        if not self.tabs.count():
            self.props.set_canvas(None, None)

    def _tab_changed(self, _i: int) -> None:
        self.props.set_canvas(self.project, self.current_canvas())

    def current_canvas(self) -> DesignCanvas | None:
        sa = self.tabs.currentWidget()
        return sa.widget() if isinstance(sa, QScrollArea) else None

    def _cv_call(self, method: str, *args) -> None:
        cv = self.current_canvas()
        if cv:
            getattr(cv, method)(*args)
            self.props._sel_key = None
            self.props.refresh()

    def _on_selection(self) -> None:
        if self.sender() is self.current_canvas():
            self.props.refresh()

    def _refresh_all_canvases(self) -> None:
        for cv in self.canvases.values():
            cv.rebuild()
        self.props._sel_key = None
        self.props.refresh()

    def focus_property(self, key: str) -> None:
        self.dock_props.raise_()
        self.props.focus(key)

    # =================================================================
    # Ishga tushirish, eksport, SQL
    # =================================================================
    def run_project(self) -> None:
        if not self.project or not self.db:
            return
        errs = self.project.validate()
        if errs:
            QMessageBox.warning(self, tr("warning"), tr("project_errors") + "\n" + "\n".join(errs[:15]))
            return
        self._sync_db()
        if self.rt:
            self.rt.close_all()
        self.rt = Runtime(self.project, self.db, standalone=False, parent=self)
        self.rt.start()

    def export_app(self) -> None:
        if not self.project:
            return
        errs = self.project.validate()
        if errs:
            QMessageBox.warning(self, tr("warning"), tr("project_errors") + "\n" + "\n".join(errs[:15]))
            return
        if not is_frozen():
            QMessageBox.information(self, tr("info"), tr("export_dev"))
        d = ExportDialog(self.project, self)
        if d.exec() != QDialog.DialogCode.Accepted:
            return
        self.save_project()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if self.db:
                self.db.conn.execute("PRAGMA wal_checkpoint(FULL)")
            res = export_app(self.project, d.dir.text().strip(), d.name.text().strip(),
                             d.data.isChecked(), d.iss.isChecked(), d.icon.text().strip())
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, tr("error"), str(e))
            return
        QApplication.restoreOverrideCursor()
        text = tr("export_done", p=res["dir"])
        if res.get("setup"):
            text += f"\n\nSetup: {res['setup']}"
        elif res.get("iss"):
            text += "\n\nInno Setup: setup.iss"
        QMessageBox.information(self, tr("export_title"), text)
        QDesktopServices.openUrl(QUrl.fromLocalFile(res["dir"]))

    def sql_console(self) -> None:
        if self.db:
            SqlConsole(self.db, self).exec()
            self._refresh_all_canvases()

    def open_db_folder(self) -> None:
        if self.project:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self.project.db_path())))

    def show_guide(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle(tr("guide"))
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(tr("guide_text"))
        box.exec()

    def about(self) -> None:
        QMessageBox.about(self, tr("about"),
                          f"<h2>{APP_NAME} {APP_VERSION}</h2>"
                          f"<p>Vizual ma'lumotlar bazasi ilovalari konstruktori.<br>"
                          f"Конструктор приложений баз данных.<br>Visual database application builder.</p>"
                          f"<p>Qt (PySide6) + SQLite · Python {sys.version.split()[0]}</p>")

    def closeEvent(self, ev) -> None:
        if not self.maybe_save():
            ev.ignore()
            return
        self.settings.setValue("geometry", self.saveGeometry())
        self._close_project()
        ev.accept()

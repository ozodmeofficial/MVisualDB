"""Dialoglar: jadval strukturasi, loyiha sozlamalari, eksport, SQL konsol, ma'lumotlarni ko'rish."""
from __future__ import annotations

import copy
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit, QTableWidget, QTableWidgetItem,
    QComboBox, QCheckBox, QPushButton, QDialogButtonBox, QMessageBox, QHeaderView, QLabel,
    QPlainTextEdit, QSplitter, QFileDialog, QWidget, QAbstractItemView,
)

from .i18n import tr, LANGS
from .model import Project, Table, Field, FIELD_TYPES, valid_ident, new_uid
from .database import Database, q

COLS = ["field_name", "caption", "field_type", "required", "unique", "default", "lookup_table", "lookup_display"]


class TableEditorDialog(QDialog):
    def __init__(self, project: Project, table: Table | None, parent=None):
        super().__init__(parent)
        self.project = project
        self.orig = table
        self.table = copy.deepcopy(table) if table else Table(name="", fields=[])
        self.setWindowTitle(tr("table_editor"))
        self.resize(980, 480)
        lay = QVBoxLayout(self)
        fl = QFormLayout()
        self.ed_name = QLineEdit(self.table.name)
        self.ed_caption = QLineEdit(self.table.caption)
        fl.addRow(tr("table_name"), self.ed_name)
        fl.addRow(tr("caption") + ":", self.ed_caption)
        lay.addLayout(fl)
        self.grid = QTableWidget(0, len(COLS))
        self.grid.setHorizontalHeaderLabels([tr(c) for c in COLS])
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.grid.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        lay.addWidget(self.grid, 1)
        btns = QHBoxLayout()
        for key, fn in (("add_field", self.add_row), ("remove_field", self.remove_row),
                        ("up", lambda: self.move(-1)), ("down", lambda: self.move(1))):
            b = QPushButton(tr(key))
            b.clicked.connect(fn)
            btns.addWidget(b)
        btns.addStretch(1)
        lay.addLayout(btns)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept_check)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        for f in self.table.fields:
            self.add_row(f)
        if not self.table.fields:
            self.add_row()

    def add_row(self, f: Field | None = None) -> None:
        if not isinstance(f, Field):
            f = Field(name="", type="text")
        r = self.grid.rowCount()
        self.grid.insertRow(r)
        it = QTableWidgetItem(f.name)
        it.setData(Qt.ItemDataRole.UserRole, f.uid)
        self.grid.setItem(r, 0, it)
        self.grid.setItem(r, 1, QTableWidgetItem(f.caption))
        cb = QComboBox()
        for t in FIELD_TYPES:
            cb.addItem(tr("t_" + t), t)
        cb.setCurrentIndex(max(0, cb.findData(f.type)))
        self.grid.setCellWidget(r, 2, cb)
        for col, val in ((3, f.required), (4, f.unique)):
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ch = QCheckBox()
            ch.setChecked(val)
            h.addWidget(ch)
            self.grid.setCellWidget(r, col, w)
        self.grid.setItem(r, 5, QTableWidgetItem(f.default))
        lt = QComboBox()
        lt.addItem("", "")
        for t in self.project.tables:
            if self.orig is None or t.uid != self.orig.uid:
                lt.addItem(t.name, t.name)
        lt.setCurrentIndex(max(0, lt.findData(f.lookup_table)))
        self.grid.setCellWidget(r, 6, lt)
        ld = QComboBox()
        ld.setEditable(True)
        self.grid.setCellWidget(r, 7, ld)

        def fill_disp(_=None, lt=lt, ld=ld, cur=f.lookup_display):
            val = ld.currentText() or cur
            ld.clear()
            t = self.project.table(lt.currentData() or "")
            if t:
                ld.addItems([x.name for x in t.fields])
            ld.setCurrentText(val if t and t.field(val) else (t.fields[0].name if t and t.fields else ""))

        def type_changed(_=None, cb=cb, lt=lt, ld=ld):
            is_lk = cb.currentData() == "lookup"
            lt.setEnabled(is_lk)
            ld.setEnabled(is_lk)
        lt.currentIndexChanged.connect(fill_disp)
        cb.currentIndexChanged.connect(type_changed)
        fill_disp()
        type_changed()
        self.grid.setCurrentCell(r, 0)

    def remove_row(self) -> None:
        r = self.grid.currentRow()
        if r >= 0:
            self.grid.removeRow(r)

    def _row_field(self, r: int) -> Field:
        g = self.grid
        name_it = g.item(r, 0)
        chk = lambda c: g.cellWidget(r, c).findChild(QCheckBox).isChecked()
        return Field(
            name=(name_it.text() if name_it else "").strip(),
            caption=(g.item(r, 1).text() if g.item(r, 1) else "").strip(),
            type=g.cellWidget(r, 2).currentData(),
            required=chk(3), unique=chk(4),
            default=(g.item(r, 5).text() if g.item(r, 5) else "").strip(),
            lookup_table=g.cellWidget(r, 6).currentData() or "",
            lookup_display=g.cellWidget(r, 7).currentText().strip(),
            uid=(name_it.data(Qt.ItemDataRole.UserRole) if name_it and name_it.data(Qt.ItemDataRole.UserRole) else new_uid()),
        )

    def move(self, d: int) -> None:
        r = self.grid.currentRow()
        n = r + d
        if r < 0 or n < 0 or n >= self.grid.rowCount():
            return
        fields = [self._row_field(i) for i in range(self.grid.rowCount())]
        fields[r], fields[n] = fields[n], fields[r]
        self.grid.setRowCount(0)
        for f in fields:
            self.add_row(f)
        self.grid.setCurrentCell(n, 0)

    def accept_check(self) -> None:
        name = self.ed_name.text().strip()
        if not valid_ident(name):
            QMessageBox.warning(self, tr("warning"), tr("invalid_name") + f"\n\n{name}")
            return
        for t in self.project.tables:
            if t.name.lower() == name.lower() and (self.orig is None or t.uid != self.orig.uid):
                QMessageBox.warning(self, tr("warning"), tr("name_exists"))
                return
        fields = [self._row_field(r) for r in range(self.grid.rowCount())]
        fields = [f for f in fields if f.name]
        seen = set()
        for f in fields:
            if not valid_ident(f.name):
                QMessageBox.warning(self, tr("warning"), tr("invalid_name") + f"\n\n{f.name}")
                return
            if f.name.lower() in seen:
                QMessageBox.warning(self, tr("warning"), tr("name_exists") + f"\n\n{f.name}")
                return
            seen.add(f.name.lower())
            if f.type == "lookup" and not f.lookup_table:
                QMessageBox.warning(self, tr("warning"), f"{f.name}: {tr('lookup_table')}?")
                return
            if f.type != "lookup":
                f.lookup_table = f.lookup_display = ""
        self.table.name = name
        self.table.caption = self.ed_caption.text().strip()
        self.table.fields = fields
        self.accept()


class SettingsDialog(QDialog):
    def __init__(self, project: Project, parent=None):
        super().__init__(parent)
        self.p = project
        self.setWindowTitle(tr("settings").replace("...", ""))
        self.resize(460, 240)
        fl = QFormLayout(self)
        self.name = QLineEdit(project.name)
        self.author = QLineEdit(project.author)
        self.version = QLineEdit(project.version)
        self.lang = QComboBox()
        for k, v in LANGS.items():
            self.lang.addItem(v, k)
        self.lang.setCurrentIndex(max(0, self.lang.findData(project.language)))
        self.main = QComboBox()
        for f in project.forms:
            self.main.addItem(f.name, f.name)
        self.main.setCurrentIndex(max(0, self.main.findData(project.main_form)))
        self.db = QLineEdit(project.db_file)
        self.db.setPlaceholderText(os.path.basename(project.db_path()))
        for k, w in (("proj_name", self.name), ("proj_author", self.author), ("proj_version", self.version),
                     ("proj_lang", self.lang), ("proj_main", self.main), ("proj_db", self.db)):
            fl.addRow(tr(k), w)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        fl.addRow(bb)

    def apply(self) -> None:
        self.p.name = self.name.text().strip() or self.p.name
        self.p.author = self.author.text().strip()
        self.p.version = self.version.text().strip() or "1.0"
        self.p.language = self.lang.currentData()
        self.p.main_form = self.main.currentData() or ""
        self.p.db_file = self.db.text().strip()


class ExportDialog(QDialog):
    def __init__(self, project: Project, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("export_title"))
        self.resize(560, 230)
        fl = QFormLayout(self)
        safe = "".join(ch for ch in project.name if ch.isalnum() or ch in "_-") or "MyApp"
        if not safe[0].isalpha():
            safe = "App" + safe
        self.name = QLineEdit(safe)
        base = os.path.dirname(project.path) if project.path else os.path.expanduser("~")
        self.dir = QLineEdit(os.path.join(base, "dist"))
        row = QHBoxLayout()
        row.addWidget(self.dir, 1)
        b = QPushButton(tr("browse"))
        b.clicked.connect(self._browse)
        row.addWidget(b)
        self.icon = QLineEdit()
        irow = QHBoxLayout()
        irow.addWidget(self.icon, 1)
        ib = QPushButton(tr("browse"))
        ib.clicked.connect(lambda: self.icon.setText(QFileDialog.getOpenFileName(self, "ICO", "", "Icon (*.ico)")[0] or self.icon.text()))
        irow.addWidget(ib)
        self.data = QCheckBox(tr("include_data"))
        self.data.setChecked(True)
        self.iss = QCheckBox(tr("make_iss"))
        self.iss.setChecked(True)
        fl.addRow(tr("app_name"), self.name)
        fl.addRow(tr("target_dir"), row)
        fl.addRow(tr("icon_file"), irow)
        fl.addRow(self.data)
        fl.addRow(self.iss)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        fl.addRow(bb)

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, tr("target_dir"), self.dir.text())
        if d:
            self.dir.setText(d)

    def _ok(self) -> None:
        n = self.name.text().strip()
        if not n or not all(ch.isalnum() or ch in "_-" for ch in n):
            QMessageBox.warning(self, tr("warning"), tr("invalid_name"))
            return
        self.accept()


class SqlConsole(QDialog):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle(tr("sql_console"))
        self.resize(900, 600)
        lay = QVBoxLayout(self)
        sp = QSplitter(Qt.Orientation.Vertical)
        self.ed = QPlainTextEdit("SELECT name FROM sqlite_master WHERE type='table';")
        f = QFont("Consolas")
        f.setStyleHint(QFont.StyleHint.Monospace)
        self.ed.setFont(f)
        self.res = QTableWidget()
        sp.addWidget(self.ed)
        sp.addWidget(self.res)
        sp.setSizes([180, 400])
        lay.addWidget(sp, 1)
        self.status = QLabel("")
        h = QHBoxLayout()
        h.addWidget(self.status, 1)
        b = QPushButton(tr("execute"))
        b.clicked.connect(self.run)
        h.addWidget(b)
        lay.addLayout(h)
        for key in ("F5", "Ctrl+Return"):
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(self.run)

    def run(self) -> None:
        sql = self.ed.textCursor().selectedText().replace(" ", "\n") or self.ed.toPlainText()
        try:
            heads, rows = self.db.execute_script(sql)
        except Exception as e:
            self.status.setText(f"<span style='color:#c00'>{e}</span>")
            return
        self.res.clear()
        self.res.setColumnCount(len(heads))
        self.res.setHorizontalHeaderLabels(heads)
        self.res.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                self.res.setItem(r, c, QTableWidgetItem("NULL" if v is None else str(v)))
        self.status.setText(tr("rows_count", n=len(rows)))


class DataBrowser(QDialog):
    """Jadval ma'lumotlarini to'g'ridan-to'g'ri ko'rish va tahrirlash."""

    def __init__(self, db: Database, project: Project, table: Table, parent=None):
        super().__init__(parent)
        self.db, self.project, self.table = db, project, table
        self.setWindowTitle(f"{tr('browse_data')}: {table.name}")
        self.resize(900, 520)
        lay = QVBoxLayout(self)
        self.grid = QTableWidget()
        lay.addWidget(self.grid, 1)
        h = QHBoxLayout()
        self.status = QLabel()
        h.addWidget(self.status, 1)
        for key, fn in (("add_field", self.add), ("delete", self.delete), ("close", self.accept)):
            b = QPushButton("+" if key == "add_field" else tr(key))
            b.clicked.connect(fn)
            h.addWidget(b)
        lay.addLayout(h)
        self.load()
        self.grid.itemChanged.connect(self.changed)

    def load(self) -> None:
        cols = ["id"] + [f.name for f in self.table.fields]
        rows = self.db.query(f"SELECT {', '.join(q(c) for c in cols)} FROM {q(self.table.name)} ORDER BY id")
        self.grid.blockSignals(True)
        self.grid.clear()
        self.grid.setColumnCount(len(cols))
        self.grid.setHorizontalHeaderLabels(cols)
        self.grid.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                it = QTableWidgetItem("" if v is None else str(v))
                if c == 0:
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.grid.setItem(r, c, it)
        self.grid.blockSignals(False)
        self.status.setText(tr("rows_count", n=len(rows)))

    def changed(self, it: QTableWidgetItem) -> None:
        r, c = it.row(), it.column()
        if c == 0:
            return
        rid = int(self.grid.item(r, 0).text())
        f = self.table.fields[c - 1]
        v = it.text()
        if v == "":
            v = None
        elif f.type in ("integer", "boolean", "lookup"):
            try:
                v = int(v)
            except ValueError:
                pass
        elif f.type in ("real", "currency"):
            try:
                v = float(v.replace(",", "."))
            except ValueError:
                pass
        try:
            self.db.update(self.table.name, rid, {f.name: v})
        except Exception as e:
            QMessageBox.critical(self, tr("error"), str(e))

    def add(self) -> None:
        self.db.insert(self.table.name, {})
        self.load()
        self.grid.scrollToBottom()

    def delete(self) -> None:
        r = self.grid.currentRow()
        if r < 0:
            return
        if QMessageBox.question(self, tr("question"), tr("confirm_delete")) == QMessageBox.StandardButton.Yes:
            self.db.delete(self.table.name, int(self.grid.item(r, 0).text()))
            self.load()

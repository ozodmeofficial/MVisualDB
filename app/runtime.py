"""Runtime: loyihadagi formalarni haqiqiy ishlaydigan dasturga aylantiradi."""
from __future__ import annotations

import csv
import html
import re
import traceback
from datetime import date, datetime
from typing import Any

from PySide6.QtCore import Qt, QDate, QObject
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPlainTextEdit, QDoubleSpinBox, QDateEdit,
    QCheckBox, QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QFileDialog,
)

from .database import Database, DatabaseError
from .i18n import tr
from .model import Project, Form, Component
from .widgets import make_widget, NULL_DATE

PARAM_RE = re.compile(r"(?<!:):([A-Za-z_][A-Za-z0-9_]*)")


class Runtime(QObject):
    def __init__(self, project: Project, db: Database, standalone: bool = False, parent=None):
        super().__init__(parent)
        self.project = project
        self.db = db
        self.standalone = standalone
        self.windows: list[FormWindow] = []
        self.vars: dict[str, Any] = {}  # skriptlar uchun global o'zgaruvchilar

    # ---------------- umumiy ----------------
    def start(self) -> "FormWindow | None":
        name = self.project.main_form or (self.project.forms[0].name if self.project.forms else "")
        if not self.project.form(name):
            self.msg(tr("no_main_form"), error=True)
            return None
        w = self.open_form(name)
        if w:
            w.is_main = True
        return w

    def open_form(self, name: str, record_id: int | None = None, defaults: dict | None = None,
                  modal: bool = False) -> "FormWindow | None":
        f = self.project.form(name)
        if not f:
            self.msg(f"Form not found: {name}", error=True)
            return None
        parent = self.active_window() if modal else None
        w = FormWindow(self, f, record_id, defaults or {}, parent)
        self.windows.append(w)
        if modal:
            w.setWindowModality(Qt.WindowModality.ApplicationModal)
        w.show()
        w.raise_()
        w.activateWindow()
        w.after_show()
        return w

    def form_window(self, name: str) -> "FormWindow | None":
        for w in reversed(self.windows):
            if w.form.name == name:
                return w
        return None

    def active_window(self) -> QWidget | None:
        aw = QApplication.activeWindow()
        return aw if isinstance(aw, FormWindow) else (self.windows[-1] if self.windows else None)

    def refresh_all(self) -> None:
        for w in list(self.windows):
            w.refresh()

    def close_all(self) -> None:
        for w in list(self.windows):
            w.close()

    def msg(self, text: Any, error: bool = False) -> None:
        box = QMessageBox.critical if error else QMessageBox.information
        box(self.active_window(), tr("error") if error else self.project.name, str(text))

    def ask(self, text: str) -> bool:
        r = QMessageBox.question(self.active_window(), tr("question"), str(text),
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        return r == QMessageBox.StandardButton.Yes

    def input(self, text: str, default: str = "") -> str | None:
        from PySide6.QtWidgets import QInputDialog
        s, ok = QInputDialog.getText(self.active_window(), self.project.name, text, text=default)
        return s if ok else None


class FormWindow(QWidget):
    def __init__(self, rt: Runtime, form: Form, record_id: int | None, defaults: dict, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.rt = rt
        self.db = rt.db
        self.project = rt.project
        self.form = form
        self.record_id = record_id
        self.defaults = defaults
        self.is_main = False
        self.w: dict[str, QWidget] = {}
        self.c: dict[str, Component] = {}
        self.grid_meta: dict[str, dict] = {}
        self._loading = False
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._build()
        self._load_record()

    # ---------------- qurish ----------------
    def _build(self) -> None:
        f = self.form
        self.setWindowTitle(f.title or f.name)
        self.resize(f.width, f.height)
        self.setMinimumSize(min(f.width, 200), min(f.height, 120))
        if f.bgcolor:
            self.setObjectName("formRoot")
            self.setStyleSheet(f"#formRoot {{ background-color: {f.bgcolor}; }}")
        # GroupBox va rasmlar orqada qolishi uchun avval ular
        ordered = [c for c in f.components if c.type in ("GroupBox", "Image")] + \
                  [c for c in f.components if c.type not in ("GroupBox", "Image")]
        for comp in ordered:
            w = make_widget(comp, self.project, self, design=False)
            self.w[comp.name] = w
            self.c[comp.name] = comp
        for comp in ordered:
            w = self.w[comp.name]
            if comp.type == "Button":
                w.clicked.connect(lambda _=False, n=comp.name: self.do_action(n))
            elif comp.type == "Grid":
                w.itemSelectionChanged.connect(lambda n=comp.name: self._on_grid_selection(n))
                w.cellDoubleClicked.connect(lambda r, col, n=comp.name: self._on_grid_dbl(n))
            elif comp.type == "ComboBox":
                self._fill_combo(comp)
        # qidiruv maydonlari
        for comp in ordered:
            if comp.type == "Grid" and comp.p("search_edit") in self.w:
                ed = self.w[comp.p("search_edit")]
                if isinstance(ed, QLineEdit):
                    ed.textChanged.connect(lambda _t, n=comp.name: self.refresh_grid(n))
        self._refresh_grids()
        self._refresh_labels()

    def after_show(self) -> None:
        if self.form.on_show.strip():
            self.run_script(self.form.on_show)

    def _field(self, comp: Component):
        t = self.project.table(self.form.table)
        return t.field(comp.p("field")) if t and comp.p("field") else None

    def _fill_combo(self, comp: Component, keep: bool = False) -> None:
        cb: QComboBox = self.w[comp.name]
        fld = self._field(comp)
        if not fld or fld.type != "lookup":
            # Statik ro'yxat yoki jadval ustunidan
            src = comp.p("source_table")
            if src and self.project.table(src):
                cur = cb.currentText()
                cb.clear()
                for _id, txt in self.db.lookup_items(self.project, src, comp.p("source_field")):
                    cb.addItem(txt, _id)
                if keep:
                    cb.setCurrentText(cur)
            return
        cur = cb.currentData() if keep else None
        cb.blockSignals(True)
        cb.clear()
        cb.addItem("", None)
        for _id, txt in self.db.lookup_items(self.project, fld.lookup_table, fld.lookup_display):
            cb.addItem(txt, _id)
        if keep and cur is not None:
            i = cb.findData(cur)
            cb.setCurrentIndex(max(0, i))
        cb.blockSignals(False)

    # ---------------- qiymatlar ----------------
    def widget(self, name: str) -> QWidget | None:
        return self.w.get(name)

    def value(self, name: str) -> Any:
        w = self.w.get(name)
        comp = self.c.get(name)
        if w is None:
            return None
        if isinstance(w, QLineEdit):
            return w.text()
        if isinstance(w, QPlainTextEdit):
            return w.toPlainText()
        if isinstance(w, QDoubleSpinBox):
            return int(w.value()) if w.decimals() == 0 else w.value()
        if isinstance(w, QDateEdit):
            return None if w.date() == NULL_DATE else w.date().toString("yyyy-MM-dd")
        if isinstance(w, QCheckBox):
            return 1 if w.isChecked() else 0
        if isinstance(w, QComboBox):
            d = w.currentData()
            return d if d is not None else (w.currentText() if comp and not self._is_lookup(comp) else None)
        if isinstance(w, QTableWidget):
            return self.selected_id(name)
        if isinstance(w, QLabel):
            return w.text()
        return None

    def _is_lookup(self, comp: Component) -> bool:
        f = self._field(comp)
        return bool(f and f.type == "lookup")

    def set_value(self, name: str, v: Any) -> None:
        w = self.w.get(name)
        comp = self.c.get(name)
        if w is None:
            return
        if isinstance(w, QLineEdit):
            w.setText("" if v is None else _fmt_num(v))
        elif isinstance(w, QPlainTextEdit):
            w.setPlainText("" if v is None else str(v))
        elif isinstance(w, QDoubleSpinBox):
            try:
                w.setValue(float(v or 0))
            except (TypeError, ValueError):
                w.setValue(0)
        elif isinstance(w, QDateEdit):
            d = QDate.fromString(str(v)[:10], "yyyy-MM-dd") if v else NULL_DATE
            w.setDate(d if d.isValid() else NULL_DATE)
        elif isinstance(w, QCheckBox):
            w.setChecked(bool(v) and str(v) not in ("0", "False", "false"))
        elif isinstance(w, QComboBox):
            i = w.findData(v)
            if i < 0 and v is not None:
                i = w.findText(str(v))
                if i < 0 and w.isEditable():
                    w.setEditText(str(v))
                    return
            w.setCurrentIndex(max(0, i) if w.count() else -1)
        elif isinstance(w, QLabel):
            f = self._field(comp) if comp else None
            if f and f.type == "lookup" and v is not None:
                lt = self.project.table(f.lookup_table)
                if lt:
                    disp = f.lookup_display or (lt.fields[0].name if lt.fields else "id")
                    try:
                        v = self.db.scalar(f'SELECT "{disp}" FROM "{lt.name}" WHERE id=?', (v,))
                    except Exception:
                        pass
            elif f and f.type == "date" and v:
                v = _fmt_date(v)
            w.setText("" if v is None else _fmt_num(v))

    def bound(self) -> list[Component]:
        t = self.project.table(self.form.table)
        if not t:
            return []
        return [c for c in self.form.components if c.p("field") and t.field(c.p("field"))]

    def _load_record(self) -> None:
        t = self.project.table(self.form.table)
        if not t:
            return
        self._loading = True
        row = self.db.get(t.name, self.record_id) if self.record_id else None
        for comp in self.bound():
            fname = comp.p("field")
            if row is not None:
                v = row.get(fname)
            elif fname in self.defaults:
                v = self.defaults[fname]
            else:
                v = _default_value(t.field(fname).default)
                if v is None and comp.type == "Date" and comp.p("default_today", False):
                    v = date.today().isoformat()
            self.set_value(comp.name, v)
        self._loading = False
        if self.record_id is None and self.form.title:
            self.setWindowTitle(self.form.title)

    # ---------------- saqlash ----------------
    def save(self) -> bool:
        t = self.project.table(self.form.table)
        if not t:
            self.rt.msg(tr("form_no_table"), error=True)
            return False
        values: dict[str, Any] = {}
        for comp in self.bound():
            if comp.type == "Label":
                continue
            f = t.field(comp.p("field"))
            v = self.value(comp.name)
            if f.type in ("integer", "real", "currency") and isinstance(v, str):
                v = _to_num(v, f.type == "integer")
            if isinstance(v, str) and f.type not in ("memo",):
                v = v.strip()
            if v == "":
                v = None
            if f.required and v is None:
                QMessageBox.warning(self, tr("warning"), tr("required_empty", f=f.label))
                self.w[comp.name].setFocus()
                return False
            if f.unique and v is not None:
                n = self.db.scalar(f'SELECT COUNT(*) FROM "{t.name}" WHERE "{f.name}"=? AND id<>?',
                                   (v, self.record_id or -1))
                if n:
                    QMessageBox.warning(self, tr("warning"), tr("not_unique", f=f.label))
                    self.w[comp.name].setFocus()
                    return False
            values[f.name] = v
        try:
            if self.record_id:
                self.db.update(t.name, self.record_id, values)
            else:
                for k, v in self.defaults.items():
                    if t.field(k) and k not in values:
                        values[k] = v
                for f in t.fields:
                    if f.name not in values and f.default:
                        values[f.name] = _default_value(f.default)
                missing = [f.label for f in t.fields if f.required and values.get(f.name) in (None, "")]
                if missing:
                    QMessageBox.warning(self, tr("warning"), tr("required_empty", f=missing[0]))
                    return False
                self.record_id = self.db.insert(t.name, values)
        except Exception as e:
            self.rt.msg(e, error=True)
            return False
        self.rt.refresh_all()
        if self.form.close_on_save and not self.is_main:
            self.close()
        return True

    # ---------------- grid ----------------
    def selected_id(self, grid: str) -> int | None:
        g = self.w.get(grid)
        if not isinstance(g, QTableWidget):
            return None
        r = g.currentRow()
        if r < 0 or not g.selectedItems():
            return None
        it = g.item(r, 0)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _params(self, sql: str) -> dict:
        out = {}
        for name in PARAM_RE.findall(sql):
            if name == "record_id":
                out[name] = self.record_id
            elif name in self.w:
                out[name] = self.value(name)
            elif name in self.rt.vars:
                out[name] = self.rt.vars[name]
            else:
                out[name] = None
        return out

    def _refresh_grids(self) -> None:
        grids = [c for c in self.form.components if c.type == "Grid"]
        for c in sorted(grids, key=lambda c: 1 if c.p("master_grid") else 0):
            self.refresh_grid(c.name)

    def refresh_grid(self, name: str) -> None:
        comp = self.c.get(name)
        g: QTableWidget = self.w.get(name)
        if comp is None or g is None:
            return
        keep = self.selected_id(name)
        search = ""
        se = comp.p("search_edit")
        if se and isinstance(self.w.get(se), QLineEdit):
            search = self.w[se].text().strip()
        types: list[str] = []
        try:
            if comp.p("sql"):
                sql = comp.p("sql")
                cur = self.db.conn.execute(sql, self._params(sql))
                heads = [d[0] for d in cur.description] if cur.description else []
                rows = [list(r) for r in cur.fetchall()]
                if heads and heads[0].lower() == "id":
                    heads = heads[1:]
                else:
                    rows = [[None] + r for r in rows]
                if search:
                    s = search.lower()
                    rows = [r for r in rows if any(s in str(x).lower() for x in r[1:] if x is not None)]
                types = ["auto"] * len(heads)
            else:
                tname = comp.p("table")
                t = self.project.table(tname)
                if not t:
                    g.setRowCount(0)
                    return
                where = {}
                mg, lf = comp.p("master_grid"), comp.p("link_field")
                if mg and lf:
                    mid = self.record_id if mg == "@form" else self.selected_id(mg)
                    where[lf] = mid if mid is not None else -1
                cols = [c.strip() for c in str(comp.p("columns", "")).split(",") if c.strip()]
                names, heads, rows = self.db.select_table(self.project, tname, cols or None, where, search)
                types = [t.field(n).type for n in names]
        except Exception as e:
            g.setRowCount(0)
            g.setColumnCount(1)
            g.setHorizontalHeaderLabels([tr("error")])
            g.setRowCount(1)
            g.setItem(0, 0, QTableWidgetItem(str(e)))
            return
        g.blockSignals(True)
        g.setSortingEnabled(False)
        g.clearContents()
        g.setColumnCount(len(heads))
        g.setHorizontalHeaderLabels(heads)
        g.setRowCount(len(rows))
        sel_row = -1
        for r, row in enumerate(rows):
            rid = row[0]
            for c, val in enumerate(row[1:]):
                it = QTableWidgetItem()
                ty = types[c] if c < len(types) else "auto"
                if ty == "boolean":
                    it.setText("✓" if val else "")
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                elif ty in ("date",) and val:
                    it.setText(_fmt_date(val))
                elif ty == "datetime" and val:
                    it.setText(_fmt_date(val) + str(val)[10:16])
                elif isinstance(val, (int, float)) and not isinstance(val, bool):
                    it.setData(Qt.ItemDataRole.DisplayRole, val)
                    if ty == "currency":
                        it.setText(f"{val:,.2f}".replace(",", " "))
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                else:
                    it.setText("" if val is None else str(val))
                if c == 0:
                    it.setData(Qt.ItemDataRole.UserRole, rid)
                g.setItem(r, c, it)
            if keep is not None and rid == keep:
                sel_row = r
        if not heads:
            g.setRowCount(0)
        g.setSortingEnabled(True)
        g.blockSignals(False)
        if sel_row >= 0:
            g.selectRow(sel_row)
        elif rows and comp.p("select_first", True):
            g.selectRow(0)
        else:
            self._on_grid_selection(name)
        if not getattr(g, "_sized", False) and rows:
            g.resizeColumnsToContents()
            for c in range(g.columnCount()):
                if g.columnWidth(c) > 300:
                    g.setColumnWidth(c, 300)
            g._sized = True

    def _on_grid_selection(self, name: str) -> None:
        for c in self.form.components:
            if c.type == "Grid" and c.p("master_grid") == name:
                self.refresh_grid(c.name)
        if self.c[name].p("on_select"):
            self.run_script(self.c[name].p("on_select"))

    def _on_grid_dbl(self, name: str) -> None:
        comp = self.c[name]
        ef = comp.p("edit_form")
        rid = self.selected_id(name)
        if ef and rid is not None:
            self.rt.open_form(ef, rid, modal=True)

    def _refresh_labels(self) -> None:
        for c in self.form.components:
            if c.type == "Label" and c.p("sql"):
                try:
                    v = self.db.scalar(c.p("sql"), self._params(c.p("sql")))
                    self.w[c.name].setText(("" if v is None else _fmt_num(v)))
                except Exception as e:
                    self.w[c.name].setText(f"SQL: {e}")

    def refresh(self) -> None:
        for c in self.form.components:
            if c.type == "ComboBox":
                self._fill_combo(c, keep=True)
        self._refresh_grids()
        self._refresh_labels()

    # ---------------- amallar ----------------
    def do_action(self, name: str) -> None:
        comp = self.c[name]
        a = comp.p("action", "none")
        tf, tg = comp.p("target_form"), comp.p("target_grid")
        try:
            if a == "open_form" and tf:
                self.rt.open_form(tf, modal=bool(comp.p("modal", False)))
            elif a == "new_record":
                defaults = {}
                gc = self.c.get(tg)
                if gc and gc.p("master_grid") and gc.p("link_field"):
                    mid = self.record_id if gc.p("master_grid") == "@form" else self.selected_id(gc.p("master_grid"))
                    if mid is None:
                        QMessageBox.information(self, tr("info"), tr("no_selection"))
                        return
                    defaults[gc.p("link_field")] = mid
                form = tf or (gc.p("edit_form") if gc else "")
                if form:
                    self.rt.open_form(form, None, defaults, modal=True)
            elif a == "edit_record":
                rid = self.selected_id(tg)
                if rid is None:
                    QMessageBox.information(self, tr("info"), tr("no_selection"))
                    return
                form = tf or (self.c[tg].p("edit_form") if tg in self.c else "")
                if form:
                    self.rt.open_form(form, rid, modal=True)
            elif a == "save_record":
                self.save()
            elif a == "delete_record":
                self._delete(tg)
            elif a == "close_form":
                self.close()
            elif a == "refresh":
                self.rt.refresh_all()
            elif a == "print_grid":
                self.print_grid(tg)
            elif a == "export_csv":
                self.export_csv(tg)
            elif a == "run_sql":
                sql = comp.p("sql")
                if sql:
                    self.db.conn.execute(sql, self._params(sql))
                    self.rt.refresh_all()
            elif a == "show_message":
                self.rt.msg(comp.p("message"))
            elif a == "script":
                self.run_script(comp.p("script"))
            elif a == "quit":
                self.rt.close_all()
                if self.rt.standalone:
                    QApplication.quit()
        except Exception as e:
            self.rt.msg(e, error=True)

    def _delete(self, grid: str) -> None:
        if grid:
            comp = self.c.get(grid)
            rid = self.selected_id(grid)
            table = comp.p("table") if comp else ""
        else:
            rid, table = self.record_id, self.form.table
        if rid is None or not table:
            QMessageBox.information(self, tr("info"), tr("no_selection"))
            return
        n = self.db.count_refs(self.project, table, rid)
        text = tr("confirm_delete_refs", n=n) if n else tr("confirm_delete")
        if not self.rt.ask(text):
            return
        self.db.delete(table, rid)
        self.rt.refresh_all()
        if not grid:
            self.close()

    def _grid_data(self, grid: str) -> tuple[list[str], list[list[str]]]:
        g = self.w.get(grid)
        if not isinstance(g, QTableWidget):
            return [], []
        heads = [g.horizontalHeaderItem(c).text() if g.horizontalHeaderItem(c) else "" for c in range(g.columnCount())]
        rows = []
        for r in range(g.rowCount()):
            rows.append([(g.item(r, c).text() if g.item(r, c) else "") for c in range(g.columnCount())])
        return heads, rows

    def print_grid(self, grid: str) -> None:
        from PySide6.QtPrintSupport import QPrinter, QPrintPreviewDialog
        heads, rows = self._grid_data(grid)
        title = self.c[grid].p("report_title") if grid in self.c else ""
        title = title or self.form.title or self.project.name
        h = [f"<h2>{html.escape(title)}</h2>",
             f"<p style='color:#666'>{datetime.now():%d.%m.%Y %H:%M}</p>",
             "<table border='1' cellspacing='0' cellpadding='4' width='100%' style='border-collapse:collapse'>",
             "<tr>" + "".join(f"<th style='background:#e8e8e8'>{html.escape(x)}</th>" for x in heads) + "</tr>"]
        for r in rows:
            h.append("<tr>" + "".join(f"<td>{html.escape(x)}</td>" for x in r) + "</tr>")
        h.append(f"</table><p>{tr('rows_count', n=len(rows))}</p>")
        doc = QTextDocument()
        doc.setHtml("".join(h))
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dlg = QPrintPreviewDialog(printer, self)
        dlg.setWindowTitle(title)
        dlg.paintRequested.connect(lambda p: doc.print_(p))
        dlg.resize(900, 700)
        dlg.exec()

    def export_csv(self, grid: str) -> None:
        heads, rows = self._grid_data(grid)
        path, _ = QFileDialog.getSaveFileName(self, "CSV", f"{grid}.csv", "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            wr = csv.writer(fh, delimiter=";")
            wr.writerow(heads)
            wr.writerows(rows)
        QMessageBox.information(self, tr("info"), tr("saved"))

    # ---------------- skript ----------------
    def run_script(self, code: str) -> Any:
        env = {
            "app": self.rt, "form": self, "db": self.db, "project": self.project,
            "msg": self.rt.msg, "ask": self.rt.ask, "input": self.rt.input,
            "vars": self.rt.vars, "today": date.today, "now": datetime.now,
            "open_form": self.rt.open_form, "refresh": self.rt.refresh_all,
        }
        try:
            exec(compile(code, f"<{self.form.name}>", "exec"), env)
            return env.get("result")
        except Exception:
            QMessageBox.critical(self, tr("script_error"), traceback.format_exc(limit=3))
            return None

    # ---------------- hodisalar ----------------
    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        dx = self.width() - self.form.width
        dy = self.height() - self.form.height
        for comp in self.form.components:
            p = comp.p
            if not (p("anchor_right", False) or p("anchor_bottom", False) or p("stick_right", False) or p("stick_bottom", False)):
                continue
            x, y, w, h = comp.x, comp.y, comp.w, comp.h
            if p("stick_right", False):
                x += dx
            elif p("anchor_right", False):
                w = max(20, w + dx)
            if p("stick_bottom", False):
                y += dy
            elif p("anchor_bottom", False):
                h = max(20, h + dy)
            self.w[comp.name].setGeometry(x, y, w, h)

    def closeEvent(self, ev) -> None:
        if self in self.rt.windows:
            self.rt.windows.remove(self)
        if self.is_main:
            for w in list(self.rt.windows):
                w.close()
        super().closeEvent(ev)


# ---------------- yordamchilar ----------------
def _default_value(d: str) -> Any:
    if not d:
        return None
    dl = d.strip().lower()
    if dl in ("today", "bugun", "сегодня"):
        return date.today().isoformat()
    if dl in ("now", "hozir", "сейчас"):
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return d


def _to_num(s: str, integer: bool) -> Any:
    s = s.strip().replace(" ", "").replace(",", ".")
    if not s:
        return None
    try:
        return int(float(s)) if integer else float(s)
    except ValueError:
        return s


def _fmt_num(v: Any) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _fmt_date(v: Any) -> str:
    s = str(v)
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}.{s[5:7]}.{s[0:4]}"
    return s

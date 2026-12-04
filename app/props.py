"""Xossalar paneli (Object Inspector)."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QFormLayout, QLineEdit, QSpinBox, QCheckBox, QComboBox, QPushButton, QHBoxLayout,
    QColorDialog, QLabel, QDialog, QVBoxLayout, QPlainTextEdit, QDialogButtonBox, QFileDialog,
    QScrollArea, QToolButton,
)

from .i18n import tr, T
from .model import BUTTON_ACTIONS, valid_ident, Form, Component

STYLE = [("font_size", "int"), ("bold", "bool"), ("color", "color"), ("bgcolor", "color"),
         ("visible", "bool"), ("enabled", "bool"), ("tooltip", "str"),
         ("anchor_right", "bool"), ("anchor_bottom", "bool"), ("stick_right", "bool"), ("stick_bottom", "bool")]

SCHEMA: dict[str, list[tuple[str, str]]] = {
    "Label": [("text", "str"), ("field", "field"), ("sql", "text"), ("align", "align")],
    "Edit": [("field", "field"), ("placeholder", "str"), ("password", "bool"), ("readonly", "bool")],
    "Memo": [("field", "field"), ("readonly", "bool")],
    "Number": [("field", "field"), ("decimals", "int"), ("min", "str"), ("max", "str"), ("readonly", "bool")],
    "Date": [("field", "field"), ("default_today", "bool"), ("readonly", "bool")],
    "CheckBox": [("text", "str"), ("field", "field")],
    "ComboBox": [("field", "field"), ("items", "str")],
    "Button": [("text", "str"), ("action", "action"), ("target_form", "form"), ("target_grid", "grid"),
               ("sql", "text"), ("message", "str"), ("script", "code")],
    "Grid": [("table", "table"), ("columns", "str"), ("sql", "text"), ("search_edit", "edit"),
             ("edit_form", "form"), ("master_grid", "master"), ("link_field", "gridfield")],
    "GroupBox": [("text", "str")],
    "Image": [("image", "file")],
}

FORM_SCHEMA = [("title", "str"), ("width", "int"), ("height", "int"), ("table", "table"),
               ("close_on_save", "bool"), ("bgcolor", "color"), ("on_show", "code")]

DEFAULTS = {"visible": True, "enabled": True}


class CodeDialog(QDialog):
    def __init__(self, title: str, text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(640, 420)
        lay = QVBoxLayout(self)
        self.ed = QPlainTextEdit(text)
        f = QFont("Consolas")
        f.setStyleHint(QFont.StyleHint.Monospace)
        f.setPointSize(10)
        self.ed.setFont(f)
        self.ed.setTabStopDistance(32)
        lay.addWidget(self.ed)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    @staticmethod
    def edit(parent, title: str, text: str) -> str | None:
        d = CodeDialog(title, text, parent)
        return d.ed.toPlainText() if d.exec() == QDialog.DialogCode.Accepted else None


class PropertyPanel(QScrollArea):
    modified = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.project = None
        self.canvas = None
        self.editors: dict[str, QWidget] = {}
        self._sel_key = None
        self._build_empty()

    def _build_empty(self) -> None:
        w = QWidget()
        self.lay = QFormLayout(w)
        self.lay.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.setWidget(w)
        self.editors = {}

    # ---------------------------------------------------------------
    def set_canvas(self, project, canvas) -> None:
        self.project = project
        self.canvas = canvas
        self._sel_key = None
        self.refresh()

    def refresh(self) -> None:
        cv = self.canvas
        if cv is None:
            self._build_empty()
            self._sel_key = None
            return
        key = (id(cv), tuple(c.name for c in cv.selected))
        if key == self._sel_key:
            self._update_geometry()
            return
        self._sel_key = key
        self._build_empty()
        if not cv.selected:
            hdr = QLabel(f"<b>{tr('forms')}: {cv.form.name}</b>")
            self.lay.addRow(hdr)
            for k, kind in FORM_SCHEMA:
                self._add_row(k, kind, getattr(cv.form, k), form_prop=True)
            return
        c = cv.selected[0]
        extra = f" (+{len(cv.selected) - 1})" if len(cv.selected) > 1 else ""
        self.lay.addRow(QLabel(f"<b>{tr('c_' + c.type)}</b>{extra}"))
        if len(cv.selected) == 1:
            self._add_row("name", "name", c.name)
        for k in ("x", "y", "w", "h"):
            self._add_row(k, "int", getattr(c, k))
        for k, kind in SCHEMA.get(c.type, []):
            self._add_row(k, kind, c.props.get(k, ""))
        sep = QLabel("")
        self.lay.addRow(sep)
        for k, kind in STYLE:
            self._add_row(k, kind, c.props.get(k, DEFAULTS.get(k, "")))

    def _update_geometry(self) -> None:
        if not self.canvas:
            return
        if self.canvas.selected:
            c = self.canvas.selected[0]
            vals = {"x": c.x, "y": c.y, "w": c.w, "h": c.h}
        else:
            vals = {"width": self.canvas.form.width, "height": self.canvas.form.height}
        for k, v in vals.items():
            e = self.editors.get(k)
            if isinstance(e, QSpinBox) and e.value() != v:
                e.blockSignals(True)
                e.setValue(v)
                e.blockSignals(False)

    def focus(self, key: str) -> None:
        e = self.editors.get(key)
        if e:
            e.setFocus()
            if isinstance(e, QComboBox):
                e.showPopup()

    # ---------------------------------------------------------------
    def _choices(self, kind: str) -> list[tuple[str, str]]:
        p, form = self.project, self.canvas.form
        if kind == "table":
            return [("", "")] + [(t.name, t.label if t.label == t.name else f"{t.name} ({t.label})") for t in p.tables]
        if kind == "form":
            return [("", "")] + [(f.name, f.name) for f in p.forms]
        if kind == "field":
            t = p.table(form.table)
            return [("", "")] + ([(f.name, f"{f.name} ({f.label})" if f.caption else f.name) for f in t.fields] if t else [])
        if kind == "grid":
            return [("", "")] + [(c.name, c.name) for c in form.components if c.type == "Grid"]
        if kind == "master":
            sel = self.canvas.selected[0].name if self.canvas.selected else ""
            return [("", ""), ("@form", "@form (forma yozuvi)")] + \
                [(c.name, c.name) for c in form.components if c.type == "Grid" and c.name != sel]
        if kind == "edit":
            return [("", "")] + [(c.name, c.name) for c in form.components if c.type == "Edit"]
        if kind == "gridfield":
            c = self.canvas.selected[0]
            t = p.table(c.props.get("table", ""))
            return [("", "")] + ([(f.name, f.name) for f in t.fields] if t else [])
        if kind == "action":
            return [(a, tr("a_" + a)) for a in BUTTON_ACTIONS]
        if kind == "align":
            return [("left", "◧ left"), ("center", "▣ center"), ("right", "◨ right")]
        return []

    def _label(self, key: str, form_prop: bool) -> str:
        k = ("f_" if form_prop and ("f_" + key) in T else "p_") + key
        return tr(k)

    def _add_row(self, key: str, kind: str, value, form_prop: bool = False) -> None:
        cb = lambda v, k=key, fp=form_prop: self._set(k, v, fp)
        if kind in ("str", "name"):
            e = QLineEdit("" if value is None else str(value))

            def fin(e=e):
                if e.isModified():
                    e.setModified(False)
                    cb(e.text())
            e.editingFinished.connect(fin)
        elif kind == "int":
            e = QSpinBox()
            e.setRange(-100000, 100000)
            try:
                e.setValue(int(value or 0))
            except (TypeError, ValueError):
                e.setValue(0)
            e.valueChanged.connect(cb)
        elif kind == "bool":
            e = QCheckBox()
            e.setChecked(bool(value))
            e.toggled.connect(cb)
        elif kind == "color":
            e = QWidget()
            h = QHBoxLayout(e)
            h.setContentsMargins(0, 0, 0, 0)
            btn = QPushButton(value or "—")
            if value:
                btn.setStyleSheet(f"background:{value};")
            clr = QToolButton()
            clr.setText("✕")

            def pick(_=False, b=btn, v0=value):
                c = QColorDialog.getColor(QColor(v0) if v0 else QColor("white"), self)
                if c.isValid():
                    cb(c.name())
            btn.clicked.connect(pick)
            clr.clicked.connect(lambda: cb(""))
            h.addWidget(btn, 1)
            h.addWidget(clr)
        elif kind in ("text", "code"):
            e = QPushButton(self._preview(value))
            e.setStyleSheet("text-align:left; padding:3px;")

            def open_code(_=False, k=key, kd=kind, fp=form_prop):
                cur = getattr(self.canvas.form, k) if fp else self.canvas.selected[0].props.get(k, "")
                r = CodeDialog.edit(self, self._label(k, fp), cur or "")
                if r is not None:
                    cb(r)
            e.clicked.connect(open_code)
        elif kind == "file":
            e = QWidget()
            h = QHBoxLayout(e)
            h.setContentsMargins(0, 0, 0, 0)
            le = QLineEdit(value or "")
            le.editingFinished.connect(lambda le=le: cb(le.text()))
            b = QToolButton()
            b.setText("…")

            def browse(_=False, le=le):
                start = os.path.dirname(self.project.path) if self.project.path else ""
                path, _f = QFileDialog.getOpenFileName(self, tr("p_image"), start, "Images (*.png *.jpg *.jpeg *.bmp *.gif *.ico)")
                if path:
                    if self.project.path:
                        base = os.path.dirname(self.project.path)
                        try:
                            rel = os.path.relpath(path, base)
                            if not rel.startswith(".."):
                                path = rel
                        except ValueError:
                            pass
                    cb(path)
            b.clicked.connect(browse)
            h.addWidget(le, 1)
            h.addWidget(b)
        else:  # ro'yxatli tanlov
            e = QComboBox()
            choices = self._choices(kind)
            vals = [c[0] for c in choices]
            if value and value not in vals:
                choices.append((value, value))
            for v, label in choices:
                e.addItem(label, v)
            e.setCurrentIndex(max(0, e.findData(value or "")))
            e.currentIndexChanged.connect(lambda _i, e=e: cb(e.currentData()))
        self.editors[key] = e
        self.lay.addRow(self._label(key, form_prop), e)

    @staticmethod
    def _preview(v) -> str:
        s = (v or "").strip().splitlines()
        return (s[0][:40] + (" …" if len(s) > 1 or len(s[0]) > 40 else "")) if s else "…"

    # ---------------------------------------------------------------
    def _set(self, key: str, value, form_prop: bool) -> None:
        cv = self.canvas
        if cv is None:
            return
        if form_prop:
            form: Form = cv.form
            if getattr(form, key) == value:
                return
            cv.push_undo()
            setattr(form, key, value)
            if key in ("width", "height", "bgcolor", "table"):
                cv.rebuild()
            self._sel_key = None
            self.refresh()
            self.modified.emit()
            return
        if not cv.selected:
            return
        if key == "name":
            c = cv.selected[0]
            value = value.strip()
            if value == c.name:
                return
            if not valid_ident(value) or cv.form.component(value):
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.warning(self, tr("warning"), tr("invalid_name") if not valid_ident(value) else tr("name_exists"))
                self._sel_key = None
                self.refresh()
                return
            cv.push_undo()
            old = c.name
            for other in cv.form.components:
                for pk in ("target_grid", "search_edit", "master_grid"):
                    if other.props.get(pk) == old:
                        other.props[pk] = value
            w = cv.previews.pop(old, None)
            if w:
                w.deleteLater()
            c.name = value
            cv.refresh_component(c)
            self._sel_key = None
            self.refresh()
            self.modified.emit()
            return
        cv.push_undo()
        rebuild_panel = key in ("table", "action")
        for c in cv.selected:
            if key in ("x", "y", "w", "h"):
                setattr(c, key, int(value))
                if c.type == "Image" and key in ("w", "h"):
                    cv.refresh_component(c)
            else:
                if value in ("", None) and key not in DEFAULTS:
                    c.props.pop(key, None)
                else:
                    c.props[key] = value
                cv.refresh_component(c)
        cv.sync_geometry()
        if rebuild_panel or key in ("color", "bgcolor", "sql", "script", "on_select"):
            self._sel_key = None
            self.refresh()
        self.modified.emit()

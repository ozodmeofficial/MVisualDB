"""Komponentlardan haqiqiy Qt vidjetlarini yaratish (dizayner va runtime uchun umumiy)."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QWidget, QLabel, QLineEdit, QPlainTextEdit, QDoubleSpinBox, QDateEdit, QCheckBox,
    QComboBox, QPushButton, QTableWidget, QGroupBox, QAbstractItemView, QHeaderView,
)

from .model import Component, Project

NULL_DATE = QDate(1900, 1, 1)

ALIGN = {
    "left": Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
    "center": Qt.AlignmentFlag.AlignCenter,
    "right": Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
}


def resolve_path(project: Project, path: str) -> str:
    if not path:
        return ""
    if os.path.isabs(path):
        return path
    base = os.path.dirname(project.path) if project.path else os.getcwd()
    return os.path.join(base, path)


def make_widget(comp: Component, project: Project, parent: QWidget, design: bool = False) -> QWidget:
    t = comp.type
    p = comp.p
    if t == "Label":
        w = QLabel(p("text", comp.name) if not p("field") and not p("sql") else (p("text") or f"[{p('field') or 'SQL'}]"), parent)
        w.setAlignment(ALIGN.get(p("align", "left"), ALIGN["left"]))
        w.setWordWrap(bool(p("wrap", False)))
    elif t == "Edit":
        w = QLineEdit(parent)
        if p("placeholder"):
            w.setPlaceholderText(p("placeholder"))
        if p("password", False):
            w.setEchoMode(QLineEdit.EchoMode.Password)
        if p("mask"):
            w.setInputMask(p("mask"))
        w.setReadOnly(bool(p("readonly", False)))
        if design and p("field"):
            w.setPlaceholderText(f"[{p('field')}]")
    elif t == "Memo":
        w = QPlainTextEdit(parent)
        w.setReadOnly(bool(p("readonly", False)))
        if design and p("field"):
            w.setPlaceholderText(f"[{p('field')}]")
    elif t == "Number":
        w = QDoubleSpinBox(parent)
        try:
            w.setDecimals(int(p("decimals", 0) or 0))
            w.setMinimum(float(p("min", -1e12) if p("min", "") != "" else -1e12))
            w.setMaximum(float(p("max", 1e12) if p("max", "") != "" else 1e12))
        except (TypeError, ValueError):
            pass
        w.setGroupSeparatorShown(True)
        w.setReadOnly(bool(p("readonly", False)))
    elif t == "Date":
        w = QDateEdit(parent)
        w.setCalendarPopup(True)
        w.setDisplayFormat(p("format", "dd.MM.yyyy") or "dd.MM.yyyy")
        w.setMinimumDate(NULL_DATE)
        w.setSpecialValueText(" ")
        w.setDate(QDate.currentDate() if (design or p("default_today", False)) else NULL_DATE)
        w.setReadOnly(bool(p("readonly", False)))
    elif t == "CheckBox":
        w = QCheckBox(p("text", comp.name), parent)
    elif t == "ComboBox":
        w = QComboBox(parent)
        items = [s for s in str(p("items", "")).split(";") if s.strip()]
        if items:
            w.addItems([s.strip() for s in items])
            w.setEditable(bool(p("editable", False)))
        elif design and p("field"):
            w.addItem(f"[{p('field')}]")
    elif t == "Button":
        w = QPushButton(p("text", comp.name), parent)
        w.setCursor(Qt.CursorShape.PointingHandCursor)
    elif t == "Grid":
        w = QTableWidget(parent)
        w.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        w.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        w.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        w.setAlternatingRowColors(True)
        w.verticalHeader().setDefaultSectionSize(24)
        w.horizontalHeader().setStretchLastSection(True)
        w.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        if design:
            tbl = project.table(p("table"))
            heads = []
            if p("sql"):
                heads = ["SQL"]
            elif tbl:
                cols = [c.strip() for c in str(p("columns", "")).split(",") if c.strip()]
                flds = [tbl.field(c) for c in cols if tbl.field(c)] if cols else tbl.fields
                heads = [f.label for f in flds]
            w.setColumnCount(max(1, len(heads)))
            w.setHorizontalHeaderLabels(heads or [comp.name])
            w.setRowCount(3)
    elif t == "GroupBox":
        w = QGroupBox(p("text", comp.name), parent)
    elif t == "Image":
        w = QLabel(parent)
        w.setAlignment(Qt.AlignmentFlag.AlignCenter)
        path = resolve_path(project, p("image"))
        pm = QPixmap(path) if path and os.path.exists(path) else QPixmap()
        if not pm.isNull():
            w.setPixmap(pm.scaled(comp.w, comp.h, Qt.AspectRatioMode.KeepAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation))
        else:
            w.setText("🖼" if design else "")
            w.setStyleSheet("border:1px dashed #999;" if design else "")
    else:
        w = QLabel(f"? {t}", parent)
    w.setObjectName(comp.name)
    w.setGeometry(comp.x, comp.y, comp.w, comp.h)
    apply_style(comp, w)
    if not design:
        w.setVisible(bool(p("visible", True)))
        w.setEnabled(bool(p("enabled", True)))
    if p("tooltip"):
        w.setToolTip(p("tooltip"))
    return w


def apply_style(comp: Component, w: QWidget) -> None:
    p = comp.p
    f = w.font()
    try:
        fs = int(p("font_size", 0) or 0)
    except (TypeError, ValueError):
        fs = 0
    if fs > 0:
        f.setPointSize(fs)
    f.setBold(bool(p("bold", False)))
    w.setFont(f)
    css = []
    if p("color"):
        css.append(f"color: {p('color')};")
    if p("bgcolor"):
        css.append(f"background-color: {p('bgcolor')};")
    if css and comp.type != "Image":
        w.setStyleSheet(f"#{comp.name} {{ {' '.join(css)} }}")

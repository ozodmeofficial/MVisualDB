"""Forma dizayneri kanvasi: sudrab tashlash, surish, o'lchamini o'zgartirish, tanlash."""
from __future__ import annotations

import copy
import json

from PySide6.QtCore import Qt, QRect, QPoint, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QBrush, QKeySequence
from PySide6.QtWidgets import QWidget, QApplication, QMenu

from .i18n import tr
from .model import Component, Form, Project, DEFAULT_SIZES, form_to_dict, form_from_dict
from .widgets import make_widget

MIME = "application/x-qvisualdb-component"
GRID = 8
HANDLE = 7


def snap(v: int) -> int:
    return int(round(v / GRID) * GRID)


class Overlay(QWidget):
    """Tanlov ramkalari va dastaklarni chizuvchi shaffof qatlam."""

    def __init__(self, canvas: "DesignCanvas"):
        super().__init__(canvas)
        self.canvas = canvas
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        cv = self.canvas
        if cv.rubber is not None:
            p.setPen(QPen(QColor(0, 120, 215), 1, Qt.PenStyle.DashLine))
            p.setBrush(QColor(0, 120, 215, 30))
            p.drawRect(cv.rubber.normalized())
        for c in cv.selected:
            r = QRect(c.x, c.y, c.w, c.h)
            p.setPen(QPen(QColor(0, 120, 215), 1, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(r.adjusted(-1, -1, 0, 0))
            if len(cv.selected) == 1:
                p.setPen(QPen(QColor(0, 0, 0), 1))
                p.setBrush(QBrush(QColor(0, 120, 215)))
                for h in cv.handle_rects(c).values():
                    p.drawRect(h)
        # forma o'lchami dastagi
        p.setPen(QPen(QColor(120, 120, 120)))
        p.setBrush(QColor(200, 200, 200))
        p.drawRect(cv.form_handle())
        p.end()


class DesignCanvas(QWidget):
    selectionChanged = Signal()
    changed = Signal()  # tuzilma o'zgardi (undo uchun oldin push qilinadi)

    def __init__(self, project: Project, form: Form, parent=None):
        super().__init__(parent)
        self.project = project
        self.form = form
        self.selected: list[Component] = []
        self.previews: dict[str, QWidget] = {}
        self.undo_stack: list[dict] = []
        self.redo_stack: list[dict] = []
        self.rubber: QRect | None = None
        self._drag = None  # ("move"/"resize"/"rubber"/"form", data)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAutoFillBackground(True)
        self.overlay = Overlay(self)
        self.rebuild()

    # ---------------- qurish ----------------
    def rebuild(self) -> None:
        for w in self.previews.values():
            w.deleteLater()
        self.previews.clear()
        self.setFixedSize(self.form.width + 12, self.form.height + 12)
        pal = self.palette()
        pal.setColor(self.backgroundRole(), QColor(self.form.bgcolor) if self.form.bgcolor else QColor(240, 240, 240))
        self.setPalette(pal)
        for c in self.form.components:
            self._add_preview(c)
        names = {c.name for c in self.form.components}
        self.selected = [c for c in self.selected if c.name in names and c in self.form.components]
        self.overlay.setGeometry(0, 0, self.width(), self.height())
        self.overlay.raise_()
        self.overlay.update()

    def _add_preview(self, c: Component) -> None:
        w = make_widget(c, self.project, self, design=True)
        w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        w.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        w.show()
        self.previews[c.name] = w
        if c.type in ("GroupBox", "Image"):
            w.lower()

    def refresh_component(self, c: Component) -> None:
        old = self.previews.pop(c.name, None)
        if old:
            old.deleteLater()
        self._add_preview(c)
        self._restack()

    def _restack(self) -> None:
        for c in self.form.components:
            w = self.previews.get(c.name)
            if w:
                w.raise_()
        for c in self.form.components:
            if c.type in ("GroupBox", "Image") and c.name in self.previews:
                self.previews[c.name].lower()
        self.overlay.raise_()
        self.overlay.update()

    def sync_geometry(self) -> None:
        for c in self.form.components:
            w = self.previews.get(c.name)
            if w:
                w.setGeometry(c.x, c.y, c.w, c.h)
        self.overlay.update()

    # ---------------- undo ----------------
    def push_undo(self) -> None:
        self.undo_stack.append(form_to_dict(self.form))
        if len(self.undo_stack) > 100:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def _restore(self, d: dict) -> None:
        sel = [c.name for c in self.selected]
        nf = form_from_dict(d)
        self.form.__dict__.update(nf.__dict__)
        self.selected = [c for c in self.form.components if c.name in sel]
        self.rebuild()
        self.selectionChanged.emit()
        self.changed.emit()

    def undo(self) -> None:
        if self.undo_stack:
            self.redo_stack.append(form_to_dict(self.form))
            self._restore(self.undo_stack.pop())

    def redo(self) -> None:
        if self.redo_stack:
            self.undo_stack.append(form_to_dict(self.form))
            self._restore(self.redo_stack.pop())

    # ---------------- geometriya ----------------
    def handle_rects(self, c: Component) -> dict[str, QRect]:
        x, y, w, h = c.x, c.y, c.w, c.h
        s = HANDLE
        pts = {
            "tl": (x, y), "t": (x + w // 2, y), "tr": (x + w, y),
            "l": (x, y + h // 2), "r": (x + w, y + h // 2),
            "bl": (x, y + h), "b": (x + w // 2, y + h), "br": (x + w, y + h),
        }
        return {k: QRect(px - s // 2, py - s // 2, s, s) for k, (px, py) in pts.items()}

    def form_handle(self) -> QRect:
        return QRect(self.form.width - 2, self.form.height - 2, 10, 10)

    def comp_at(self, pos: QPoint) -> Component | None:
        hit = None
        for c in self.form.components:  # oxirgisi eng ustda
            if QRect(c.x, c.y, c.w, c.h).contains(pos):
                if hit is None or not (c.type in ("GroupBox", "Image") and hit.type not in ("GroupBox", "Image")):
                    hit = c
        # GroupBox ichidagi elementlar ustunlik qiladi
        inner = [c for c in self.form.components if c.type not in ("GroupBox", "Image")
                 and QRect(c.x, c.y, c.w, c.h).contains(pos)]
        return inner[-1] if inner else hit

    # ---------------- sichqoncha ----------------
    def mousePressEvent(self, ev) -> None:
        self.setFocus()
        pos = ev.position().toPoint()
        if ev.button() == Qt.MouseButton.RightButton:
            c = self.comp_at(pos)
            if c and c not in self.selected:
                self.selected = [c]
                self.selectionChanged.emit()
                self.overlay.update()
            self._context_menu(ev.globalPosition().toPoint())
            return
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        if self.form_handle().contains(pos):
            self.push_undo()
            self._drag = ("form", pos)
            return
        if len(self.selected) == 1:
            for k, r in self.handle_rects(self.selected[0]).items():
                if r.adjusted(-2, -2, 2, 2).contains(pos):
                    self.push_undo()
                    c = self.selected[0]
                    self._drag = ("resize", k, pos, (c.x, c.y, c.w, c.h))
                    return
        c = self.comp_at(pos)
        ctrl = bool(ev.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier))
        if c is None:
            if not ctrl:
                self.selected = []
            self._drag = ("rubber", pos)
            self.rubber = QRect(pos, pos)
        else:
            if ctrl:
                if c in self.selected:
                    self.selected.remove(c)
                else:
                    self.selected.append(c)
            elif c not in self.selected:
                self.selected = [c]
            self.push_undo()
            self._drag = ("move", pos, {x.name: (x.x, x.y) for x in self.selected}, False)
        self.selectionChanged.emit()
        self.overlay.update()

    def mouseMoveEvent(self, ev) -> None:
        pos = ev.position().toPoint()
        if not self._drag:
            self._update_cursor(pos)
            return
        kind = self._drag[0]
        free = bool(ev.modifiers() & Qt.KeyboardModifier.AltModifier)
        sn = (lambda v: v) if free else snap
        if kind == "move":
            _, start, orig, _moved = self._drag
            d = pos - start
            if abs(d.x()) + abs(d.y()) < 3 and not _moved:
                return
            self._drag = ("move", start, orig, True)
            for c in self.selected:
                ox, oy = orig[c.name]
                c.x = max(0, min(self.form.width - 10, sn(ox + d.x())))
                c.y = max(0, min(self.form.height - 10, sn(oy + d.y())))
            self.sync_geometry()
            self.selectionChanged.emit()
        elif kind == "resize":
            _, k, start, (ox, oy, ow, oh) = self._drag
            d = pos - start
            c = self.selected[0]
            x, y, w, h = ox, oy, ow, oh
            if "l" in k:
                x = sn(ox + d.x()); w = ow + (ox - x)
            if "r" in k:
                w = sn(ox + ow + d.x()) - ox
            if k in ("t", "tl", "tr"):
                y = sn(oy + d.y()); h = oh + (oy - y)
            if k in ("b", "bl", "br"):
                h = sn(oy + oh + d.y()) - oy
            if w >= 10 and x >= 0:
                c.x, c.w = x, w
            if h >= 10 and y >= 0:
                c.y, c.h = y, h
            self.sync_geometry()
            if c.type == "Image":
                self.refresh_component(c)
            self.selectionChanged.emit()
        elif kind == "rubber":
            self.rubber = QRect(self._drag[1], pos)
            self.overlay.update()
        elif kind == "form":
            self.form.width = max(150, snap(pos.x()))
            self.form.height = max(100, snap(pos.y()))
            self.setFixedSize(self.form.width + 12, self.form.height + 12)
            self.overlay.setGeometry(0, 0, self.width(), self.height())
            self.overlay.update()
            self.selectionChanged.emit()

    def mouseReleaseEvent(self, ev) -> None:
        if not self._drag:
            return
        kind = self._drag[0]
        if kind == "rubber" and self.rubber is not None:
            r = self.rubber.normalized()
            if r.width() > 3 and r.height() > 3:
                for c in self.form.components:
                    if r.intersects(QRect(c.x, c.y, c.w, c.h)) and c not in self.selected:
                        self.selected.append(c)
            self.rubber = None
            self.selectionChanged.emit()
        elif kind == "move" and not self._drag[3]:
            self.undo_stack.pop() if self.undo_stack else None  # harakat bo'lmadi
        else:
            self.changed.emit()
        self._drag = None
        self.overlay.update()

    def mouseDoubleClickEvent(self, ev) -> None:
        c = self.comp_at(ev.position().toPoint())
        win = self.window()
        if c and hasattr(win, "focus_property"):
            key = "text" if c.type in ("Label", "Button", "CheckBox", "GroupBox") else "field"
            if c.type == "Grid":
                key = "table"
            win.focus_property(key)

    def _update_cursor(self, pos: QPoint) -> None:
        cur = Qt.CursorShape.ArrowCursor
        if self.form_handle().contains(pos):
            cur = Qt.CursorShape.SizeFDiagCursor
        elif len(self.selected) == 1:
            m = {"tl": Qt.CursorShape.SizeFDiagCursor, "br": Qt.CursorShape.SizeFDiagCursor,
                 "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor,
                 "t": Qt.CursorShape.SizeVerCursor, "b": Qt.CursorShape.SizeVerCursor,
                 "l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor}
            for k, r in self.handle_rects(self.selected[0]).items():
                if r.adjusted(-2, -2, 2, 2).contains(pos):
                    cur = m[k]
                    break
            else:
                if self.comp_at(pos) in self.selected:
                    cur = Qt.CursorShape.SizeAllCursor
        self.setCursor(cur)

    # ---------------- sudrab tashlash ----------------
    def dragEnterEvent(self, ev) -> None:
        if ev.mimeData().hasFormat(MIME):
            ev.acceptProposedAction()

    def dragMoveEvent(self, ev) -> None:
        if ev.mimeData().hasFormat(MIME):
            ev.acceptProposedAction()

    def dropEvent(self, ev) -> None:
        if not ev.mimeData().hasFormat(MIME):
            return
        ctype = bytes(ev.mimeData().data(MIME)).decode()
        pos = ev.position().toPoint()
        self.add_component(ctype, snap(pos.x()), snap(pos.y()))
        ev.acceptProposedAction()

    def add_component(self, ctype: str, x: int = 16, y: int = 16, props: dict | None = None) -> Component:
        self.push_undo()
        w, h = DEFAULT_SIZES.get(ctype, (100, 26))
        prefix = {"Label": "Label", "Edit": "Edit", "Memo": "Memo", "Number": "Number", "Date": "Date",
                  "CheckBox": "Check", "ComboBox": "Combo", "Button": "Button", "Grid": "Grid",
                  "GroupBox": "Group", "Image": "Image"}.get(ctype, ctype)
        name = self.form.unique_name(prefix)
        default_props = {"Label": {"text": name}, "Button": {"text": name, "action": "none"},
                         "CheckBox": {"text": name}, "GroupBox": {"text": name}}.get(ctype, {})
        c = Component(ctype, name, max(0, x), max(0, y), w, h, dict(props or default_props))
        if c.x + c.w > self.form.width:
            c.x = max(0, self.form.width - c.w)
        if c.y + c.h > self.form.height:
            c.y = max(0, self.form.height - c.h)
        self.form.components.append(c)
        self._add_preview(c)
        self._restack()
        self.selected = [c]
        self.selectionChanged.emit()
        self.changed.emit()
        self.setFocus()
        return c

    # ---------------- tahrirlash amallari ----------------
    def delete_selected(self) -> None:
        if not self.selected:
            return
        self.push_undo()
        for c in self.selected:
            self.form.components.remove(c)
            w = self.previews.pop(c.name, None)
            if w:
                w.deleteLater()
        self.selected = []
        self.overlay.update()
        self.selectionChanged.emit()
        self.changed.emit()

    def copy_selected(self) -> None:
        if self.selected:
            data = json.dumps([c.__dict__ for c in self.selected], ensure_ascii=False)
            QApplication.clipboard().setText("QVDB:" + data)

    def paste(self) -> None:
        txt = QApplication.clipboard().text()
        if not txt.startswith("QVDB:"):
            return
        try:
            items = json.loads(txt[5:])
        except ValueError:
            return
        self.push_undo()
        new = []
        for d in items:
            c = Component(**d)
            base = "".join(ch for ch in c.name if not ch.isdigit()) or c.type
            c.name = self.form.unique_name(base)
            c.x += GRID * 2
            c.y += GRID * 2
            c.props = copy.deepcopy(c.props)
            self.form.components.append(c)
            self._add_preview(c)
            new.append(c)
        self._restack()
        self.selected = new
        self.selectionChanged.emit()
        self.changed.emit()

    def duplicate(self) -> None:
        self.copy_selected()
        self.paste()

    def select_all(self) -> None:
        self.selected = list(self.form.components)
        self.overlay.update()
        self.selectionChanged.emit()

    def bring_front(self) -> None:
        if not self.selected:
            return
        self.push_undo()
        for c in self.selected:
            self.form.components.remove(c)
            self.form.components.append(c)
        self._restack()
        self.changed.emit()

    def send_back(self) -> None:
        if not self.selected:
            return
        self.push_undo()
        for c in reversed(self.selected):
            self.form.components.remove(c)
            self.form.components.insert(0, c)
        self._restack()
        self.changed.emit()

    def align(self, mode: str) -> None:
        if len(self.selected) < 2:
            return
        self.push_undo()
        first = self.selected[0]
        for c in self.selected[1:]:
            if mode == "left":
                c.x = first.x
            elif mode == "top":
                c.y = first.y
            elif mode == "size":
                c.w, c.h = first.w, first.h
        for c in self.selected:
            if c.type == "Image":
                self.refresh_component(c)
        self.sync_geometry()
        self.selectionChanged.emit()
        self.changed.emit()

    def keyPressEvent(self, ev) -> None:
        k = ev.key()
        if k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_selected()
            return
        arrows = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}
        if k in arrows and self.selected:
            dx, dy = arrows[k]
            step = 1 if ev.modifiers() & Qt.KeyboardModifier.ControlModifier else GRID
            self.push_undo()
            for c in self.selected:
                if ev.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    c.w = max(10, c.w + dx * step)
                    c.h = max(10, c.h + dy * step)
                else:
                    c.x = max(0, c.x + dx * step)
                    c.y = max(0, c.y + dy * step)
            self.sync_geometry()
            self.selectionChanged.emit()
            self.changed.emit()
            return
        if ev.matches(QKeySequence.StandardKey.SelectAll):
            self.select_all()
            return
        super().keyPressEvent(ev)

    def _context_menu(self, gpos: QPoint) -> None:
        m = QMenu(self)
        has = bool(self.selected)
        for text, fn, en in [
            (tr("copy"), self.copy_selected, has), (tr("paste"), self.paste, True),
            (tr("duplicate"), self.duplicate, has), (tr("delete"), self.delete_selected, has),
            None,
            (tr("bring_front"), self.bring_front, has), (tr("send_back"), self.send_back, has),
            None,
            (tr("align_left"), lambda: self.align("left"), len(self.selected) > 1),
            (tr("align_top"), lambda: self.align("top"), len(self.selected) > 1),
            (tr("same_size"), lambda: self.align("size"), len(self.selected) > 1),
            None,
            (tr("select_all"), self.select_all, True),
        ]:
            if text is None:
                m.addSeparator()
                continue
            a = m.addAction(text)
            a.setEnabled(en)
            a.triggered.connect(fn)
        m.exec(gpos)

    def paintEvent(self, ev) -> None:
        super().paintEvent(ev)
        p = QPainter(self)
        p.setPen(QColor(0, 0, 0, 40))
        for x in range(0, self.form.width, GRID * 2):
            for y in range(0, self.form.height, GRID * 2):
                p.drawPoint(x, y)
        p.setPen(QPen(QColor(150, 150, 150), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(0, 0, self.form.width, self.form.height)
        p.end()

    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        self.overlay.setGeometry(0, 0, self.width(), self.height())

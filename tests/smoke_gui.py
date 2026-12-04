"""GUI smoke test (offscreen). CI'da .exe yig'ishdan oldin ishga tushiriladi.
   QT_QPA_PLATFORM=offscreen python tests/smoke_gui.py
"""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import Qt, QPoint, QSettings
from PySide6.QtWidgets import QApplication, QMessageBox, QDialog
from PySide6.QtTest import QTest

app = QApplication(sys.argv)
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
TMP = tempfile.mkdtemp()
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, TMP)

messages = []
def _box(*a, **k):
    messages.append(a[2] if len(a) > 2 else "")
    return QMessageBox.StandardButton.Yes
for n in ("information", "warning", "critical", "question"):
    setattr(QMessageBox, n, staticmethod(_box))
QDialog.exec = lambda self: QDialog.DialogCode.Rejected  # bloklovchi dialoglarni o'chirish

from app.designer import MainWindow
from app.model import sample_project, COMPONENT_TYPES
from app.dialogs import TableEditorDialog, SqlConsole, DataBrowser, SettingsDialog, ExportDialog
from app.runtime import Runtime
from app.exporter import export_app
from app.database import Database
from app.model import Project
from app import i18n

def check(cond, msg):
    if not cond:
        print("FAIL:", msg, "| messages:", messages[-3:])
        sys.exit(1)
    print("ok -", msg)

w = MainWindow()
w.show()
path = os.path.join(TMP, "proj", "Sample.mvdproj")
w._set_project(sample_project(), path, new=True)
check(w.project is not None and w.db is not None, "project opened")
for f in w.project.forms:
    w.open_form_tab(f.name)
check(len(w.canvases) == 4, "all form tabs opened")

# Dizayner amallari
w.open_form_tab("MainForm")
cv = w.current_canvas()
n0 = len(cv.form.components)
for t in COMPONENT_TYPES:
    cv.add_component(t, 40, 40)
check(len(cv.form.components) == n0 + len(COMPONENT_TYPES), "components added")
w.props.refresh()
w.props._set("text", "Salom", False)
check(cv.selected[0].props.get("text") == "Salom", "property set")
cv.undo(); cv.redo()
cv.select_all(); w.props.refresh(); cv.align("left")
cv.selected = [cv.form.components[-1]]
cv.copy_selected(); cv.paste()
check(len(cv.form.components) == n0 + len(COMPONENT_TYPES) + 1, "copy/paste")
cv.select_all(); cv.delete_selected()
check(len(cv.form.components) == 0, "delete all")
cv.undo()
check(len(cv.form.components) == n0 + len(COMPONENT_TYPES) + 1, "undo delete")
# sichqoncha bilan surish
c = cv.form.component("btnNew")
x0 = c.x
from PySide6.QtCore import QEvent, QPointF
from PySide6.QtGui import QMouseEvent
def mouse(kind, pt, buttons):
    lp = QPointF(pt)
    ev = QMouseEvent(kind, lp, QPointF(cv.mapToGlobal(pt)), Qt.MouseButton.LeftButton if kind != QEvent.Type.MouseMove else Qt.MouseButton.NoButton,
                     buttons, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(cv, ev)
L = Qt.MouseButton.LeftButton
mouse(QEvent.Type.MouseButtonPress, QPoint(c.x + 5, c.y + 5), L)
mouse(QEvent.Type.MouseMove, QPoint(c.x + 25, c.y + 5), L)
mouse(QEvent.Type.MouseMove, QPoint(c.x + 45, c.y + 5), L)
mouse(QEvent.Type.MouseButtonRelease, QPoint(c.x + 45, c.y + 5), Qt.MouseButton.NoButton)
check(c.x != x0, f"mouse drag moved component {x0}->{c.x}")
# formani qayta tiklash: namunaviy loyiha bilan ishlash uchun keraksizlarini o'chiramiz
cv.form.components = sample_project().form("MainForm").components
cv.rebuild()
w.props._sel_key = None; w.props.refresh()
# form props
cv.selected = []; w.props._sel_key = None; w.props.refresh()
w.props._set("title", "Test", True)
check(cv.form.title == "Test", "form property")

# Til
for lang in ("ru", "en", "uz"):
    w.change_lang(lang)
check(True, "language switch")

# Jadval muharriri
d = TableEditorDialog(w.project, w.project.table("Clients"), w)
d.add_row()
d.grid.item(d.grid.rowCount() - 1, 0).setText("email")
d.ed_name.setText("Clients")
d.accept_check()
check(d.result() == QDialog.DialogCode.Accepted and d.table.field("email"), "table editor")
w.project.tables[1] = d.table
w._sync_db()
check("email" in w.db._columns("Clients"), "db column added")
SettingsDialog(w.project, w).apply()
ExportDialog(w.project, w)
sc = SqlConsole(w.db, w); sc.ed.setPlainText("select 1 as a, 'x' as b"); sc.run()
check(sc.res.rowCount() == 1, "sql console")
DataBrowser(w.db, w.project, w.project.table("Cities"), w)

# Runtime
w.run_project()
rt = w.rt
check(rt and rt.windows, "runtime started")
main = rt.windows[0]
cities = rt.open_form("CitiesForm")
cities.set_value("edCity", "Toshkent")
cities.do_action("btnAdd")
check(w.db.scalar("select count(*) from Cities") == 1, "script action inserted city")
main.do_action("btnNew")
cf = rt.form_window("ClientForm")
check(cf is not None, "client form opened")
cf.set_value("edName", "Ali Valiyev")
cf.set_value("edPhone", "+998901234567")
cf.set_value("cbCity", 1)
cf.set_value("dtBirth", "1995-03-08")
cf.set_value("chVip", 1)
check(cf.save(), "save record")
check(w.db.scalar("select fullname from Clients") == "Ali Valiyev", "record in db")
check(w.db.scalar("select city from Clients") == 1, "lookup saved")
check(main.w["gridClients"].rowCount() == 1, "grid refreshed")
check(main.selected_id("gridClients") == 1, "grid selection")
main.do_action("btnNewOrder")
of = rt.form_window("OrderForm")
of.set_value("edProd", "Kompyuter"); of.set_value("nmAmount", 1234.5)
check(of.save(), "order saved with master link")
check(w.db.scalar("select client from Orders") == 1, "order linked to client")
check(main.w["gridOrders"].rowCount() == 1, "detail grid")
main.w["edSearch"].setText("zzz")
check(main.w["gridClients"].rowCount() == 0, "search filter")
main.w["edSearch"].setText("vali")
check(main.w["gridClients"].rowCount() == 1, "search filter 2")
check("1" in main.w["lblCount"].text(), "sql label")
main.do_action("btnEdit")
ef = rt.form_window("ClientForm")
check(ef and ef.record_id == 1 and ef.value("edName") == "Ali Valiyev", "edit form loads record")
ef.close()
# majburiy maydon tekshiruvi
main.do_action("btnNew")
nf = rt.form_window("ClientForm")
check(not nf.save(), "required validation")
nf.close()
main.resize(1100, 800)
check(main.w["gridClients"].width() > 876, "anchors")
main._grid_data("gridClients")
main.do_action("btnDelOrder")
check(w.db.scalar("select count(*) from Orders") == 0, "delete record")
rt.close_all()

# Eksport
w.save_project()
res = export_app(w.project, os.path.join(TMP, "dist"), "MyApp", True, True, "")
for fn in ("app.mvdproj", "data.sqlite", "runtime.json", "setup.iss"):
    check(os.path.exists(os.path.join(res["dir"], fn)), "export " + fn)
p2 = Project.load(os.path.join(res["dir"], "app.mvdproj"))
db2 = Database(os.path.join(res["dir"], "data.sqlite"))
check(db2.scalar("select count(*) from Clients") == 1, "exported data")
rt2 = Runtime(p2, db2, standalone=False)
check(rt2.start() is not None, "exported project runs")
rt2.close_all(); db2.close()

w.modified = False
w.close()
print("\nGUI SMOKE TEST: ALL OK")

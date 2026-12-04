"""Loyiha modeli: jadvallar, maydonlar, formalar, komponentlar. JSON (.mvdproj) formatida saqlanadi."""
from __future__ import annotations

import copy
import json
import os
import re
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any

PROJECT_EXT = ".mvdproj"
FORMAT_VERSION = 1

# Maydon turlari -> SQLite turi
FIELD_TYPES = {
    "text": "TEXT",
    "memo": "TEXT",
    "integer": "INTEGER",
    "real": "REAL",
    "currency": "REAL",
    "boolean": "INTEGER",
    "date": "TEXT",
    "datetime": "TEXT",
    "lookup": "INTEGER",
}

# Komponent turlari
COMPONENT_TYPES = [
    "Label", "Edit", "Memo", "Number", "Date", "CheckBox", "ComboBox",
    "Button", "Grid", "GroupBox", "Image",
]

DATA_COMPONENTS = {"Edit", "Memo", "Number", "Date", "CheckBox", "ComboBox", "Label"}

BUTTON_ACTIONS = [
    "none", "open_form", "new_record", "edit_record", "save_record",
    "delete_record", "close_form", "refresh", "print_grid", "export_csv",
    "run_sql", "show_message", "script", "quit",
]

DEFAULT_SIZES = {
    "Label": (120, 24), "Edit": (200, 26), "Memo": (240, 90), "Number": (120, 26),
    "Date": (140, 26), "CheckBox": (160, 24), "ComboBox": (200, 26),
    "Button": (120, 32), "Grid": (420, 220), "GroupBox": (260, 160), "Image": (160, 120),
}

IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def new_uid() -> str:
    return uuid.uuid4().hex[:12]


def valid_ident(name: str) -> bool:
    return bool(IDENT_RE.match(name or "")) and name.lower() != "id" and not name.lower().startswith("_mvdb")


@dataclass
class Field:
    name: str
    type: str = "text"
    caption: str = ""
    required: bool = False
    unique: bool = False
    default: str = ""
    lookup_table: str = ""
    lookup_display: str = ""
    uid: str = field(default_factory=new_uid)

    @property
    def label(self) -> str:
        return self.caption or self.name


@dataclass
class Table:
    name: str
    caption: str = ""
    fields: list[Field] = field(default_factory=list)
    uid: str = field(default_factory=new_uid)

    def field(self, name: str) -> Field | None:
        for f in self.fields:
            if f.name == name:
                return f
        return None

    @property
    def label(self) -> str:
        return self.caption or self.name


@dataclass
class Component:
    type: str
    name: str
    x: int = 10
    y: int = 10
    w: int = 100
    h: int = 26
    props: dict[str, Any] = field(default_factory=dict)

    def p(self, key: str, default: Any = "") -> Any:
        v = self.props.get(key, default)
        return default if v is None else v


@dataclass
class Form:
    name: str
    title: str = ""
    width: int = 640
    height: int = 480
    table: str = ""
    close_on_save: bool = True
    on_show: str = ""
    bgcolor: str = ""
    components: list[Component] = field(default_factory=list)

    def component(self, name: str) -> Component | None:
        for c in self.components:
            if c.name == name:
                return c
        return None

    def unique_name(self, base: str) -> str:
        names = {c.name for c in self.components}
        i = 1
        while f"{base}{i}" in names:
            i += 1
        return f"{base}{i}"


@dataclass
class Project:
    name: str = "Yangi loyiha"
    author: str = ""
    version: str = "1.0"
    language: str = "uz"
    main_form: str = ""
    db_file: str = ""
    tables: list[Table] = field(default_factory=list)
    forms: list[Form] = field(default_factory=list)
    path: str = ""  # saqlanmaydi

    # ---------- qidiruv ----------
    def table(self, name: str) -> Table | None:
        for t in self.tables:
            if t.name == name:
                return t
        return None

    def form(self, name: str) -> Form | None:
        for f in self.forms:
            if f.name == name:
                return f
        return None

    def db_path(self) -> str:
        """Loyiha fayli yonidagi SQLite fayl yo'li."""
        base_dir = os.path.dirname(self.path) if self.path else os.getcwd()
        db = self.db_file or (os.path.splitext(os.path.basename(self.path))[0] + ".sqlite" if self.path else "data.sqlite")
        return db if os.path.isabs(db) else os.path.join(base_dir, db)

    # ---------- tekshirish ----------
    def validate(self) -> list[str]:
        errs: list[str] = []
        seen = set()
        for t in self.tables:
            if not valid_ident(t.name):
                errs.append(f"Table name invalid: {t.name}")
            if t.name.lower() in seen:
                errs.append(f"Duplicate table: {t.name}")
            seen.add(t.name.lower())
            fseen = set()
            for f in t.fields:
                if not valid_ident(f.name):
                    errs.append(f"Field name invalid: {t.name}.{f.name}")
                if f.name.lower() in fseen:
                    errs.append(f"Duplicate field: {t.name}.{f.name}")
                fseen.add(f.name.lower())
                if f.type not in FIELD_TYPES:
                    errs.append(f"Unknown type: {t.name}.{f.name}")
                if f.type == "lookup" and not self.table(f.lookup_table):
                    errs.append(f"Lookup table missing: {t.name}.{f.name}")
        return errs

    # ---------- serializatsiya ----------
    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("path", None)
        d["format"] = FORMAT_VERSION
        return d

    @staticmethod
    def from_dict(d: dict) -> "Project":
        p = Project(
            name=d.get("name", "Project"), author=d.get("author", ""),
            version=d.get("version", "1.0"), language=d.get("language", "uz"),
            main_form=d.get("main_form", ""), db_file=d.get("db_file", ""),
        )
        for td in d.get("tables", []):
            t = Table(name=td["name"], caption=td.get("caption", ""), uid=td.get("uid") or new_uid())
            for fd in td.get("fields", []):
                t.fields.append(Field(**{k: v for k, v in fd.items() if k in Field.__dataclass_fields__}))
            p.tables.append(t)
        for fd in d.get("forms", []):
            comps = [Component(**{k: v for k, v in c.items() if k in Component.__dataclass_fields__})
                     for c in fd.get("components", [])]
            kw = {k: v for k, v in fd.items() if k in Form.__dataclass_fields__ and k != "components"}
            p.forms.append(Form(components=comps, **kw))
        return p

    def save(self, path: str | None = None) -> None:
        if path:
            self.path = path
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    @staticmethod
    def load(path: str) -> "Project":
        with open(path, "r", encoding="utf-8") as fh:
            p = Project.from_dict(json.load(fh))
        p.path = os.path.abspath(path)
        return p

    def clone(self) -> "Project":
        c = copy.deepcopy(self)
        return c


def form_to_dict(f: Form) -> dict:
    return asdict(f)


def form_from_dict(d: dict) -> Form:
    comps = [Component(**c) for c in d.get("components", [])]
    kw = {k: v for k, v in d.items() if k != "components"}
    return Form(components=comps, **kw)


# ---------------- Namuna loyiha ----------------
def sample_project() -> Project:
    """Mijozlar va buyurtmalar bo'yicha tayyor namuna."""
    p = Project(name="Mijozlar bazasi", main_form="MainForm")
    cat = Table("Cities", "Shaharlar", [Field("name", "text", "Shahar", required=True, unique=True)])
    cli = Table("Clients", "Mijozlar", [
        Field("fullname", "text", "F.I.Sh.", required=True),
        Field("phone", "text", "Telefon"),
        Field("city", "lookup", "Shahar", lookup_table="Cities", lookup_display="name"),
        Field("birthday", "date", "Tug'ilgan sana"),
        Field("vip", "boolean", "VIP"),
        Field("note", "memo", "Izoh"),
    ])
    orders = Table("Orders", "Buyurtmalar", [
        Field("client", "lookup", "Mijoz", required=True, lookup_table="Clients", lookup_display="fullname"),
        Field("odate", "date", "Sana"),
        Field("product", "text", "Mahsulot", required=True),
        Field("amount", "currency", "Summa"),
    ])
    p.tables = [cat, cli, orders]

    main = Form("MainForm", "Mijozlar bazasi", 900, 600)
    main.components = [
        Component("Label", "lblSearch", 12, 14, 70, 24, {"text": "Qidirish:"}),
        Component("Edit", "edSearch", 85, 12, 260, 26, {}),
        Component("Button", "btnNew", 360, 10, 110, 30, {"text": "Qo'shish", "action": "new_record", "target_form": "ClientForm", "target_grid": "gridClients"}),
        Component("Button", "btnEdit", 476, 10, 110, 30, {"text": "Tahrirlash", "action": "edit_record", "target_form": "ClientForm", "target_grid": "gridClients"}),
        Component("Button", "btnDel", 592, 10, 110, 30, {"text": "O'chirish", "action": "delete_record", "target_grid": "gridClients"}),
        Component("Button", "btnPrint", 708, 10, 90, 30, {"text": "Chop etish", "action": "print_grid", "target_grid": "gridClients"}),
        Component("Grid", "gridClients", 12, 50, 876, 300, {"table": "Clients", "search_edit": "edSearch", "edit_form": "ClientForm", "anchor_right": True}),
        Component("Label", "lblOrders", 12, 360, 300, 24, {"text": "Tanlangan mijoz buyurtmalari:", "bold": True}),
        Component("Button", "btnNewOrder", 660, 356, 110, 30, {"text": "Buyurtma +", "action": "new_record", "target_form": "OrderForm", "target_grid": "gridOrders"}),
        Component("Button", "btnDelOrder", 776, 356, 112, 30, {"text": "Buyurtma -", "action": "delete_record", "target_grid": "gridOrders"}),
        Component("Grid", "gridOrders", 12, 392, 876, 160, {"table": "Orders", "master_grid": "gridClients", "link_field": "client", "edit_form": "OrderForm", "anchor_right": True, "anchor_bottom": True}),
        Component("Label", "lblCount", 12, 562, 400, 24, {"sql": "SELECT 'Jami mijozlar: ' || COUNT(*) FROM Clients", "stick_bottom": True}),
        Component("Button", "btnCities", 760, 558, 128, 30, {"text": "Shaharlar...", "action": "open_form", "target_form": "CitiesForm", "stick_bottom": True, "stick_right": True}),
    ]
    cf = Form("ClientForm", "Mijoz", 460, 420, table="Clients")
    cf.components = [
        Component("Label", "l1", 16, 16, 120, 24, {"text": "F.I.Sh.:"}),
        Component("Edit", "edName", 140, 14, 290, 26, {"field": "fullname"}),
        Component("Label", "l2", 16, 52, 120, 24, {"text": "Telefon:"}),
        Component("Edit", "edPhone", 140, 50, 290, 26, {"field": "phone", "mask": ""}),
        Component("Label", "l3", 16, 88, 120, 24, {"text": "Shahar:"}),
        Component("ComboBox", "cbCity", 140, 86, 290, 26, {"field": "city"}),
        Component("Label", "l4", 16, 124, 120, 24, {"text": "Tug'ilgan sana:"}),
        Component("Date", "dtBirth", 140, 122, 150, 26, {"field": "birthday"}),
        Component("CheckBox", "chVip", 140, 158, 200, 24, {"field": "vip", "text": "VIP mijoz"}),
        Component("Label", "l5", 16, 192, 120, 24, {"text": "Izoh:"}),
        Component("Memo", "mmNote", 140, 190, 290, 120, {"field": "note"}),
        Component("Button", "btnSave", 200, 330, 110, 32, {"text": "Saqlash", "action": "save_record"}),
        Component("Button", "btnCancel", 320, 330, 110, 32, {"text": "Bekor qilish", "action": "close_form"}),
    ]
    of = Form("OrderForm", "Buyurtma", 420, 260, table="Orders")
    of.components = [
        Component("Label", "l1", 16, 16, 100, 24, {"text": "Mijoz:"}),
        Component("ComboBox", "cbClient", 120, 14, 270, 26, {"field": "client"}),
        Component("Label", "l2", 16, 52, 100, 24, {"text": "Sana:"}),
        Component("Date", "dtDate", 120, 50, 150, 26, {"field": "odate", "default_today": True}),
        Component("Label", "l3", 16, 88, 100, 24, {"text": "Mahsulot:"}),
        Component("Edit", "edProd", 120, 86, 270, 26, {"field": "product"}),
        Component("Label", "l4", 16, 124, 100, 24, {"text": "Summa:"}),
        Component("Number", "nmAmount", 120, 122, 150, 26, {"field": "amount", "decimals": 2, "max": 1e12}),
        Component("Button", "btnSave", 160, 180, 110, 32, {"text": "Saqlash", "action": "save_record"}),
        Component("Button", "btnCancel", 280, 180, 110, 32, {"text": "Bekor qilish", "action": "close_form"}),
    ]
    cities = Form("CitiesForm", "Shaharlar", 420, 380)
    cities.components = [
        Component("Edit", "edCity", 12, 12, 250, 26, {}),
        Component("Button", "btnAdd", 270, 10, 140, 30, {"text": "Qo'shish", "action": "script",
                  "script": "name = form.value('edCity').strip()\nif name:\n    db.insert('Cities', {'name': name})\n    form.set_value('edCity', '')\n    app.refresh_all()\nelse:\n    msg('Shahar nomini kiriting')"}),
        Component("Grid", "gridCities", 12, 48, 398, 280, {"table": "Cities", "anchor_right": True, "anchor_bottom": True}),
        Component("Button", "btnDel", 300, 336, 110, 30, {"text": "O'chirish", "action": "delete_record", "target_grid": "gridCities", "stick_bottom": True, "stick_right": True}),
    ]
    p.forms = [main, cf, of, cities]
    return p

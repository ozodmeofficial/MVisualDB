"""SQLite integratsiyasi: sxemani loyiha bilan sinxronlash va CRUD amallari."""
from __future__ import annotations

import os
import sqlite3
from typing import Any, Iterable

from .model import Project, Table, FIELD_TYPES

META = "_mvdb_meta"


def q(name: str) -> str:
    """Identifikatorni xavfsiz qo'shtirnoqqa olish."""
    return '"' + name.replace('"', '""') + '"'


class DatabaseError(Exception):
    pass


class Database:
    def __init__(self, path: str):
        self.path = path
        d = os.path.dirname(os.path.abspath(path))
        os.makedirs(d, exist_ok=True)
        self.conn = sqlite3.connect(path, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=OFF")
        self.conn.execute(
            f"CREATE TABLE IF NOT EXISTS {META} (uid TEXT PRIMARY KEY, kind TEXT, parent TEXT, name TEXT)")
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Sxema sinxronizatsiyasi (uid orqali nomini o'zgartirish ham qo'llanadi)
    # ------------------------------------------------------------------
    def _existing_tables(self) -> set[str]:
        rows = self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return {r[0] for r in rows}

    def _columns(self, table: str) -> list[str]:
        return [r[1] for r in self.conn.execute(f"PRAGMA table_info({q(table)})").fetchall()]

    def sync(self, project: Project) -> list[str]:
        """Bazani loyiha strukturasiga moslashtiradi. Bajarilgan amallar ro'yxatini qaytaradi."""
        log: list[str] = []
        cur = self.conn.cursor()
        meta = {r["uid"]: dict(r) for r in cur.execute(f"SELECT * FROM {META}").fetchall()}
        existing = self._existing_tables()
        try:
            cur.execute("BEGIN")
            project_tuids = {t.uid for t in project.tables}
            # 1) O'chirilgan jadvallar
            for uid, m in list(meta.items()):
                if m["kind"] == "table" and uid not in project_tuids:
                    if m["name"] in existing:
                        cur.execute(f"DROP TABLE {q(m['name'])}")
                        existing.discard(m["name"])
                        log.append(f"DROP TABLE {m['name']}")
                    cur.execute(f"DELETE FROM {META} WHERE uid=? OR parent=?", (uid, uid))
                    meta = {k: v for k, v in meta.items() if k != uid and v["parent"] != uid}

            for t in project.tables:
                m = meta.get(t.uid)
                # 2) Jadval nomi o'zgargan
                if m and m["name"] != t.name and m["name"] in existing:
                    cur.execute(f"ALTER TABLE {q(m['name'])} RENAME TO {q(t.name)}")
                    existing.discard(m["name"]); existing.add(t.name)
                    log.append(f"RENAME TABLE {m['name']} -> {t.name}")
                # 3) Yangi jadval
                if t.name not in existing:
                    cols = ["id INTEGER PRIMARY KEY AUTOINCREMENT"] + [
                        f"{q(f.name)} {FIELD_TYPES.get(f.type, 'TEXT')}" for f in t.fields]
                    cur.execute(f"CREATE TABLE {q(t.name)} ({', '.join(cols)})")
                    existing.add(t.name)
                    log.append(f"CREATE TABLE {t.name}")
                    cur.execute(f"DELETE FROM {META} WHERE parent=?", (t.uid,))
                    for f in t.fields:
                        cur.execute(f"INSERT OR REPLACE INTO {META} VALUES (?,?,?,?)", (f.uid, "field", t.uid, f.name))
                else:
                    self._sync_columns(cur, t, meta, log)
                cur.execute(f"INSERT OR REPLACE INTO {META} VALUES (?,?,?,?)", (t.uid, "table", "", t.name))
            cur.execute("COMMIT")
        except Exception as e:
            cur.execute("ROLLBACK")
            raise DatabaseError(str(e)) from e
        return log

    def _sync_columns(self, cur, t: Table, meta: dict, log: list[str]) -> None:
        cols = self._columns(t.name)
        fmeta = {uid: m for uid, m in meta.items() if m["kind"] == "field" and m["parent"] == t.uid}
        project_fuids = {f.uid for f in t.fields}
        # o'chirilgan maydonlar
        for uid, m in fmeta.items():
            if uid not in project_fuids:
                if m["name"] in cols:
                    cur.execute(f"ALTER TABLE {q(t.name)} DROP COLUMN {q(m['name'])}")
                    cols.remove(m["name"])
                    log.append(f"DROP COLUMN {t.name}.{m['name']}")
                cur.execute(f"DELETE FROM {META} WHERE uid=?", (uid,))
        for f in t.fields:
            m = fmeta.get(f.uid)
            if m and m["name"] != f.name and m["name"] in cols and f.name not in cols:
                cur.execute(f"ALTER TABLE {q(t.name)} RENAME COLUMN {q(m['name'])} TO {q(f.name)}")
                cols[cols.index(m["name"])] = f.name
                log.append(f"RENAME COLUMN {t.name}.{m['name']} -> {f.name}")
            if f.name not in cols:
                cur.execute(f"ALTER TABLE {q(t.name)} ADD COLUMN {q(f.name)} {FIELD_TYPES.get(f.type, 'TEXT')}")
                cols.append(f.name)
                log.append(f"ADD COLUMN {t.name}.{f.name}")
            cur.execute(f"INSERT OR REPLACE INTO {META} VALUES (?,?,?,?)", (f.uid, "field", t.uid, f.name))

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def query(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        return self.conn.execute(sql, tuple(params)).fetchall()

    def scalar(self, sql: str, params: Iterable[Any] = ()) -> Any:
        r = self.conn.execute(sql, tuple(params)).fetchone()
        return r[0] if r else None

    def execute(self, sql: str, params: Iterable[Any] = ()) -> int:
        cur = self.conn.execute(sql, tuple(params))
        self.conn.commit()
        return cur.rowcount

    def execute_script(self, sql: str) -> tuple[list[str], list[tuple]]:
        """SQL konsol uchun: oxirgi SELECT natijasini qaytaradi."""
        cur = self.conn.cursor()
        statements = [s for s in split_sql(sql) if s.strip()]
        headers: list[str] = []
        rows: list[tuple] = []
        for st in statements:
            cur.execute(st)
            if cur.description:
                headers = [d[0] for d in cur.description]
                rows = [tuple(r) for r in cur.fetchall()]
        self.conn.commit()
        return headers, rows

    def get(self, table: str, rid: int) -> dict | None:
        r = self.conn.execute(f"SELECT * FROM {q(table)} WHERE id=?", (rid,)).fetchone()
        return dict(r) if r else None

    def insert(self, table: str, values: dict) -> int:
        if not values:
            cur = self.conn.execute(f"INSERT INTO {q(table)} DEFAULT VALUES")
        else:
            keys = list(values)
            cur = self.conn.execute(
                f"INSERT INTO {q(table)} ({', '.join(q(k) for k in keys)}) VALUES ({', '.join('?' * len(keys))})",
                [values[k] for k in keys])
        self.conn.commit()
        return int(cur.lastrowid)

    def update(self, table: str, rid: int, values: dict) -> None:
        if not values:
            return
        keys = list(values)
        self.conn.execute(
            f"UPDATE {q(table)} SET {', '.join(q(k) + '=?' for k in keys)} WHERE id=?",
            [values[k] for k in keys] + [rid])
        self.conn.commit()

    def delete(self, table: str, rid: int) -> None:
        self.conn.execute(f"DELETE FROM {q(table)} WHERE id=?", (rid,))
        self.conn.commit()

    def count_refs(self, project: Project, table: str, rid: int) -> int:
        """Boshqa jadvallarda shu yozuvga havolalar soni (o'chirishdan oldin tekshirish)."""
        n = 0
        for t in project.tables:
            for f in t.fields:
                if f.type == "lookup" and f.lookup_table == table:
                    n += self.scalar(f"SELECT COUNT(*) FROM {q(t.name)} WHERE {q(f.name)}=?", (rid,)) or 0
        return n

    def lookup_items(self, project: Project, table: str, display: str) -> list[tuple[int, str]]:
        t = project.table(table)
        if not t:
            return []
        disp = display if t.field(display) else (t.fields[0].name if t.fields else "id")
        rows = self.query(f"SELECT id, {q(disp)} FROM {q(table)} ORDER BY {q(disp)}")
        return [(r[0], "" if r[1] is None else str(r[1])) for r in rows]

    def select_table(self, project: Project, table: str, columns: list[str] | None = None,
                     where: dict | None = None, search: str = "", order: str = "") -> tuple[list[str], list[str], list[list]]:
        """Grid uchun: (maydon nomlari, sarlavhalar, qatorlar[id, ...]). Lookup qiymatlari matnga aylantiriladi."""
        t = project.table(table)
        if not t:
            return [], [], []
        fields = [t.field(c) for c in columns if t.field(c)] if columns else list(t.fields)
        sel = [f"{q(t.name)}.id"]
        joins = []
        for i, f in enumerate(fields):
            if f.type == "lookup" and project.table(f.lookup_table):
                lt = project.table(f.lookup_table)
                disp = f.lookup_display if lt.field(f.lookup_display) else (lt.fields[0].name if lt.fields else "id")
                alias = f"j{i}"
                joins.append(f"LEFT JOIN {q(lt.name)} {alias} ON {alias}.id = {q(t.name)}.{q(f.name)}")
                sel.append(f"{alias}.{q(disp)}")
            else:
                sel.append(f"{q(t.name)}.{q(f.name)}")
        sql = f"SELECT {', '.join(sel)} FROM {q(t.name)} {' '.join(joins)}"
        conds, params = [], []
        for k, v in (where or {}).items():
            conds.append(f"{q(t.name)}.{q(k)} = ?")
            params.append(v)
        if search:
            like = []
            for expr in sel[1:]:
                like.append(f"CAST({expr} AS TEXT) LIKE ?")
                params.append(f"%{search}%")
            if like:
                conds.append("(" + " OR ".join(like) + ")")
        if conds:
            sql += " WHERE " + " AND ".join(conds)
        sql += f" ORDER BY {order}" if order else f" ORDER BY {q(t.name)}.id"
        rows = [list(r) for r in self.conn.execute(sql, params).fetchall()]
        return [f.name for f in fields], [f.label for f in fields], rows


def split_sql(sql: str) -> list[str]:
    """Nuqta-vergul bo'yicha bo'lish (qo'shtirnoq ichidagilarni hisobga olgan holda)."""
    out, buf, quote = [], [], None
    for ch in sql:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
            buf.append(ch)
        elif ch == ";":
            out.append("".join(buf)); buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        out.append("".join(buf))
    return out

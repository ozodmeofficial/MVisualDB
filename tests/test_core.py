import os, sys, tempfile, copy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.model import Project, Table, Field, sample_project
from app.database import Database, split_sql
from app import i18n

def test_all():
    d = tempfile.mkdtemp()
    p = sample_project(); p.save(os.path.join(d, "s.mvdproj"))
    assert not p.validate(), p.validate()
    p2 = Project.load(p.path)
    assert p2.to_dict() == p.to_dict()
    db = Database(p2.db_path()); print(db.sync(p2))
    cid = db.insert("Cities", {"name": "Toshkent"})
    k = db.insert("Clients", {"fullname": "Ali Valiyev", "city": cid, "vip": 1, "birthday": "1990-05-01"})
    db.insert("Orders", {"client": k, "product": "Non", "amount": 1500.5, "odate": "2026-12-01"})
    names, heads, rows = db.select_table(p2, "Clients")
    assert rows[0][3] == "Toshkent", rows
    _,_,r = db.select_table(p2, "Clients", search="vali"); assert len(r)==1
    _,_,r = db.select_table(p2, "Orders", where={"client": k}); assert len(r)==1 and r[0][1]=="Ali Valiyev"
    assert db.count_refs(p2, "Clients", k) == 1
    # rename table + field, add, drop
    t = p2.table("Clients"); t.name = "Customers"
    t.field("phone").name = "tel"
    t.fields.append(Field("email"))
    t.fields = [f for f in t.fields if f.name != "note"]
    for tt in p2.tables:
        for f in tt.fields:
            if f.lookup_table == "Clients": f.lookup_table = "Customers"
    print(db.sync(p2))
    cols = db._columns("Customers")
    assert "tel" in cols and "email" in cols and "note" not in cols and "phone" not in cols, cols
    assert db.scalar("SELECT fullname FROM Customers") == "Ali Valiyev"
    # delete table
    p2.tables = [x for x in p2.tables if x.name != "Orders"]
    print(db.sync(p2)); assert "Orders" not in db._existing_tables()
    # recreate same name new uid
    p2.tables.append(Table("Orders", fields=[Field("x")])); print(db.sync(p2))
    assert db._columns("Orders") == ["id", "x"]
    assert db.sync(p2) == []
    h, rows = db.execute_script("insert into Orders(x) values ('a;b'); select * from Orders")
    assert rows == [(1, "a;b")], rows
    assert split_sql("a;'b;c';d") == ["a", "'b;c'", "d"]
    for lang in ("uz","ru","en"):
        i18n.set_lang(lang); assert i18n.tr("confirm_delete_refs", n=3)
    print("ALL OK")

test_all()

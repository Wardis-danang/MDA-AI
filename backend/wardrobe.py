"""Small local SQLite wardrobe. Not a multi-user or public service."""
import json, os, sqlite3
from pathlib import Path
from contextlib import contextmanager
from uuid import uuid4
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
@contextmanager
def db():
    path=Path(os.environ.get("MDA_WARDROBE_DB",ROOT/"storage"/"wardrobe.sqlite3"))
    path.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(path,timeout=10)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS garments (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
        yield conn
        conn.commit()
    finally: conn.close()

def all_items():
    with db() as c:
        return [json.loads(row[0]) for row in c.execute("SELECT data FROM garments ORDER BY rowid DESC")]

def save(item):
    item={**item,"id":uuid4().hex,"created_at":datetime.now(timezone.utc).isoformat()}
    with db() as c: c.execute("INSERT INTO garments VALUES (?,?)",(item["id"],json.dumps(item)))
    return item

def delete(item_id):
    with db() as c: return c.execute("DELETE FROM garments WHERE id=?",(item_id,)).rowcount>0

def update(item_id,item):
    with db() as c:
        old=c.execute("SELECT data FROM garments WHERE id=?",(item_id,)).fetchone()
        if not old: return None
        saved={**json.loads(old[0]),**item,"id":item_id}
        c.execute("UPDATE garments SET data=? WHERE id=?",(json.dumps(saved),item_id))
        return saved

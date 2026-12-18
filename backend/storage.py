"""Local SQLite storage. Case state and file bytes share one transaction; LangGraph review
checkpoints live in a sibling file because the saver commits its own connection."""
import hashlib
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def path():
    root=Path(os.getenv("LOCALAPPDATA") or Path.home()/".local"/"share")
    return Path(os.getenv("CG_DB_PATH") or root/"CreditGuardAI"/"cases.sqlite3")


def checkpoint_path():
    return path().with_name(path().stem+".checkpoints.sqlite3")


def purge_checkpoints(con):
    """Delete review threads (named '<case id>:<review id>') whose case no longer exists."""
    target=checkpoint_path()
    if not target.exists():
        return
    live={row[0] for row in con.execute("SELECT id FROM cases")}
    with closing(sqlite3.connect(target,timeout=40)) as cp, cp:
        cp.execute("PRAGMA secure_delete=ON")
        cp.create_function("live",1,lambda thread: thread.split(":")[0] in live)
        for (table,) in cp.execute("SELECT name FROM sqlite_master WHERE name IN ('checkpoints','writes')").fetchall():
            cp.execute(f"DELETE FROM {table} WHERE NOT live(thread_id)")


@contextmanager
def database():
    target=path()
    target.parent.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(target,timeout=40,isolation_level=None)
    try:
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA secure_delete=ON")
        con.executescript("""
            CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, owner TEXT NOT NULL, state TEXT NOT NULL,
                touched TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS cases_owner ON cases(owner);
            CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                digest TEXT NOT NULL, content BLOB NOT NULL, UNIQUE(case_id,digest));
            PRAGMA user_version=1;
        """)
        days=int(os.getenv("CG_RETENTION_DAYS","30"))
        if days>0:
            # Commit the purge on its own so a failing request cannot roll it back.
            threshold=(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(timespec="seconds")
            con.execute("BEGIN IMMEDIATE")
            if con.execute("DELETE FROM cases WHERE touched < ?",(threshold,)).rowcount:
                purge_checkpoints(con)
            con.execute("COMMIT")
        con.execute("BEGIN IMMEDIATE")
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_case(con,owner,name,reference,demo=False):
    c=dict(id=uuid4().hex,name=name,reference=reference or "CG-"+uuid4().hex[:6].upper(),demo=demo,
           documents=[],rules=[],runs=[],notes=[],links=[],audit=[],decisions={},summary="",letter="",follow_up=False)
    con.execute("INSERT INTO cases VALUES(?,?,?,?)",(c["id"],owner,json.dumps(c),now()))
    return c


def save(con,c):
    con.execute("UPDATE cases SET state=?, touched=? WHERE id=?",(json.dumps(c,ensure_ascii=False),now(),c["id"]))


def audit(c,action,**info):
    c["audit"].append(dict(id=uuid4().hex,time=now(),action=action,**info))


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


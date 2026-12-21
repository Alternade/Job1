import os, sqlite3, threading
from pathlib import Path

DB = Path(os.getenv("JOBMATCH_DB", Path(__file__).parent / "data" / "app.db"))
UPLOADS = Path(os.getenv("JOBMATCH_UPLOADS", DB.parent / "uploads"))
_lock = threading.Lock()

def _conn():
    c = sqlite3.connect(DB, check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def all(sql, args=()):
    with _lock:
        c = _conn()
        try: return [dict(r) for r in c.execute(sql, args).fetchall()]
        finally: c.close()

def one(sql, args=()):
    r = all(sql, args)
    return r[0] if r else None

def run(sql, args=()):
    with _lock:
        c = _conn()
        try:
            cur = c.execute(sql, args); c.commit(); return cur.lastrowid
        finally: c.close()

def many(sql, rows):
    with _lock:
        c = _conn()
        try: c.executemany(sql, rows); c.commit()
        finally: c.close()

SCHEMA = [
"""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE, pw TEXT, name TEXT, created_at TEXT)""",
"""CREATE TABLE IF NOT EXISTS profiles(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
   headline TEXT DEFAULT '', summary TEXT DEFAULT '', skills TEXT DEFAULT '', titles TEXT DEFAULT '', locations TEXT DEFAULT '',
   remote_ok INTEGER DEFAULT 1, min_lpa REAL DEFAULT 0, exp_years REAL DEFAULT 0, phone TEXT DEFAULT '', links TEXT DEFAULT '',
   resume_text TEXT DEFAULT '', resume_file TEXT DEFAULT '', onboarded INTEGER DEFAULT 0, updated_at TEXT)""",
"""CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, company TEXT, role TEXT, location TEXT, url TEXT,
   description TEXT, min_lpa REAL, max_lpa REAL, pay_text TEXT, remote INTEGER DEFAULT 0, restricted INTEGER DEFAULT 0, contact_email TEXT DEFAULT '',
   discovered_at TEXT, UNIQUE(url, company, role))""",
"""CREATE TABLE IF NOT EXISTS user_jobs(user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
   score INTEGER, reasons TEXT DEFAULT '[]', status TEXT DEFAULT 'new', cover_note TEXT DEFAULT '', notes TEXT DEFAULT '',
   applied_on TEXT, follow_up_on TEXT, updated_at TEXT, PRIMARY KEY(user_id, job_id))""",
"CREATE INDEX IF NOT EXISTS ix_uj_user ON user_jobs(user_id, status, score)",
"CREATE TABLE IF NOT EXISTS source_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, ran_at TEXT, found INTEGER, added INTEGER, error TEXT)",
"CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT)",
]

def init():
    DB.parent.mkdir(parents=True, exist_ok=True); UPLOADS.mkdir(parents=True, exist_ok=True)
    with _lock:
        c = _conn()
        try:
            c.execute("PRAGMA journal_mode=WAL")
            for s in SCHEMA: c.execute(s)
            c.commit()
        finally: c.close()

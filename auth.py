import hashlib, hmac, os, secrets, time
import db

def _secret():
    s = os.getenv("APP_SECRET")
    if s: return s.encode()
    r = db.one("SELECT v FROM kv WHERE k='secret'")
    if r: return r["v"].encode()
    v = secrets.token_hex(32)
    db.run("INSERT OR IGNORE INTO kv(k,v) VALUES('secret',?)", (v,))
    return db.one("SELECT v FROM kv WHERE k='secret'")["v"].encode()

def hash_pw(pw):
    salt = os.urandom(16)
    return salt.hex() + ":" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000).hex()

def check_pw(pw, stored):
    try:
        s, h = stored.split(":")
        return hmac.compare_digest(h, hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(s), 200_000).hex())
    except Exception:
        return False

def make_token(uid):
    p = f"{uid}.{int(time.time())}"
    return p + "." + hmac.new(_secret(), p.encode(), hashlib.sha256).hexdigest()

def read_token(tok, days=30):
    try:
        uid, ts, sig = tok.split(".")
        ok = hmac.compare_digest(sig, hmac.new(_secret(), f"{uid}.{ts}".encode(), hashlib.sha256).hexdigest())
        return int(uid) if ok and time.time() - int(ts) < days * 86400 else None
    except Exception:
        return None

_hits = {}
def too_many(key, limit, window):
    now = time.time(); recent = [t for t in _hits.get(key, []) if now - t < window]
    _hits[key] = recent
    return len(recent) >= limit

def hit(key):
    _hits.setdefault(key, []).append(time.time())

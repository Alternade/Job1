import asyncio, csv, io, json, os, re
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import auth, db, discovery, match, resume

@asynccontextmanager
async def lifespan(app):
    db.init()
    task = asyncio.create_task(discovery.loop()) if os.getenv("DISABLE_DISCOVERY") != "1" else None
    discovery.want_discovery()
    yield
    if task: task.cancel()

app = FastAPI(title="JobMatch", lifespan=lifespan)
PUBLIC = ("/api/signup", "/api/login", "/api/health", "/api/public")

def now_iso():
    from datetime import datetime
    return datetime.now().isoformat(timespec="seconds")

@app.middleware("http")
async def guard(request: Request, call_next):
    p = request.url.path
    if p.startswith("/api/") and p not in PUBLIC:
        tok = request.headers.get("authorization", "").replace("Bearer ", "")
        uid = auth.read_token(tok)
        if not uid or not db.one("SELECT id FROM users WHERE id=?", (uid,)):
            return JSONResponse({"detail": "Please sign in"}, status_code=401)
        request.state.uid = uid
    return await call_next(request)

def uid_of(request): return request.state.uid

# ---------------- auth ----------------
class Signup(BaseModel):
    email: str
    password: str
    name: str = ""

class Login(BaseModel):
    email: str
    password: str

@app.get("/api/health")
def health(): return {"ok": True}

@app.get("/api/public")
def public():
    n = db.one("SELECT COUNT(*) n FROM jobs")["n"]
    return {"jobs": n}

@app.post("/api/signup")
def signup(b: Signup, request: Request):
    ip = request.client.host if request.client else "?"
    if auth.too_many("signup:" + ip, 10, 3600): raise HTTPException(429, "Too many sign-ups from this network. Try later.")
    email = b.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): raise HTTPException(400, "Enter a valid email")
    if len(b.password) < 8: raise HTTPException(400, "Password must be at least 8 characters")
    if db.one("SELECT id FROM users WHERE email=?", (email,)): raise HTTPException(409, "This email is already registered. Sign in instead.")
    auth.hit("signup:" + ip)
    uid = db.run("INSERT INTO users(email,pw,name,created_at) VALUES(?,?,?,?)", (email, auth.hash_pw(b.password), b.name.strip()[:80], now_iso()))
    db.run("INSERT INTO profiles(user_id, updated_at) VALUES(?,?)", (uid, now_iso()))
    return {"token": auth.make_token(uid)}

@app.post("/api/login")
def login(b: Login, request: Request):
    ip = request.client.host if request.client else "?"; key = f"login:{ip}:{b.email.lower()}"
    if auth.too_many(key, 5, 600): raise HTTPException(429, "Too many attempts. Try again in 10 minutes.")
    u = db.one("SELECT * FROM users WHERE email=?", (b.email.strip().lower(),))
    if not u or not auth.check_pw(b.password, u["pw"]):
        auth.hit(key); raise HTTPException(401, "Wrong email or password")
    return {"token": auth.make_token(u["id"])}

# ---------------- profile ----------------
class ProfileIn(BaseModel):
    name: Optional[str] = None
    headline: str = ""
    summary: str = ""
    skills: str = ""
    titles: str = ""
    locations: str = ""
    remote_ok: bool = True
    min_lpa: float = 0
    exp_years: float = 0
    phone: str = ""
    links: str = ""

def clean_csv(v, n=40):
    return ", ".join(list(dict.fromkeys(x.strip().lower() for x in (v or "").split(",") if x.strip()))[:n])

@app.get("/api/me")
def me(request: Request):
    uid = uid_of(request)
    u = db.one("SELECT id,email,name FROM users WHERE id=?", (uid,))
    p = db.one("SELECT * FROM profiles WHERE user_id=?", (uid,))
    p.pop("resume_text", None)
    counts = {r["status"]: r["n"] for r in db.all("SELECT status, COUNT(*) n FROM user_jobs WHERE user_id=? GROUP BY status", (uid,))}
    return {"user": u, "profile": p, "counts": counts, "pool": db.one("SELECT COUNT(*) n FROM jobs")["n"], "searching": discovery.state["running"]}

@app.put("/api/profile")
def put_profile(b: ProfileIn, request: Request):
    uid = uid_of(request)
    if b.name is not None: db.run("UPDATE users SET name=? WHERE id=?", (b.name.strip()[:80], uid))
    db.run("""UPDATE profiles SET headline=?, summary=?, skills=?, titles=?, locations=?, remote_ok=?, min_lpa=?, exp_years=?, phone=?, links=?, onboarded=1, updated_at=? WHERE user_id=?""",
           (b.headline.strip()[:120], b.summary.strip()[:1200], clean_csv(b.skills), clean_csv(b.titles, 15), clean_csv(b.locations, 15),
            int(b.remote_ok), max(0, b.min_lpa), max(0, min(60, b.exp_years)), b.phone.strip()[:30], b.links.strip()[:400], now_iso(), uid))
    n = discovery.refresh_user(uid, full=True)
    discovery.want_discovery()
    return {"matches": n}

@app.post("/api/profile/resume")
async def upload_resume(request: Request, file: UploadFile = File(...)):
    uid = uid_of(request)
    data = await file.read()
    try:
        text = resume.extract_text(file.filename, data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    ext = Path(file.filename).suffix.lower()
    for old in db.UPLOADS.glob(f"{uid}.*"): old.unlink()
    (db.UPLOADS / f"{uid}{ext}").write_bytes(data)
    db.run("UPDATE profiles SET resume_text=?, resume_file=?, updated_at=? WHERE user_id=?", (text, file.filename[:120], now_iso(), uid))
    return {"filename": file.filename, "skills": match.extract_skills(text), "years": resume.guess_years(text), "headline": resume.guess_headline(text)}

@app.delete("/api/profile/resume")
def delete_resume(request: Request):
    uid = uid_of(request)
    for old in db.UPLOADS.glob(f"{uid}.*"): old.unlink()
    db.run("UPDATE profiles SET resume_text='', resume_file='' WHERE user_id=?", (uid,))
    return {"ok": True}

@app.get("/api/profile/resume/file")
def resume_file(request: Request):
    uid = uid_of(request)
    p = db.one("SELECT resume_file FROM profiles WHERE user_id=?", (uid,))
    hits = list(db.UPLOADS.glob(f"{uid}.*"))
    if not hits or not p or not p["resume_file"]: raise HTTPException(404, "No resume uploaded")
    return FileResponse(hits[0], filename=p["resume_file"])

@app.delete("/api/account")
def delete_account(request: Request):
    uid = uid_of(request)
    for old in db.UPLOADS.glob(f"{uid}.*"): old.unlink()
    db.run("DELETE FROM users WHERE id=?", (uid,))
    return {"ok": True}

# ---------------- matches ----------------
def card(r):
    d = json.loads(r["reasons"] or "{}")
    return {"job_id": r["job_id"], "score": r["score"], "status": r["status"], "role": r["role"], "company": r["company"], "location": r["location"],
            "pay_text": r["pay_text"], "source": r["source"], "remote": bool(r["remote"]), "url": r["url"], "reasons": d.get("reasons", []),
            "snippet": (r["description"] or "")[:260], "applied_on": r["applied_on"], "follow_up_on": r["follow_up_on"], "discovered_at": r["discovered_at"]}

@app.get("/api/matches")
def matches(request: Request, status: str = "new,saved", min_score: int = 40, q: str = "", remote: int = 0, sort: str = "score", limit: int = 30, offset: int = 0):
    uid = uid_of(request)
    sts = [s for s in status.split(",") if s]
    sql = "FROM user_jobs u JOIN jobs j ON j.id=u.job_id WHERE u.user_id=? AND u.score>=? AND u.status IN (%s)" % ",".join("?" * len(sts))
    args = [uid, min_score, *sts]
    if q: sql += " AND (lower(j.role) LIKE ? OR lower(j.company) LIKE ? OR lower(j.description) LIKE ?)"; args += [f"%{q.lower()}%"] * 3
    if remote: sql += " AND j.remote=1"
    total = db.one("SELECT COUNT(*) n " + sql, args)["n"]
    order = "j.discovered_at DESC, u.score DESC" if sort == "new" else "u.score DESC, j.discovered_at DESC"
    rows = db.all(f"SELECT u.*, j.* {sql} ORDER BY {order} LIMIT ? OFFSET ?", [*args, min(limit, 100), offset])
    return {"total": total, "items": [card(r) for r in rows]}

def load_match(uid, job_id):
    r = db.one("SELECT u.*, j.* FROM user_jobs u JOIN jobs j ON j.id=u.job_id WHERE u.user_id=? AND u.job_id=?", (uid, job_id))
    if not r: raise HTTPException(404, "Job not found")
    return r

@app.get("/api/matches/{job_id}")
def match_detail(job_id: int, request: Request):
    uid = uid_of(request); r = load_match(uid, job_id)
    d = json.loads(r["reasons"] or "{}")
    if not r["cover_note"]:
        u = db.one("SELECT * FROM users WHERE id=?", (uid,)); p = db.one("SELECT * FROM profiles WHERE user_id=?", (uid,))
        note = match.cover_note(u, p, r, d.get("matched", []))
        db.run("UPDATE user_jobs SET cover_note=? WHERE user_id=? AND job_id=?", (note, uid, job_id)); r["cover_note"] = note
    out = card(r); out.update(description=r["description"] or "", cover_note=r["cover_note"], notes=r["notes"], contact_email=r["contact_email"])
    return out

class MatchPatch(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    cover_note: Optional[str] = None

STATUSES = {"new", "saved", "hidden", "applied", "interview", "offer", "rejected"}

@app.patch("/api/matches/{job_id}")
def match_patch(job_id: int, b: MatchPatch, request: Request):
    uid = uid_of(request); load_match(uid, job_id)
    f = {k: v for k, v in b.model_dump().items() if v is not None}
    if "status" in f:
        if f["status"] not in STATUSES: raise HTTPException(400, "bad status")
        if f["status"] == "applied":
            f["applied_on"] = date.today().isoformat(); f["follow_up_on"] = (date.today() + timedelta(days=7)).isoformat()
    if not f: raise HTTPException(400, "nothing to update")
    f["updated_at"] = now_iso()
    db.run("UPDATE user_jobs SET " + ",".join(f"{k}=?" for k in f) + " WHERE user_id=? AND job_id=?", (*f.values(), uid, job_id))
    return {"ok": True}

@app.post("/api/refresh")
def refresh(request: Request):
    uid = uid_of(request); n = discovery.refresh_user(uid); discovery.want_discovery()
    return {"new_matches": n, "searching": True}

@app.get("/api/applications")
def applications(request: Request):
    uid = uid_of(request)
    rows = db.all("""SELECT u.*, j.* FROM user_jobs u JOIN jobs j ON j.id=u.job_id WHERE u.user_id=? AND u.status IN ('applied','interview','offer','rejected')
                     ORDER BY u.applied_on DESC""", (uid,))
    return [card(r) for r in rows]

@app.get("/api/export.csv")
def export(request: Request):
    uid = uid_of(request)
    rows = db.all("""SELECT j.role, j.company, j.location, j.pay_text, j.url, u.status, u.score, u.applied_on, u.follow_up_on, u.notes
                     FROM user_jobs u JOIN jobs j ON j.id=u.job_id WHERE u.user_id=? AND u.status!='new' ORDER BY u.updated_at DESC""", (uid,))
    out = io.StringIO(); w = csv.writer(out)
    w.writerow(["Role", "Company", "Location", "Pay", "Link", "Status", "Match score", "Applied on", "Follow up on", "Notes"])
    for r in rows: w.writerow(list(r.values()))
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=my-applications.csv"})

DIST = Path(__file__).parent.parent / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")
    @app.get("/{path:path}")
    def spa(path: str):
        f = DIST / path
        return FileResponse(f if f.is_file() else DIST / "index.html")

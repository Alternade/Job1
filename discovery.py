"""Shared job pool: fetch from public sources, store once, score per user."""
import asyncio, json, os, re, sqlite3, time
from datetime import datetime, timedelta
import httpx
import db, match, sources

EXCLUDE = ["usa only", "us only", "u.s. only", "united states only", "canada only", "uk only", "europe only", "eu only", "latam", "north america", "germany only"]
OK = ["india", "worldwide", "anywhere", "asia", "apac", "global"]
state = {"last": 0.0, "wanted": False, "running": False}

def now():
    return datetime.now().isoformat(timespec="seconds")

def env_settings():
    e = os.getenv
    return {"gh_boards": e("GH_BOARDS", "temporaltechnologies"), "lever_boards": e("LEVER_BOARDS", ""), "ashby_boards": e("ASHBY_BOARDS", "temporal"),
            "workable_boards": e("WORKABLE_BOARDS", "weekday-1"), "smartrecruiters_boards": e("SMARTRECRUITERS_BOARDS", ""),
            "recruitee_boards": e("RECRUITEE_BOARDS", ""), "workday_boards": e("WORKDAY_BOARDS", ""),
            "use_remotive": e("USE_REMOTIVE", "1"), "use_jobicy": e("USE_JOBICY", "1"), "use_remoteok": e("USE_REMOTEOK", "1"),
            "use_arbeitnow": e("USE_ARBEITNOW", "0"), "adzuna_id": e("ADZUNA_ID", ""), "adzuna_key": e("ADZUNA_KEY", ""), "min_lpa": "0"}

def collect_queries():
    counts = {}
    for p in db.all("SELECT titles FROM profiles WHERE titles != ''"):
        for t in match.csv(p["titles"]):
            counts[t] = counts.get(t, 0) + 1
    qs = [t for t, _ in sorted(counts.items(), key=lambda x: -x[1])][:25]
    return qs or ["software engineer", "ai engineer", "data analyst"]

def flags(role, loc, desc):
    l = (loc or "").lower(); remote = int(any(x in l for x in ("remote", "anywhere", "worldwide")) or "remote" in (role or "").lower())
    restricted = int(any(x in l for x in EXCLUDE) and not any(x in l for x in OK))
    return remote, restricted

def ingest(jobs):
    added = 0
    for j in jobs:
        if not (j["url"] and j["role"]):
            continue
        remote, restricted = flags(j["role"], j["location"], j["description"])
        email = (re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", j["description"] or "") or [""])[0]
        try:
            db.run("""INSERT INTO jobs(source,company,role,location,url,description,min_lpa,max_lpa,pay_text,remote,restricted,contact_email,discovered_at)
                      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (j["region"], j["company"], j["role"], j["location"], j["url"], j["description"], j.get("min_lpa"), j.get("max_lpa"),
                    j.get("pay_text") or "Not shown", remote, restricted, email, now()))
            added += 1
        except sqlite3.IntegrityError:
            pass
    return added

def record(source, found, added, err=""):
    db.run("INSERT INTO source_runs(source,ran_at,found,added,error) VALUES(?,?,?,?,?)", (source, now(), found, added, err))

async def discover(transport=None):
    s, q = env_settings(), collect_queries()
    sem = asyncio.Semaphore(8)
    async with httpx.AsyncClient(timeout=30, transport=transport, follow_redirects=True, headers={"User-Agent": "jobmatch/1.0"}) as c:
        async def run(label, fn, arg):
            async with sem:
                try:
                    jobs = await fn(c, arg, q); a = ingest(jobs); record(label, len(jobs), a); return a
                except Exception as e:
                    record(label, 0, 0, str(e)[:200]); return 0
        res = await asyncio.gather(*[run(l, f, a) for l, f, a in sources.plan(s, q)])
    cutoff = (datetime.now() - timedelta(days=60)).isoformat()
    db.run("DELETE FROM jobs WHERE discovered_at < ? AND id NOT IN (SELECT job_id FROM user_jobs WHERE status != 'new')", (cutoff,))
    return sum(res)

def refresh_user(uid, full=False):
    prof = db.one("SELECT * FROM profiles WHERE user_id=?", (uid,))
    if not prof or not (prof["skills"] or prof["titles"] or prof["headline"]):
        return 0
    if full:
        db.run("DELETE FROM user_jobs WHERE user_id=? AND status='new'", (uid,))
    cutoff = (datetime.now() - timedelta(days=60)).isoformat()
    rows = db.all("""SELECT j.* FROM jobs j WHERE j.discovered_at >= ? AND NOT EXISTS
                     (SELECT 1 FROM user_jobs u WHERE u.user_id=? AND u.job_id=j.id)""", (cutoff, uid))
    out = []
    for j in rows:
        r = match.score_job(prof, j)
        if r and r[0] >= match.THRESHOLD:
            out.append((uid, j["id"], r[0], json.dumps({"reasons": r[1], "matched": r[2]}), "new", now()))
    if out:
        db.many("INSERT OR IGNORE INTO user_jobs(user_id,job_id,score,reasons,status,updated_at) VALUES(?,?,?,?,?,?)", out)
    return len(out)

def refresh_all():
    return sum(refresh_user(u["user_id"]) for u in db.all("SELECT user_id FROM profiles"))

def want_discovery():
    state["wanted"] = True

async def loop():
    every = int(os.getenv("DISCOVER_MINUTES", "60")) * 60
    while True:
        await asyncio.sleep(10)
        due = time.time() - state["last"]
        if state["running"] or not ((state["wanted"] and due > 600) or due > every):
            continue
        state.update(running=True, wanted=False)
        try:
            await discover()
            await asyncio.to_thread(refresh_all)
        except Exception:
            pass
        finally:
            state.update(running=False, last=time.time())

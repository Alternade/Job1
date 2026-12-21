import asyncio, io, os, subprocess, sys, tempfile
tmp = tempfile.mkdtemp()
os.environ.update({"JOBMATCH_DB": os.path.join(tmp, "t.db"), "DISABLE_DISCOVERY": "1", "GH_BOARDS": "gh", "ASHBY_BOARDS": "", "WORKABLE_BOARDS": "",
                   "USE_REMOTIVE": "1", "USE_JOBICY": "0", "USE_REMOTEOK": "0"})
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import httpx, docx
from fastapi.testclient import TestClient
import db, discovery, main

def handler(req):
    u = str(req.url)
    if "greenhouse" in u:
        return httpx.Response(200, json={"jobs": [
            {"title": "Senior Python Developer", "location": {"name": "Bengaluru"}, "absolute_url": "https://gh.test/1", "content": "5+ years. Kafka, Postgres, Docker, Python. Apply: jobs@gh.test"},
            {"title": "Sales Executive", "location": {"name": "Delhi"}, "absolute_url": "https://gh.test/2", "content": "cold calling, CRM, lead generation, B2B sales"},
            {"title": "Data Analyst", "location": {"name": "Remote - USA Only"}, "absolute_url": "https://gh.test/3", "content": "sql tableau"}]})
    if "remotive" in u:
        return httpx.Response(200, json={"jobs": [{"title": "Python Backend Engineer", "company_name": "RC", "url": "https://remotive.com/j/1", "candidate_required_location": "Worldwide",
            "description": "Python, FastAPI, PostgreSQL, Kubernetes. 3+ years"}]})
    return httpx.Response(404)

db.init()
print("added:", asyncio.run(discovery.discover(transport=httpx.MockTransport(handler))))

d = docx.Document(); d.add_paragraph("Asha Verma"); d.add_paragraph("Senior Python Developer")
d.add_paragraph("8 years of experience building backend services with Python, FastAPI, Kafka, PostgreSQL, Docker and Kubernetes on AWS.")
p = os.path.join(tmp, "cv.docx"); d.save(p)
subprocess.run(["python3", "/mnt/skills/public/docx/scripts/office/soffice.py", "--headless", "--convert-to", "pdf", "--outdir", tmp, p], capture_output=True)

with TestClient(main.app) as c:
    assert c.get("/api/me").status_code == 401
    assert c.post("/api/signup", json={"email": "bad", "password": "longenough1"}).status_code == 400
    assert c.post("/api/signup", json={"email": "a@x.com", "password": "short"}).status_code == 400
    ta = c.post("/api/signup", json={"email": "a@x.com", "password": "longenough1", "name": "Asha Verma"}).json()["token"]
    assert c.post("/api/signup", json={"email": "A@x.com", "password": "longenough1"}).status_code == 409
    assert c.post("/api/login", json={"email": "a@x.com", "password": "nope"}).status_code == 401
    assert c.post("/api/login", json={"email": "a@x.com", "password": "longenough1"}).status_code == 200
    A = {"Authorization": "Bearer " + ta}
    tb = c.post("/api/signup", json={"email": "b@x.com", "password": "longenough2", "name": "Ravi"}).json()["token"]; B = {"Authorization": "Bearer " + tb}

    r = c.post("/api/profile/resume", headers=A, files={"file": ("cv.docx", open(p, "rb").read())}).json(); print("docx suggestions:", r["skills"][:8], r["years"], r["headline"])
    assert "python" in r["skills"] and "kafka" in r["skills"] and r["years"] == 8
    pdf = p.replace(".docx", ".pdf")
    if os.path.exists(pdf):
        r2 = c.post("/api/profile/resume", headers=A, files={"file": ("cv.pdf", open(pdf, "rb").read())}).json(); print("pdf suggestions:", r2["skills"][:5]); assert "python" in r2["skills"]
    assert c.post("/api/profile/resume", headers=A, files={"file": ("x.exe", b"abc")}).status_code == 400

    prof = lambda **k: dict(dict(headline="", summary="", skills="", titles="", locations="", remote_ok=True, min_lpa=0, exp_years=0, phone="", links=""), **k)
    print("A matches:", c.put("/api/profile", headers=A, json=prof(skills="python, kafka, postgresql, docker, kubernetes", titles="python developer", locations="bengaluru", exp_years=8, min_lpa=10, links="linkedin.com/in/asha")).json())
    print("B matches:", c.put("/api/profile", headers=B, json=prof(skills="sales, crm, lead generation", titles="sales executive", locations="delhi", exp_years=3)).json())
    ma = c.get("/api/matches", headers=A).json(); mb = c.get("/api/matches", headers=B).json()
    print("A:", [(i["role"], i["score"]) for i in ma["items"]]); print("B:", [(i["role"], i["score"]) for i in mb["items"]])
    roles_a = {i["role"] for i in ma["items"]}; roles_b = {i["role"] for i in mb["items"]}
    assert "Senior Python Developer" in roles_a and "Python Backend Engineer" in roles_a and "Sales Executive" not in roles_a
    assert "Sales Executive" in roles_b and "Senior Python Developer" not in roles_b
    assert "Data Analyst" not in roles_a | roles_b, "USA-only remote job must be hidden"

    jid = ma["items"][0]["job_id"]
    det = c.get(f"/api/matches/{jid}", headers=A).json(); print("cover note:\n" + det["cover_note"]); assert "Asha Verma" in det["cover_note"] and "linkedin.com/in/asha" in det["cover_note"]
    assert c.get(f"/api/matches/{[i['job_id'] for i in mb['items']][0]}", headers=A).status_code == 404, "users must not see each other's matches"
    assert c.patch(f"/api/matches/{jid}", headers=A, json={"status": "applied"}).status_code == 200
    apps = c.get("/api/applications", headers=A).json(); assert len(apps) == 1 and apps[0]["follow_up_on"]
    assert jid not in [i["job_id"] for i in c.get("/api/matches", headers=A).json()["items"]], "applied jobs leave the matches list"
    csvtxt = c.get("/api/export.csv", headers=A).text; assert "Senior Python Developer" in csvtxt
    assert c.delete("/api/account", headers=A).status_code == 200
    assert c.get("/api/me", headers=A).status_code == 401
    assert db.one("SELECT COUNT(*) n FROM user_jobs WHERE user_id=1")["n"] == 0 and db.one("SELECT COUNT(*) n FROM profiles WHERE user_id=1") is not None
    print("ALL OK")

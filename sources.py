"""Job sources. Each fetcher returns normalized dicts:
company, role, location, url, description, region, min_lpa, max_lpa, pay_text.
Only public/official endpoints are used. LinkedIn, Naukri and Indeed have no public search API, so they are read
from the job-alert emails YOU subscribe to (IMAP), which is allowed and catches what those sites send you."""
import asyncio, email, html as htmlmod, imaplib, re
from datetime import date, timedelta
from email.header import decode_header
from html.parser import HTMLParser

def csv(v):
    return [x.strip() for x in (v or "").split(",") if x.strip()]

def clean(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", htmlmod.unescape(h or ""))).strip()

def J(company, role, location, url, desc="", region="", mn=None, mx=None, pay="Not shown"):
    return dict(company=company or "", role=role or "", location=location or "", url=url or "", description=clean(desc)[:6000],
                region=region, min_lpa=mn, max_lpa=mx, pay_text=pay)

async def _get(c, url, **kw):
    r = await c.get(url, **kw); r.raise_for_status(); return r.json()

async def _post(c, url, body):
    r = await c.post(url, json=body); r.raise_for_status(); return r.json()

# ---------- company ATS boards ----------
async def greenhouse(c, tok, q):
    d = await _get(c, f"https://boards-api.greenhouse.io/v1/boards/{tok}/jobs?content=true")
    return [J(tok.title(), j.get("title"), (j.get("location") or {}).get("name"), j.get("absolute_url"), j.get("content"), "Greenhouse") for j in d.get("jobs", [])]

async def lever(c, tok, q):
    d = await _get(c, f"https://api.lever.co/v0/postings/{tok}?mode=json")
    return [J(tok.title(), j.get("text"), (j.get("categories") or {}).get("location"), j.get("hostedUrl"), j.get("descriptionPlain"), "Lever") for j in d]

async def ashby(c, tok, q):
    d = await _get(c, f"https://api.ashbyhq.com/posting-api/job-board/{tok}")
    return [J(tok.title(), j.get("title"), j.get("location"), j.get("jobUrl"), j.get("descriptionPlain"), "Ashby") for j in d.get("jobs", [])]

async def workable(c, tok, q):
    out, token = [], None
    for _ in range(5):
        body = {"query": "", "location": [], "department": [], "worktype": [], "remote": []}
        if token: body["token"] = token
        d = await _post(c, f"https://apply.workable.com/api/v3/accounts/{tok}/jobs", body)
        for j in d.get("results", []):
            loc = j.get("location") or {}
            out.append(J(tok.title(), j.get("title"), ", ".join(x for x in [loc.get("city"), loc.get("country")] if x) + (" (Remote)" if j.get("remote") else ""),
                         f"https://apply.workable.com/{tok}/j/{j.get('shortcode')}/", j.get("description", ""), "Workable"))
        token = d.get("nextPage")
        if not token: break
    return out

async def smartrecruiters(c, tok, q):
    out = []
    for kw in (q or [""])[:6]:
        d = await _get(c, f"https://api.smartrecruiters.com/v1/companies/{tok}/postings", params={"limit": 100, "q": kw})
        for j in d.get("content", []):
            loc = j.get("location") or {}
            out.append(J(tok.title(), j.get("name"), ", ".join(x for x in [loc.get("city"), loc.get("country")] if x),
                         f"https://jobs.smartrecruiters.com/{tok}/{j.get('id')}", j.get("name"), "SmartRecruiters"))
    return out

async def recruitee(c, tok, q):
    d = await _get(c, f"https://{tok}.recruitee.com/api/offers/")
    return [J(tok.title(), o.get("title"), o.get("location"), o.get("careers_url"), o.get("description"), "Recruitee") for o in d.get("offers", [])]

async def workday(c, entry, q):
    """entry = tenant|wdN|site   e.g. nvidia|wd5|NVIDIAExternalCareerSite"""
    try:
        tenant, wd, site = [x.strip() for x in entry.split("|")]
    except ValueError:
        raise ValueError("Workday entry must be tenant|wdN|site")
    base = f"https://{tenant}.{wd}.myworkdayjobs.com"
    out, seen = [], set()
    for kw in (q or [""])[:8]:
        for off in (0, 20, 40):
            d = await _post(c, f"{base}/wday/cxs/{tenant}/{site}/jobs", {"appliedFacets": {}, "limit": 20, "offset": off, "searchText": kw})
            posts = d.get("jobPostings", [])
            for p in posts:
                path = p.get("externalPath", "")
                if path in seen: continue
                seen.add(path)
                out.append(J(tenant.title(), p.get("title"), p.get("locationsText"), f"{base}/en-US/{site}{path}", p.get("title"), "Workday"))
            if len(posts) < 20: break
    return out

# ---------- aggregator APIs (public) ----------
async def remotive(c, _, q):
    out = []
    for kw in (q or [""])[:8]:
        d = await _get(c, "https://remotive.com/api/remote-jobs", params={"search": kw})
        for j in d.get("jobs", []):
            out.append(J(j.get("company_name"), j.get("title"), "Remote - " + (j.get("candidate_required_location") or ""), j.get("url"), j.get("description"), "Remotive"))
    return out

async def jobicy(c, _, q):
    out = []
    for kw in (q or [""])[:6]:
        d = await _get(c, "https://jobicy.com/api/v2/remote-jobs", params={"count": 50, "tag": kw})
        for j in d.get("jobs", []):
            out.append(J(j.get("companyName"), j.get("jobTitle"), "Remote - " + str(j.get("jobGeo") or ""), j.get("url"), j.get("jobDescription"), "Jobicy"))
    return out

async def remoteok(c, _, q):
    d = await _get(c, "https://remoteok.com/api")
    return [J(j.get("company"), j.get("position"), "Remote - " + (j.get("location") or "Worldwide"), j.get("url"), j.get("description"), "RemoteOK")
            for j in d if isinstance(j, dict) and j.get("position")]

async def arbeitnow(c, _, q):
    d = await _get(c, "https://www.arbeitnow.com/api/job-board-api")
    return [J(j.get("company_name"), j.get("title"), ("Remote - " if j.get("remote") else "") + (j.get("location") or ""), j.get("url"), j.get("description"), "Arbeitnow") for j in d.get("data", [])]

async def adzuna(c, s, q):
    out = []
    for kw in (q or [""])[:8]:
        for page in (1, 2):
            d = await _get(c, f"https://api.adzuna.com/v1/api/jobs/in/search/{page}", params={
                "app_id": s["adzuna_id"], "app_key": s["adzuna_key"], "results_per_page": 50, "what": kw,
                "salary_min": int(float(s.get("min_lpa") or 0) * 100000), "content-type": "application/json"})
            for j in d.get("results", []):
                mn = (j.get("salary_min") or 0) / 100000 or None
                mx = (j.get("salary_max") or 0) / 100000 or None
                out.append(J((j.get("company") or {}).get("display_name"), j.get("title"), (j.get("location") or {}).get("display_name"),
                             j.get("redirect_url"), j.get("description"), "Adzuna", mn, mx, f"{mn:.0f}-{mx:.0f} LPA" if mn and mx else "Not shown"))
    return out

def plan(s, q):
    """Returns [(label, fetcher, argument)]"""
    P = []
    for fn, key in [(greenhouse, "gh_boards"), (lever, "lever_boards"), (ashby, "ashby_boards"), (workable, "workable_boards"),
                    (smartrecruiters, "smartrecruiters_boards"), (recruitee, "recruitee_boards"), (workday, "workday_boards")]:
        for tok in csv(s.get(key)):
            P.append((f"{fn.__name__}:{tok}", fn, tok))
    for fn, key in [(remotive, "use_remotive"), (jobicy, "use_jobicy"), (remoteok, "use_remoteok"), (arbeitnow, "use_arbeitnow")]:
        if s.get(key) == "1":
            P.append((fn.__name__, fn, None))
    if s.get("adzuna_id") and s.get("adzuna_key"):
        P.append(("adzuna", adzuna, s))
    return P

# ---------- job-alert emails (LinkedIn / Naukri / Indeed / others) ----------
class _Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links, self._href, self._txt = [], None, []
    def handle_starttag(self, tag, attrs):
        if tag == "a": self._href, self._txt = dict(attrs).get("href"), []
    def handle_data(self, data):
        if self._href: self._txt.append(data)
    def handle_endtag(self, tag):
        if tag == "a" and self._href:
            self.links.append((self._href, re.sub(r"\s+", " ", "".join(self._txt)).strip())); self._href = None

def normalize_alert_url(u):
    m = re.search(r"linkedin\.com/(?:comm/)?jobs/view/(?:[\w-]*?-)?(\d{6,})", u)
    if m: return f"https://www.linkedin.com/jobs/view/{m.group(1)}", "LinkedIn alert"
    m = re.search(r"(https?://[\w.]*naukri\.com/job-listings-[\w-]+)", u)
    if m: return m.group(1), "Naukri alert"
    m = re.search(r"indeed\.com/(?:rc/clk|viewjob|pagead/clk)[^\"' ]*?[?&]jk=(\w+)", u)
    if m: return f"https://in.indeed.com/viewjob?jk={m.group(1)}", "Indeed alert"
    m = re.search(r"(https?://[\w.]*foundit\.in/job/[\w-]+)", u)
    if m: return m.group(1), "foundit alert"
    m = re.search(r"(https?://[\w.]*wellfound\.com/jobs/[\w-]+)", u)
    if m: return m.group(1), "Wellfound alert"
    return None, None

def parse_alert_html(html):
    p = _Links(); p.feed(html or "")
    out, seen = [], set()
    for href, text in p.links:
        url, region = normalize_alert_url(href)
        if not url or url in seen or len(text) < 4 or text.lower() in ("view job", "apply", "see all jobs", "view jobs"):
            continue
        seen.add(url)
        out.append(J("(see listing)", text, "", url, text, region))
    return out

def fetch_alerts_sync(s):
    host, user, pw = s.get("alert_imap_host"), s.get("alert_user"), s.get("alert_pass")
    if not (host and user and pw):
        return []
    senders = csv(s.get("alert_senders"))
    since = (date.today() - timedelta(days=3)).strftime("%d-%b-%Y")
    out = []
    M = imaplib.IMAP4_SSL(host)
    try:
        M.login(user, pw); M.select("INBOX", readonly=True)
        for snd in senders:
            typ, data = M.search(None, f'(SINCE {since} FROM "{snd}")')
            for num in (data[0].split() if data and data[0] else [])[-40:]:
                typ, msgdata = M.fetch(num, "(RFC822)")
                msg = email.message_from_bytes(msgdata[0][1])
                for part in msg.walk():
                    if part.get_content_type() == "text/html":
                        body = part.get_payload(decode=True)
                        if body:
                            out += parse_alert_html(body.decode(part.get_content_charset() or "utf-8", "replace"))
    finally:
        try: M.logout()
        except Exception: pass
    return out

async def alerts(s):
    return await asyncio.to_thread(fetch_alerts_sync, s)

"""Skill extraction, job scoring and cover-note drafting. Uses only what the user entered or uploaded."""
import json, re
from functools import lru_cache

SKILLS = """python java javascript typescript golang rust c++ c# .net php ruby kotlin swift scala sql plsql pl/sql bash
react angular vue node.js express spring boot spring django flask fastapi next.js graphql rest api grpc microservices kafka rabbitmq
docker kubernetes terraform ansible jenkins ci/cd github actions aws azure gcp linux nginx
postgresql mysql mongodb redis elasticsearch cassandra neo4j snowflake bigquery oracle sql server
machine learning deep learning nlp llm rag langchain langgraph generative ai computer vision pytorch tensorflow scikit-learn pandas numpy mlops prompt engineering agentic ai
data engineering spark airflow etl dbt hadoop tableau power bi excel data analysis statistics
devops sre observability prometheus grafana opentelemetry temporal dapr camunda
selenium cypress testing qa automation test cases manual testing api testing
cybersecurity penetration testing siem iam
android ios flutter react native
product management project management agile scrum jira confluence figma ui ux user research roadmap stakeholder management business analysis
salesforce sap servicenow workday
sales marketing seo sem content writing copywriting social media digital marketing crm lead generation customer success customer support
accounting tally gst taxation auditing financial analysis financial modeling budgeting
recruitment hr payroll operations supply chain logistics procurement
leadership mentoring team management design patterns system design architecture""".split("\n")
_VOCAB = []
for line in SKILLS:
    toks = line.split()
    # multi-word terms are written with the words adjacent; rebuild known phrases
    i = 0
    PHRASES = ["spring boot", "github actions", "sql server", "machine learning", "deep learning", "generative ai", "computer vision", "prompt engineering",
               "agentic ai", "data engineering", "data analysis", "power bi", "manual testing", "api testing", "test cases", "penetration testing",
               "react native", "product management", "project management", "user research", "stakeholder management", "business analysis",
               "customer success", "customer support", "content writing", "social media", "digital marketing", "lead generation", "supply chain",
               "financial analysis", "financial modeling", "team management", "design patterns", "system design", "rest api"]
    while i < len(toks):
        two = " ".join(toks[i:i + 2])
        if two in PHRASES:
            _VOCAB.append(two); i += 2
        else:
            _VOCAB.append(toks[i]); i += 1
_VOCAB = list(dict.fromkeys(_VOCAB))
_VOCAB = [v for v in _VOCAB if v not in ("spring", "express", "api", "rest", "test", "cases", "sap")] + ["sap"]

ALIAS = {r"\bpostgres\b": "postgresql", r"\bk8s\b": "kubernetes", r"\bnodejs\b": "node.js", r"\breactjs\b": "react", r"\bgolang\b": "golang",
         r"\bml\b": "machine learning", r"\bgenai\b": "generative ai", r"\bgen ai\b": "generative ai", r"(?<![.\w])js\b": "javascript", r"(?<![.\w])ts\b": "typescript",
         r"\bamazon web services\b": "aws", r"\bgoogle cloud\b": "gcp", r"\bpowerbi\b": "power bi", r"\bci cd\b": "ci/cd"}
STOP = {"senior", "sr", "jr", "junior", "and", "of", "the", "a", "an", "for", "in", "at", "i", "ii", "iii", "engineer", "developer"}

def norm(text):
    t = (text or "").lower()
    for pat, rep in ALIAS.items():
        t = re.sub(pat, rep, t)
    return t

@lru_cache(maxsize=4096)
def _pat(term):
    return re.compile(r"(?<![a-z0-9+#.])" + re.escape(term) + r"(?![a-z0-9+#])")

def has(text, term):
    return bool(_pat(term).search(text))

def extract_skills(text, limit=30):
    t = norm(text)
    counts = [(v, len(_pat(v).findall(t))) for v in _VOCAB]
    found = [(v, c) for v, c in counts if c]
    found.sort(key=lambda x: -x[1])
    return [v for v, _ in found[:limit]]

def csv(v):
    return [x.strip().lower() for x in (v or "").split(",") if x.strip()]

def _tokens(title):
    return [w for w in re.findall(r"[a-z0-9+#.]+", norm(title)) if w not in STOP and len(w) > 1]

SENIOR = ("senior", "lead", "principal", "staff", "head", "director", "manager", "architect")
JUNIOR = ("intern", "junior", "fresher", "trainee", "graduate", "entry level", "entry-level")

def score_job(profile, job):
    """Returns (score 0-100, reasons[], matched_skills[]) or None if the job should not be shown."""
    text = norm(f"{job['role']} {job['description'] or ''}")
    title = norm(job["role"])
    skills = [norm(s) for s in csv(profile["skills"])]
    titles = csv(profile["titles"]) or ([profile["headline"].lower()] if profile.get("headline") else [])
    locs = csv(profile["locations"])
    exp = float(profile.get("exp_years") or 0)
    reasons, score = [], 0

    best, best_t = 0.0, ""
    for t in titles:
        toks = _tokens(t)
        if not toks:
            continue
        frac = sum(1 for w in toks if w in title) / len(toks)
        if frac > best: best, best_t = frac, t
    if best >= 0.99: score += 38; reasons.append(f"Title matches \u201c{best_t}\u201d")
    elif best >= 0.5: score += int(38 * best * 0.8); reasons.append(f"Title partly matches \u201c{best_t}\u201d")

    matched = [s for s in skills if has(text, s)]
    if skills:
        cov = min(1.0, len(matched) / min(len(skills), 8))
        score += int(40 * cov)
        if matched: reasons.append(f"Uses {len(matched)} of your skills: " + ", ".join(matched[:6]))

    m = re.search(r"(\d{1,2})\s*\+?\s*(?:years|yrs)", text)
    if m and exp:
        req = int(m.group(1))
        if req <= exp + 1: score += 10; reasons.append(f"Asks {req}+ years; you have {exp:g}")
        elif req > exp + 3: score -= 15; reasons.append(f"Asks {req}+ years; you have {exp:g}")
    t_l = title
    if exp < 2 and any(w in t_l for w in SENIOR): score -= 10
    if exp >= 3 and any(w in t_l for w in JUNIOR): score -= 20

    if job["restricted"] and not any(l in (job["location"] or "").lower() for l in locs):
        return None
    jl = (job["location"] or "").lower()
    if job["remote"] and profile.get("remote_ok"):
        score += 8; reasons.append("Remote")
    elif locs and any(l in jl for l in locs):
        score += 8; reasons.append("In " + (job["location"] or "your area"))
    elif jl and not job["remote"]:
        score -= 15

    mn = float(profile.get("min_lpa") or 0)
    if job["max_lpa"]:
        if mn and job["max_lpa"] < mn: score -= 25; reasons.append("Pay shown is below your minimum")
        elif mn: score += 7; reasons.append(f"Pay {job['pay_text']} meets your minimum")
        else: reasons.append(f"Pay {job['pay_text']}")
    return max(0, min(100, score)), reasons[:5], matched

THRESHOLD = 40

def cover_note(user, profile, job, matched):
    links = [l.strip() for l in (profile.get("links") or "").split(",") if l.strip()]
    who = profile.get("headline") or (csv(profile.get("titles"))[:1] or ["professional"])[0]
    exp = float(profile.get("exp_years") or 0)
    board = any(b in (job.get("source") or "") for b in ("Greenhouse", "Lever", "Ashby", "Workable", "SmartRecruiters", "Recruitee", "Workday"))
    lines = [f"Hi {job['company']} team," if job["company"] and not board and "(see" not in job["company"] else "Hello,", "",
             f"I'm applying for the {job['role']} role. " +
             (profile["summary"].strip() if profile.get("summary", "").strip() else f"I'm a {who}" + (f" with {exp:g} years of experience." if exp else "."))]
    if matched:
        lines += ["", "Relevant strengths for this role: " + ", ".join(matched[:6]) + "."]
    lines += ["", "I'd welcome a conversation. My resume is attached.", "",
              " | ".join(x for x in [user["name"], user["email"], profile.get("phone", ""), *links] if x)]
    return "\n".join(lines)

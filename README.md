# JobMatch

A website where anyone creates an account, uploads a resume, sets what they want, and gets matched jobs with a score, the reasons, a drafted cover note and an application tracker.

## What it does
- Sign up / sign in (passwords hashed with PBKDF2; sessions are signed tokens; rate-limited sign-up and login).
- Resume upload (PDF, DOCX, TXT) -> suggests skills, years of experience and a headline. Everything stays editable.
- Profile: titles, skills, cities, remote, minimum pay (LPA), experience, links.
- Background search every hour over public sources, shared by all users: Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Workday, Remotive, Jobicy, RemoteOK, Arbeitnow, Adzuna (India). Search phrases come from the users' target titles.
- Per-user matching: score 0-100 from title match, skill overlap, experience asked, location/remote and pay, with plain-language reasons. US-only / EU-only remote jobs are hidden.
- Job page: description, why it matches, editable cover note (only facts the user entered), open the posting, email the recruiter when an address is listed, mark applied / save / hide.
- Applications tracker with follow-up dates (7 days), pipeline stages, CSV export.
- Privacy: delete account removes the profile, resume file and all data.

## What it does NOT do
It never logs into LinkedIn, Naukri or Indeed and never submits applications for users. Users apply on the employer's page. Sources are public listings, mostly tech and remote roles; Adzuna adds broader India coverage.

## Run locally
`./run.sh` then open http://localhost:8000 (tests: `python backend/test_app.py`).

## Deploy (Render, one service)
See DEPLOY.md.

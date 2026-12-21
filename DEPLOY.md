# Deploy on Render (one service, nothing else needed)

1. Push this folder to a GitHub repo (private or public; it holds no personal data).
2. render.com > New > Blueprint > pick the repo. It reads `render.yaml`. Use the Starter plan or higher: the 5 GB disk keeps the database and uploaded resumes, and the service must stay awake to keep searching.
3. Deploy. Open the Render URL: the landing page appears and anyone can sign up.
4. Optional environment variables (Render > Environment):
   - `GH_BOARDS`, `LEVER_BOARDS`, `ASHBY_BOARDS`, `WORKABLE_BOARDS`, `SMARTRECRUITERS_BOARDS`, `RECRUITEE_BOARDS`: company names whose career boards to read.
   - `WORKDAY_BOARDS`: `tenant|wd5|site` entries.
   - `ADZUNA_ID`, `ADZUNA_KEY`: free keys from developer.adzuna.com for broader India listings.
   - `DISCOVER_MINUTES`: how often to search (default 60).
5. Custom domain: Render > Settings > Custom Domains.

## Before you invite people
- Add a privacy policy and terms page (you store emails, resumes and profiles). India's DPDP Act applies to personal data you collect.
- Passwords are hashed and sessions are signed, but there is no email verification or password reset yet. Add an email service (Resend, SES) for both before a wide launch.
- SQLite is fine for hundreds of users. For thousands, move to Postgres (Render offers a managed one).
- Back up the /data disk (Render snapshots) and watch the search errors: the `source_runs` table shows which sources failed.

import { useCallback, useEffect, useRef, useState } from "react";
import { api, setToken, getToken } from "./api.js";

const csv = (v) => (v || "").split(",").map((x) => x.trim()).filter(Boolean);
const EMPTY = { name: "", headline: "", summary: "", skills: "", titles: "", locations: "", remote_ok: true, min_lpa: 0, exp_years: 0, phone: "", links: "" };

function Chips({ value, onChange, placeholder }) {
  const [t, setT] = useState(""); const items = csv(value);
  const add = (s) => { const n = s.split(",").map((x) => x.trim().toLowerCase()).filter(Boolean); if (n.length) onChange([...new Set([...items, ...n])].join(", ")); setT(""); };
  return (
    <div className="chips" onClick={(e) => e.currentTarget.querySelector("input").focus()}>
      {items.map((x) => <span className="chip" key={x}>{x}<b onClick={() => onChange(items.filter((y) => y !== x).join(", "))}>x</b></span>)}
      <input value={t} placeholder={items.length ? "" : placeholder} onChange={(e) => setT(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(t); } if (e.key === "Backspace" && !t && items.length) onChange(items.slice(0, -1).join(", ")); }} onBlur={() => t && add(t)} />
    </div>
  );
}

function Landing({ onAuth }) {
  const [mode, setMode] = useState("signup"); const [f, setF] = useState({ name: "", email: "", password: "" }); const [err, setErr] = useState(""); const [pool, setPool] = useState(null);
  useEffect(() => { api.public().then((r) => setPool(r.jobs)).catch(() => {}); }, []);
  const go = async () => { try { const r = mode === "signup" ? await api.signup(f) : await api.login(f); setToken(r.token); onAuth(mode === "signup"); } catch (e) { setErr(e.message); } };
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="landing">
      <div className="hero">
        <div className="brand big">JobMatch</div>
        <h1>Upload your resume.<br />Get jobs that actually fit you.</h1>
        <p>We read your skills, search public job boards and remote-job sources, score every job against your profile, show you why it matches and draft your cover note.</p>
        <ol><li><b>1.</b> Upload your resume and set your targets (2 minutes)</li><li><b>2.</b> We find and rank matching jobs, refreshed through the day</li><li><b>3.</b> Open the job, copy your cover note, apply and track it here</li></ol>
        <p className="muted small">{pool ? `${pool.toLocaleString()} jobs tracked right now. ` : ""}We never log into your accounts and never apply for you without you seeing it. Delete your data any time.</p>
      </div>
      <div className="panel auth">
        <div className="tabs2"><button className={mode === "signup" ? "on" : ""} onClick={() => setMode("signup")}>Create account</button><button className={mode === "login" ? "on" : ""} onClick={() => setMode("login")}>Sign in</button></div>
        {mode === "signup" && <><label>Name</label><input value={f.name} onChange={set("name")} autoComplete="name" /></>}
        <label>Email</label><input type="email" value={f.email} onChange={set("email")} autoComplete="email" />
        <label>Password {mode === "signup" && <span className="muted">(8+ characters)</span>}</label>
        <input type="password" value={f.password} onChange={set("password")} onKeyDown={(e) => e.key === "Enter" && go()} autoComplete={mode === "signup" ? "new-password" : "current-password"} />
        {err && <p className="warn">{err}</p>}
        <button className="primary wide" onClick={go}>{mode === "signup" ? "Create my account" : "Sign in"}</button>
      </div>
    </div>
  );
}

function TargetsForm({ p, setP }) {
  const set = (k) => (e) => setP({ ...p, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.type === "number" ? +e.target.value : e.target.value });
  return (
    <div>
      <label>Job titles you want <span className="muted">(press Enter after each)</span></label>
      <Chips value={p.titles} onChange={(v) => setP({ ...p, titles: v })} placeholder="e.g. python developer, ai engineer" />
      <label>Your skills <span className="muted">(these drive the match score)</span></label>
      <Chips value={p.skills} onChange={(v) => setP({ ...p, skills: v })} placeholder="e.g. python, kafka, sql" />
      <label>Cities you would work in</label>
      <Chips value={p.locations} onChange={(v) => setP({ ...p, locations: v })} placeholder="e.g. bengaluru, hyderabad" />
      <label className="toggle"><input type="checkbox" checked={p.remote_ok} onChange={set("remote_ok")} /> Include remote jobs</label>
      <div className="grid3">
        <div><label>Years of experience</label><input type="number" min="0" max="60" step="0.5" value={p.exp_years} onChange={set("exp_years")} /></div>
        <div><label>Minimum pay (LPA, 0 = any)</label><input type="number" min="0" value={p.min_lpa} onChange={set("min_lpa")} /></div>
        <div><label>Phone (for cover notes)</label><input value={p.phone} onChange={set("phone")} /></div>
      </div>
      <label>Headline</label><input value={p.headline} onChange={set("headline")} placeholder="e.g. Senior Python Developer" />
      <label>Short intro for cover notes <span className="muted">(optional, your own words)</span></label><textarea rows="3" value={p.summary} onChange={set("summary")} />
      <label>Links <span className="muted">(LinkedIn, GitHub, portfolio; comma separated)</span></label><input value={p.links} onChange={set("links")} />
    </div>
  );
}

function ResumeBox({ me, onSuggest, reload }) {
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(""); const ref = useRef();
  const pick = async (e) => {
    const f = e.target.files[0]; if (!f) return; setBusy(true); setMsg("");
    try { const r = await api.upload(f); onSuggest(r); setMsg(`Read ${f.name}. Found ${r.skills.length} skills${r.years ? ` and ${r.years} years` : ""} - check them below.`); reload(); } catch (er) { setMsg(er.message); }
    setBusy(false); e.target.value = "";
  };
  const file = me.profile.resume_file;
  return (
    <div className="drop">
      <input ref={ref} type="file" accept=".pdf,.docx,.txt" hidden onChange={pick} />
      <button className="primary" disabled={busy} onClick={() => ref.current.click()}>{busy ? "Reading..." : file ? "Replace resume" : "Upload resume (PDF, DOCX, TXT)"}</button>
      {file && <><span className="muted"> {file} </span><button onClick={() => api.download("/profile/resume/file", file)}>Download</button><button onClick={async () => { await api.deleteResume(); reload(); }}>Remove</button></>}
      {msg && <p className="muted">{msg}</p>}
    </div>
  );
}

function Onboarding({ me, reload, done }) {
  const [step, setStep] = useState(1); const [p, setP] = useState({ ...EMPTY, ...me.profile, name: me.user.name || "", remote_ok: !!me.profile.remote_ok }); const [busy, setBusy] = useState(false);
  const suggest = (r) => setP((x) => ({ ...x, skills: x.skills || r.skills.join(", "), exp_years: x.exp_years || r.years || 0, headline: x.headline || r.headline || "", titles: x.titles || (r.headline ? r.headline.toLowerCase() : "") }));
  const finish = async () => { setBusy(true); await api.saveProfile(p); await reload(); done(); };
  return (
    <div className="narrow"><div className="steps">Step {step} of 2</div>
      {step === 1 && <div className="panel"><h2>Start with your resume</h2><p className="muted">We read it in your browser session only to suggest your skills. You can edit everything next.</p>
        <ResumeBox me={me} onSuggest={suggest} reload={reload} />
        <div className="row"><button className="primary" onClick={() => setStep(2)}>Continue</button><button onClick={() => setStep(2)}>Skip, I will type my skills</button></div></div>}
      {step === 2 && <div className="panel"><h2>What are you looking for?</h2><TargetsForm p={p} setP={setP} />
        <div className="row"><button onClick={() => setStep(1)}>Back</button><button className="primary" disabled={busy || (!p.titles && !p.skills)} onClick={finish}>{busy ? "Finding jobs..." : "Find my jobs"}</button></div></div>}
    </div>
  );
}

function ScoreBadge({ s }) { return <div className={"score " + (s >= 75 ? "hi" : s >= 55 ? "mid" : "lo")}><b>{s}</b><span>match</span></div>; }

function Detail({ id, onClose, onChange }) {
  const [d, setD] = useState(null); const [note, setNote] = useState(""); const [copied, setCopied] = useState(false);
  useEffect(() => { api.detail(id).then((x) => { setD(x); setNote(x.cover_note); }); }, [id]);
  if (!d) return <div className="drawer"><div className="drawer-in"><p>Loading...</p></div></div>;
  const set = async (status) => { await api.patch(id, { status }); onChange(); onClose(); };
  const mailto = d.contact_email ? `mailto:${d.contact_email}?subject=${encodeURIComponent("Application: " + d.role)}&body=${encodeURIComponent(note)}` : "";
  return (
    <div className="drawer" onClick={onClose}><div className="drawer-in" onClick={(e) => e.stopPropagation()}>
      <button className="x" onClick={onClose}>x</button>
      <ScoreBadge s={d.score} /><h2>{d.role}</h2><p className="muted">{d.company} - {d.location || "Location not stated"} - {d.pay_text} - via {d.source}</p>
      <div className="reasons">{d.reasons.map((r) => <span className="reason" key={r}>{r}</span>)}</div>
      <div className="row wrap"><a className="btn primary" href={d.url} target="_blank" rel="noreferrer">Open job page and apply</a>
        {mailto && <a className="btn" href={mailto}>Email recruiter</a>}<button onClick={() => set("applied")}>I applied</button><button onClick={() => set("saved")}>Save</button><button onClick={() => set("hidden")}>Hide</button></div>
      <h3>Your cover note</h3><textarea rows="9" value={note} onChange={(e) => setNote(e.target.value)} onBlur={() => api.patch(id, { cover_note: note })} />
      <div className="row"><button onClick={() => { navigator.clipboard.writeText(note); setCopied(true); setTimeout(() => setCopied(false), 1500); }}>{copied ? "Copied" : "Copy note"}</button><span className="muted small">Edit freely. Attach your resume when you apply.</span></div>
      <h3>Job description</h3><div className="desc">{d.description || "No description provided by the source. Open the job page for details."}</div>
    </div></div>
  );
}

function JobCard({ j, open, act }) {
  return (
    <div className="job">
      <ScoreBadge s={j.score} />
      <div className="jbody">
        <div className="jtitle" onClick={open}>{j.role}</div>
        <div className="muted">{j.company} - {j.location || "Location not stated"}{j.remote ? " - Remote" : ""} - {j.pay_text} - <span className="small">{j.source}</span></div>
        <div className="reasons">{j.reasons.map((r) => <span className="reason" key={r}>{r}</span>)}</div>
        <div className="row"><button className="primary" onClick={open}>View and apply</button>
          <button onClick={() => act(j.status === "saved" ? "new" : "saved")}>{j.status === "saved" ? "Unsave" : "Save"}</button><button onClick={() => act("hidden")}>Hide</button></div>
      </div>
    </div>
  );
}

function Matches({ me, reload }) {
  const [tab, setTab] = useState("new,saved"); const [q, setQ] = useState(""); const [remote, setRemote] = useState(false); const [min, setMin] = useState(40); const [sort, setSort] = useState("score");
  const [data, setData] = useState({ items: [], total: 0 }); const [open, setOpen] = useState(null); const [msg, setMsg] = useState("");
  const qs = `status=${tab}&min_score=${min}&q=${encodeURIComponent(q)}&remote=${remote ? 1 : 0}&sort=${sort}&limit=30`;
  const load = useCallback(() => api.matches(qs).then(setData).catch(() => {}), [qs]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (!me.searching && data.total) return; const t = setInterval(() => { load(); reload(); }, 6000); return () => clearInterval(t); }, [me.searching, data.total, load, reload]);
  const act = async (id, status) => { await api.patch(id, { status }); load(); reload(); };
  const more = async () => { const r = await api.matches(qs + `&offset=${data.items.length}`); setData({ ...r, items: [...data.items, ...r.items] }); };
  return (
    <div>
      <div className="row wrap">
        <div className="tabs2"><button className={tab === "new,saved" ? "on" : ""} onClick={() => setTab("new,saved")}>Matches</button><button className={tab === "saved" ? "on" : ""} onClick={() => setTab("saved")}>Saved ({me.counts.saved || 0})</button></div>
        <input className="search" placeholder="Search role, company, skill" value={q} onChange={(e) => setQ(e.target.value)} />
        <label className="inline"><input type="checkbox" checked={remote} onChange={(e) => setRemote(e.target.checked)} /> Remote only</label>
        <label className="inline">Min match <select value={min} onChange={(e) => setMin(+e.target.value)}>{[40, 55, 70, 85].map((x) => <option key={x}>{x}</option>)}</select></label>
        <select value={sort} onChange={(e) => setSort(e.target.value)}><option value="score">Best match</option><option value="new">Newest</option></select>
        <button onClick={async () => { const r = await api.refresh(); setMsg(`Searching again. ${r.new_matches} new match(es) so far.`); load(); reload(); }}>Refresh</button>
      </div>
      {me.searching && <p className="banner">Searching job sources now. New matches appear here automatically.</p>}
      {msg && <p className="muted small">{msg}</p>}
      <p className="muted small">{data.total} match(es). Pool: {me.pool.toLocaleString()} jobs tracked.</p>
      {data.items.map((j) => <JobCard key={j.job_id} j={j} open={() => setOpen(j.job_id)} act={(s) => act(j.job_id, s)} />)}
      {data.items.length === 0 && <div className="panel"><h3>No matches yet</h3><p className="muted">{me.pool === 0 || me.searching ? "The first search takes a minute or two. This page updates by itself." : "Try adding more skills or job titles in your Profile, lowering the minimum match, or turning off Remote only."}</p></div>}
      {data.items.length < data.total && <div className="row"><button onClick={more}>Show more</button></div>}
      {open && <Detail id={open} onClose={() => setOpen(null)} onChange={() => { load(); reload(); }} />}
    </div>
  );
}

const PIPE = [["applied", "Applied"], ["interview", "Interview"], ["offer", "Offer"], ["rejected", "Rejected"]];
function Applications({ reload }) {
  const [items, setItems] = useState(null); const [open, setOpen] = useState(null);
  const load = useCallback(() => api.applications().then(setItems), []);
  useEffect(() => { load(); }, [load]);
  if (!items) return <p>Loading...</p>;
  const today = new Date().toISOString().slice(0, 10);
  return (
    <div>
      <div className="row"><h2 style={{ margin: 0 }}>My applications</h2><button onClick={() => api.download("/export.csv", "my-applications.csv")}>Export CSV</button></div>
      {items.length === 0 && <div className="panel"><p className="muted">Nothing here yet. When you apply to a job, press I applied in the job details and it appears here with a follow-up date.</p></div>}
      {PIPE.map(([k, label]) => { const g = items.filter((i) => i.status === k); return g.length ? (
        <div className="panel" key={k}><h3>{label} ({g.length})</h3>
          {g.map((j) => <div className="approw" key={j.job_id}>
            <div><b className="link" onClick={() => setOpen(j.job_id)}>{j.role}</b><div className="muted small">{j.company} - applied {j.applied_on}</div></div>
            {k === "applied" && j.follow_up_on && <span className={"fu " + (j.follow_up_on <= today ? "due" : "")}>Follow up {j.follow_up_on}</span>}
            <select value={j.status} onChange={async (e) => { await api.patch(j.job_id, { status: e.target.value }); load(); reload(); }}>{PIPE.map(([v, l]) => <option key={v} value={v}>{l}</option>)}<option value="new">Back to matches</option></select>
          </div>)}</div>) : null; })}
      {open && <Detail id={open} onClose={() => setOpen(null)} onChange={() => { load(); reload(); }} />}
    </div>
  );
}

function Profile({ me, reload, logout }) {
  const [p, setP] = useState({ ...EMPTY, ...me.profile, name: me.user.name || "", remote_ok: !!me.profile.remote_ok }); const [msg, setMsg] = useState("");
  const suggest = (r) => setP((x) => ({ ...x, skills: [...new Set([...csv(x.skills), ...r.skills])].join(", "), exp_years: x.exp_years || r.years || 0, headline: x.headline || r.headline || "" }));
  const save = async () => { const r = await api.saveProfile(p); await reload(); setMsg(`Saved. ${r.matches} match(es) found in the current job pool; more arrive as new jobs are found.`); };
  return (
    <div className="narrow">
      <div className="panel"><h2>Your profile</h2>
        <label>Name</label><input value={p.name} onChange={(e) => setP({ ...p, name: e.target.value })} />
        <label>Resume</label><ResumeBox me={me} onSuggest={suggest} reload={reload} />
        <TargetsForm p={p} setP={setP} />
        <div className="row"><button className="primary" onClick={save}>Save and re-match</button><span className="muted">{msg}</span></div></div>
      <div className="panel"><h3>Account</h3><p className="muted">Signed in as {me.user.email}. Your resume and profile are used only to match and draft notes for you.</p>
        <div className="row"><button onClick={logout}>Sign out</button><button className="danger" onClick={async () => { if (confirm("Delete your account, resume and all your data? This cannot be undone.")) { await api.deleteAccount(); logout(); } }}>Delete my account and data</button></div></div>
    </div>
  );
}

export default function App() {
  const [authed, setAuthed] = useState(!!getToken()); const [me, setMe] = useState(null); const [tab, setTab] = useState("matches"); const [onboard, setOnboard] = useState(false);
  const logout = useCallback(() => { setToken(""); setAuthed(false); setMe(null); }, []);
  useEffect(() => { window.addEventListener("jm-logout", logout); return () => window.removeEventListener("jm-logout", logout); }, [logout]);
  const reload = useCallback(async () => { try { const m = await api.me(); setMe(m); return m; } catch { return null; } }, []);
  useEffect(() => { if (authed) reload(); }, [authed, reload]);
  if (!authed) return <Landing onAuth={(isNew) => { setOnboard(isNew); setAuthed(true); }} />;
  if (!me) return <div className="narrow"><p>Loading...</p></div>;
  if (onboard || !me.profile.onboarded) return <Onboarding me={me} reload={reload} done={() => { setOnboard(false); setTab("matches"); }} />;
  return (
    <div className="app">
      <header><div className="brand">JobMatch</div>
        <nav>{[["matches", "Matches"], ["apps", "Applications"], ["profile", "Profile"]].map(([k, v]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{v}{k === "apps" ? ` (${(me.counts.applied || 0) + (me.counts.interview || 0) + (me.counts.offer || 0)})` : ""}</button>)}</nav>
        <span className="muted hdr">{me.user.name || me.user.email}</span></header>
      <main>{tab === "matches" && <Matches me={me} reload={reload} />}{tab === "apps" && <Applications reload={reload} />}{tab === "profile" && <Profile me={me} reload={reload} logout={logout} />}</main>
    </div>
  );
}

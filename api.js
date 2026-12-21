export const getToken = () => localStorage.getItem("jm_token") || "";
export const setToken = (t) => (t ? localStorage.setItem("jm_token", t) : localStorage.removeItem("jm_token"));
async function call(path, opts = {}) {
  const headers = { ...(opts.body && !(opts.body instanceof FormData) ? { "Content-Type": "application/json" } : {}) };
  if (getToken()) headers.Authorization = "Bearer " + getToken();
  const r = await fetch("/api" + path, { ...opts, headers });
  if (r.status === 401 && !["/login", "/signup"].includes(path)) { setToken(""); window.dispatchEvent(new Event("jm-logout")); }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.headers.get("content-type")?.includes("json") ? r.json() : r;
}
const j = (m, b) => ({ method: m, body: JSON.stringify(b) });
export const api = {
  public: () => call("/public"),
  signup: (b) => call("/signup", j("POST", b)), login: (b) => call("/login", j("POST", b)),
  me: () => call("/me"), saveProfile: (b) => call("/profile", j("PUT", b)),
  upload: (file) => { const f = new FormData(); f.append("file", file); return call("/profile/resume", { method: "POST", body: f }); },
  deleteResume: () => call("/profile/resume", { method: "DELETE" }),
  matches: (qs) => call("/matches?" + qs), detail: (id) => call("/matches/" + id), patch: (id, b) => call("/matches/" + id, j("PATCH", b)),
  refresh: () => call("/refresh", { method: "POST" }), applications: () => call("/applications"),
  deleteAccount: () => call("/account", { method: "DELETE" }),
  download: async (path, name) => { const r = await call(path); const b = await r.blob(); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = name; a.click(); },
};

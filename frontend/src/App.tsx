import { useEffect, useId, useMemo, useRef, useState } from "react";

const API_BASE = (
  import.meta.env.VITE_API_URL ||
  (typeof window !== "undefined" && window.location.port === "5173" ? "http://127.0.0.1:8000" : "")
).replace(/\/$/, "");

export type Job = {
  id: number;
  company: string;
  company_category: string;
  company_website?: string;
  title: string;
  job_type: string;
  location: string;
  mode: string;
  category?: string;
  fit_score: number;
  verification_status: string;
  eligibility_status: string;
  eligibility?: string;
  deadline: string;
  salary: string;
  posting_date?: string;
  official_url: string;
  application_url?: string;
  match_reason: string;
  required_skills?: string;
  preferred_skills?: string;
  sample: boolean;
  saved: boolean;
  application_status: string;
  description: string;
  checked_at?: string | null;
};

export type Profile = {
  name: string;
  education: string;
  institution: string;
  degree: string;
  graduation_year: number;
  academic_status: string;
  cgpa: number;
  location: string;
  career_interests: string[];
  skills: string[];
};

type ResumeData = {
  id?: number;
  filename?: string;
  size_bytes?: number;
  page_count?: number;
  ocr_used?: boolean;
  error?: string;
  created_at?: string | null;
  analysis?: {
    professional_summary?: string;
    skills?: string[];
    evidence_clusters?: string[];
    strongest_projects?: string[];
    experience_level?: string;
    career_readiness?: string;
    missing_skills?: string[];
    unsupported_claims?: string[];
    recommended_directions?: string[];
    cgpa?: number | null;
    graduation_year?: number | null;
    analysis_source?: string;
    contact?: {
      email?: string;
      phone?: string;
      github?: string;
      linkedin?: string;
    };
  };
};

type DashboardStats = {
  resume_status: string;
  total_opportunities: number;
  live_opportunities?: number;
  sample_opportunities?: number;
  saved_opportunities?: number;
  verified_open: number;
  strong_matches: number;
  excellent_matches: number;
  internships: number;
  full_time: number;
  remote: number;
  last_research: string | null;
  provider_configured: boolean;
  search_providers?: string[];
  llm_configured?: boolean;
};

type HistoryItem = {
  id: number;
  mode: string;
  status: string;
  provider: string;
  coverage: Array<{ source?: string; status?: string; query?: string; detail?: string; hits?: number }>;
  result_count: number;
  created_at: string | null;
};

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  meta?: string;
};

type ColorSchemePref = "light dark" | "light" | "dark";

export const NAV_ITEMS: Array<[string, string]> = [
  ["Dashboard", "grid"],
  ["My Resume", "file"],
  ["Career Analysis", "chart"],
  ["Live Opportunities", "briefcase"],
  ["Product-Based Companies", "box"],
  ["Service-Based Companies", "building"],
  ["Startups", "rocket"],
  ["GCCs", "globe"],
  ["Research & Government", "research"],
  ["Watchlist", "eye"],
  ["Saved Opportunities", "bookmark"],
  ["Research History", "history"],
  ["Settings", "settings"],
];

const OPPORTUNITY_VIEWS = new Set([
  "Live Opportunities",
  "Product-Based Companies",
  "Service-Based Companies",
  "Startups",
  "GCCs",
  "Research & Government",
  "Watchlist",
  "Saved Opportunities",
]);

export function safeExternalUrl(url?: string): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.toString() : null;
  } catch {
    return null;
  }
}

export function matchesViewCategory(job: Job, activeView: string): boolean {
  const cat = (job.company_category || "").toLowerCase();
  switch (activeView) {
    case "Product-Based Companies":
      return cat.includes("product");
    case "Service-Based Companies":
      return cat.includes("service") || cat.includes("consulting");
    case "Startups":
      return cat.includes("startup");
    case "GCCs":
      return cat.includes("gcc");
    case "Research & Government":
      return cat.includes("research") || cat.includes("academic") || cat.includes("government");
    case "Watchlist":
      return job.verification_status === "WATCHLIST";
    case "Saved Opportunities":
      return job.saved;
    default:
      return true;
  }
}

function Icon({ name }: { name: string }) {
  const glyph: Record<string, string> = {
    grid: "▦",
    file: "▧",
    chart: "↗",
    briefcase: "▣",
    box: "◇",
    building: "▥",
    rocket: "▲",
    globe: "◎",
    research: "⌕",
    eye: "◉",
    bookmark: "◆",
    history: "◷",
    settings: "⚙",
  };
  return (
    <span className="nav-icon" aria-hidden="true">
      {glyph[name] ?? "•"}
    </span>
  );
}

async function api(path: string, options?: RequestInit) {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    let detail = await response.text();
    try {
      const parsed = JSON.parse(detail);
      if (parsed?.detail) detail = String(parsed.detail);
    } catch {
      // keep raw text
    }
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return response;
}

function getInitialScheme(): ColorSchemePref {
  try {
    const stored = localStorage.getItem("color-scheme");
    if (stored === "light" || stored === "dark") return stored;
  } catch {
    // ignore storage access issues
  }
  return "light dark";
}

function applyScheme(pref: ColorSchemePref) {
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (meta) {
    meta.setAttribute("content", pref);
  }
  try {
    if (pref === "light dark") {
      localStorage.removeItem("color-scheme");
    } else {
      localStorage.setItem("color-scheme", pref);
    }
  } catch {
    // ignore storage access issues
  }
}

export default function App() {
  const [active, setActive] = useState("Dashboard");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [skillsDraft, setSkillsDraft] = useState("");
  const [interestsDraft, setInterestsDraft] = useState("");
  const [resume, setResume] = useState<ResumeData | null>(null);
  const [dashboard, setDashboard] = useState<DashboardStats | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);

  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("All");
  const [modeFilter, setModeFilter] = useState("All");
  const [verifyFilter, setVerifyFilter] = useState("All");
  const [minimumScore, setMinimumScore] = useState(0);
  const [hideSample, setHideSample] = useState(false);

  const [scanMode, setScanMode] = useState("quick");
  const [scanLocation, setScanLocation] = useState("");
  const [scanCompany, setScanCompany] = useState("");
  const [verifyLinks, setVerifyLinks] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [verifyingId, setVerifyingId] = useState<number | null>(null);

  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [schemePref, setSchemePref] = useState<ColorSchemePref>(getInitialScheme);
  const [systemDark, setSystemDark] = useState(() =>
    typeof window !== "undefined" && window.matchMedia("(prefers-color-scheme: dark)").matches
  );

  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const dialogTitleId = useId();
  const mainHeadingId = useId();

  const [chatInput, setChatInput] = useState("");
  const [chatJobId, setChatJobId] = useState<number | null>(null);
  const [chatBusy, setChatBusy] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "Ask me about skill gaps, resume evidence, or which opportunities to prioritize first.",
    },
  ]);

  const [exportSavedOnly, setExportSavedOnly] = useState(false);
  const [exportExcludeSample, setExportExcludeSample] = useState(false);

  useEffect(() => {
    document.title = `${active} | Career Scout AI`;
  }, [active]);

  useEffect(() => {
    applyScheme(schemePref);
  }, [schemePref]);

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = (event: MediaQueryListEvent) => setSystemDark(event.matches);
    media.addEventListener("change", onChange);
    const onStorage = (event: StorageEvent) => {
      if (event.key === "color-scheme") {
        setSchemePref(event.newValue === "light" || event.newValue === "dark" ? event.newValue : "light dark");
      }
    };
    window.addEventListener("storage", onStorage);
    return () => {
      media.removeEventListener("change", onChange);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  // Light-dismiss fallback for browsers without <dialog closedby="any">
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || "closedBy" in HTMLDialogElement.prototype) return;
    let pressedOutside = false;
    const isOutside = (e: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    const onDown = (e: PointerEvent) => {
      pressedOutside = isOutside(e);
    };
    const onUp = (e: PointerEvent) => {
      if (pressedOutside && isOutside(e)) dialog.close();
    };
    dialog.addEventListener("pointerdown", onDown);
    dialog.addEventListener("pointerup", onUp);
    return () => {
      dialog.removeEventListener("pointerdown", onDown);
      dialog.removeEventListener("pointerup", onUp);
    };
  }, []);

  async function refresh() {
    try {
      const [jobRes, profileRes, resumeRes, dashRes, historyRes] = await Promise.all([
        api("/api/jobs"),
        api("/api/profile"),
        api("/api/resume/latest"),
        api("/api/dashboard"),
        api("/api/research/history"),
      ]);
      const loadedJobs: Job[] = await jobRes.json();
      const loadedProfile: Profile = await profileRes.json();
      setJobs(loadedJobs);
      setProfile(loadedProfile);
      setSkillsDraft((loadedProfile.skills || []).join(", "));
      setInterestsDraft((loadedProfile.career_interests || []).join(", "));
      setResume(await resumeRes.json());
      setDashboard(await dashRes.json());
      setHistory(await historyRes.json());
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh().catch((error: Error) => {
      setNotice(`Backend connection issue: ${error.message}`);
      setLoading(false);
    });
  }, []);

  const filteredJobs = useMemo(
    () =>
      jobs.filter((job) => {
        if (!matchesViewCategory(job, active)) return false;
        if (hideSample && job.sample) return false;
        const haystack = `${job.company} ${job.title} ${job.location} ${job.required_skills || ""}`.toLowerCase();
        return (
          (!query || haystack.includes(query.toLowerCase())) &&
          (typeFilter === "All" || job.job_type === typeFilter) &&
          (modeFilter === "All" || job.mode === modeFilter) &&
          (verifyFilter === "All" || job.verification_status === verifyFilter) &&
          job.fit_score >= minimumScore
        );
      }),
    [jobs, active, hideSample, query, typeFilter, modeFilter, verifyFilter, minimumScore]
  );

  function openJobDetails(job: Job) {
    setSelectedJob(job);
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) {
      dialog.showModal();
    }
  }

  function closeJobDetails() {
    const dialog = dialogRef.current;
    if (dialog && dialog.open) {
      dialog.returnValue = "";
      dialog.close();
    }
    setSelectedJob(null);
  }

  async function runScan() {
    setScanning(true);
    setNotice("");
    try {
      const response = await api("/api/research/scan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mode: scanMode,
          location: scanLocation,
          company: scanCompany,
          verify_links: verifyLinks,
        }),
      });
      const data = await response.json();
      setJobs(data.jobs);
      await refresh();
      setNotice(
        data.session.status === "completed"
          ? `Scan complete (${data.session.provider}). ${data.session.result_count} live result(s) processed, ${data.new_count} newly added.`
          : "No search provider key configured. Sample data remains clearly labeled."
      );
    } catch (error: unknown) {
      setNotice(`Scan failed: ${error instanceof Error ? error.message : "Unknown error"}`);
    } finally {
      setScanning(false);
    }
  }

  async function updateJob(job: Job, changes: { saved?: boolean; application_status?: string }) {
    try {
      const response = await api(`/api/jobs/${job.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(changes),
      });
      const updated: Job = await response.json();
      setJobs((current) => current.map((item) => (item.id === job.id ? updated : item)));
      if (selectedJob?.id === job.id) setSelectedJob(updated);
      const dashRes = await api("/api/dashboard");
      setDashboard(await dashRes.json());
    } catch (error: unknown) {
      setNotice(error instanceof Error ? error.message : "Could not update opportunity.");
    }
  }

  async function verifyJobLink(job: Job) {
    setVerifyingId(job.id);
    try {
      const response = await api(`/api/jobs/${job.id}/verify`, { method: "POST" });
      const data = await response.json();
      const updated: Job = data.job;
      setJobs((current) => current.map((item) => (item.id === job.id ? updated : item)));
      if (selectedJob?.id === job.id) setSelectedJob(updated);
      setNotice(
        `Verification for ${updated.title}: ${updated.verification_status} (HTTP ${data.verification?.http_status ?? "N/A"})`
      );
      const dashRes = await api("/api/dashboard");
      setDashboard(await dashRes.json());
    } catch (error: unknown) {
      setNotice(error instanceof Error ? error.message : "Verification failed.");
    } finally {
      setVerifyingId(null);
    }
  }

  async function removeJob(job: Job) {
    try {
      await api(`/api/jobs/${job.id}`, { method: "DELETE" });
      setJobs((current) => current.filter((item) => item.id !== job.id));
      if (selectedJob?.id === job.id) closeJobDetails();
      const dashRes = await api("/api/dashboard");
      setDashboard(await dashRes.json());
      setNotice(`Removed "${job.title}".`);
    } catch (error: unknown) {
      setNotice(error instanceof Error ? error.message : "Could not remove opportunity.");
    }
  }

  async function clearSamples() {
    try {
      const res = await api("/api/jobs/samples", { method: "DELETE" });
      const data = await res.json();
      await refresh();
      setNotice(`Cleared ${data.deleted} sample record(s).`);
    } catch (error: unknown) {
      setNotice(error instanceof Error ? error.message : "Could not clear samples.");
    }
  }

  async function uploadResume(file?: File) {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      setNotice("Analyzing resume...");
      const response = await api("/api/resume/upload", { method: "POST", body: form });
      setResume(await response.json());
      await refresh();
      setNotice("Resume processed and opportunity scores updated.");
    } catch (error: unknown) {
      setNotice(error instanceof Error ? error.message : "Resume upload failed.");
    }
  }

  async function saveProfile(event: React.FormEvent) {
    event.preventDefault();
    if (!profile) return;
    const payload: Profile = {
      ...profile,
      skills: skillsDraft.split(",").map((s) => s.trim()).filter(Boolean),
      career_interests: interestsDraft.split(",").map((s) => s.trim()).filter(Boolean),
    };
    try {
      const res = await api("/api/profile", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const updated: Profile = await res.json();
      setProfile(updated);
      await refresh();
      setNotice("Candidate profile saved and match scores recalculated.");
    } catch (error: unknown) {
      setNotice(error instanceof Error ? error.message : "Failed to save profile.");
    }
  }

  async function sendAdvisorMessage(customPrompt?: string, explicitJobId?: number | null) {
    const text = (customPrompt ?? chatInput).trim();
    if (!text || chatBusy) return;
    const targetJobId = explicitJobId !== undefined ? explicitJobId : chatJobId;
    if (!customPrompt) setChatInput("");

    const userMsg: ChatMessage = { id: `${Date.now()}-u`, role: "user", text };
    setMessages((prev) => [...prev, userMsg]);
    setChatBusy(true);
    try {
      const res = await api("/api/agent/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, job_id: targetJobId }),
      });
      const data = await res.json();
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-a`,
          role: "assistant",
          text: data.reply,
          meta: data.mode === "llm" ? `AI (${data.model})` : "Local Advisor",
        },
      ]);
    } catch (error: unknown) {
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-err`,
          role: "assistant",
          text: `Could not reach Career Scout advisor: ${error instanceof Error ? error.message : "Unknown error"}`,
        },
      ]);
    } finally {
      setChatBusy(false);
    }
  }

  async function exportData(format: string) {
    try {
      const params = new URLSearchParams();
      if (exportSavedOnly) params.set("saved_only", "true");
      if (exportExcludeSample) params.set("exclude_sample", "true");
      const queryStr = params.toString() ? `?${params.toString()}` : "";
      const response = await api(`/api/export/${format}${queryStr}`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `career-scout.${format}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (error: unknown) {
      setNotice(`Export failed: ${error instanceof Error ? error.message : "Unknown error"}`);
    }
  }

  function handleQuickThemeToggle() {
    const currentlyDark = schemePref === "dark" || (schemePref === "light dark" && systemDark);
    const target: "light" | "dark" = currentlyDark ? "light" : "dark";
    const matchesSystem = (target === "dark" && systemDark) || (target === "light" && !systemDark);
    setSchemePref(matchesSystem ? "light dark" : target);
  }

  const effectiveThemeLabel =
    schemePref === "light dark" ? `System (${systemDark ? "dark" : "light"})` : schemePref;

  const cards = [
    ["Total opportunities", dashboard?.total_opportunities ?? 0, `${dashboard?.live_opportunities ?? 0} live · ${dashboard?.sample_opportunities ?? 0} sample`],
    ["Verified open", dashboard?.verified_open ?? 0, "HTTP-confirmed active"],
    ["Strong matches", dashboard?.strong_matches ?? 0, "Fit score 75+"],
    ["Excellent matches", dashboard?.excellent_matches ?? 0, "Fit score 85+"],
  ];

  const isOpportunityView = OPPORTUNITY_VIEWS.has(active);

  return (
    <div className="app">
      <a href={`#${mainHeadingId}`} className="skip-link visually-hidden">
        Skip to main content
      </a>

      <aside className="sidebar" aria-label="Workspace sidebar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">CS</div>
          <div>
            <strong>Career Scout</strong>
            <span>AI Career Intelligence</span>
          </div>
        </div>

        <nav aria-label="Primary">
          {NAV_ITEMS.map(([label, icon]) => (
            <button
              type="button"
              key={label}
              className={active === label ? "active" : ""}
              aria-current={active === label ? "page" : undefined}
              onClick={() => setActive(label)}
            >
              <Icon name={icon} />
              <span>{label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <button type="button" onClick={handleQuickThemeToggle}>
            <Icon name="settings" />
            <span>Theme: {effectiveThemeLabel}</span>
          </button>
          <div className="provider">
            <span className={`status-dot ${dashboard?.provider_configured ? "live" : ""}`} aria-hidden="true" />
            <span>
              {dashboard?.provider_configured
                ? `Live: ${(dashboard.search_providers || []).join(", ")}`
                : "Demo mode"}
            </span>
          </div>
        </div>
      </aside>

      <main>
        <header className="topbar">
          <div>
            <span className="eyebrow">Workspace</span>
            <h1 id={mainHeadingId} tabIndex={-1}>{active}</h1>
          </div>
          <div className="top-actions">
            <select value={scanMode} onChange={(e) => setScanMode(e.target.value)} aria-label="Scan mode">
              <option value="quick">Quick scan</option>
              <option value="deep">Deep research</option>
              <option value="internship">Internship only</option>
              <option value="fulltime">Full-time only</option>
              <option value="ai">AI/ML only</option>
              <option value="all">All opportunities</option>
            </select>
            <button type="button" className="primary" onClick={runScan} disabled={scanning}>
              {scanning ? "Scanning..." : "Run Career Scan"}
            </button>
          </div>
        </header>

        <div role="status" aria-live="polite" className={notice ? "notice" : "visually-hidden"}>
          {notice && (
            <>
              <span>{notice}</span>
              <button type="button" aria-label="Dismiss notice" onClick={() => setNotice("")}>
                ×
              </button>
            </>
          )}
        </div>

        {loading ? (
          <div className="content">
            <section className="panel empty">
              <p>Loading Career Scout workspace...</p>
            </section>
          </div>
        ) : null}

        {!loading && active === "Dashboard" && (
          <div className="content">
            <section className="welcome">
              <div>
                <span className="eyebrow">Career intelligence</span>
                <h2>Your opportunity command center</h2>
                <p>Track verified openings, close skill gaps, and act on the strongest matches.</p>
                <div className="scan-inline">
                  <input
                    aria-label="Target location"
                    placeholder="Location filter (e.g. Bengaluru, Remote)"
                    value={scanLocation}
                    onChange={(e) => setScanLocation(e.target.value)}
                  />
                  <input
                    aria-label="Target company"
                    placeholder="Company (optional, e.g. Sarvam AI)"
                    value={scanCompany}
                    onChange={(e) => setScanCompany(e.target.value)}
                  />
                  <label className="checkbox-inline">
                    <input
                      type="checkbox"
                      checked={verifyLinks}
                      onChange={(e) => setVerifyLinks(e.target.checked)}
                    />
                    <span>Verify links</span>
                  </label>
                </div>
              </div>
              <button type="button" className="primary" onClick={runScan} disabled={scanning}>
                {scanning ? "Researching..." : "Run new career scan"}
              </button>
            </section>

            <section className="metric-grid" aria-label="Key metrics">
              {cards.map(([label, value, detail]) => (
                <article className="metric" key={String(label)}>
                  <span>{label}</span>
                  <strong>{value}</strong>
                  <small>{detail}</small>
                </article>
              ))}
            </section>

            <section className="grid-two">
              <article className="panel">
                <div className="panel-head">
                  <div>
                    <span className="eyebrow">Resume</span>
                    <h3>Resume intelligence</h3>
                  </div>
                  <span className="badge">{dashboard?.resume_status}</span>
                </div>
                {resume?.analysis ? (
                  <>
                    <div className="skill-row">
                      {resume.analysis.skills?.slice(0, 10).map((skill) => (
                        <span className="chip" key={skill}>{skill}</span>
                      ))}
                    </div>
                    <p className="muted">{resume.analysis.professional_summary}</p>
                    <button type="button" className="ghost-btn" onClick={() => setActive("Career Analysis")}>
                      Open Career Analysis &amp; AI Advisor
                    </button>
                  </>
                ) : (
                  <div className="empty">
                    <strong>No resume uploaded</strong>
                    <p>Add a PDF to enable evidence-based matching.</p>
                    <label className="primary upload">
                      <input type="file" accept=".pdf" onChange={(e) => uploadResume(e.target.files?.[0])} />
                      Upload resume
                    </label>
                  </div>
                )}
              </article>

              <article className="panel">
                <div className="panel-head">
                  <div>
                    <span className="eyebrow">Priority</span>
                    <h3>Top opportunities</h3>
                  </div>
                  <button type="button" className="ghost-btn" onClick={() => setActive("Live Opportunities")}>
                    View all
                  </button>
                </div>
                <div className="opportunity-mini">
                  {jobs.slice(0, 4).map((job) => (
                    <button type="button" key={job.id} onClick={() => openJobDetails(job)}>
                      <div>
                        <strong>{job.title}</strong>
                        <span>
                          {job.company} · {job.verification_status}
                          {job.sample ? " · SAMPLE" : ""}
                        </span>
                      </div>
                      <b>{job.fit_score}%</b>
                    </button>
                  ))}
                </div>
              </article>
            </section>
          </div>
        )}

        {!loading && active === "My Resume" && (
          <div className="content">
            <section className="panel upload-panel">
              <div>
                <span className="eyebrow">Primary candidate source</span>
                <h2>Resume intelligence</h2>
                <p className="muted">Upload a PDF to extract skills, projects, education, and evidence.</p>
              </div>
              <label className="primary upload">
                <input type="file" accept=".pdf" onChange={(e) => uploadResume(e.target.files?.[0])} />
                Upload or replace PDF
              </label>
            </section>
            {resume?.filename && (
              <section className="grid-two">
                <article className="panel">
                  <h3>Resume details</h3>
                  <dl>
                    <dt>File</dt>
                    <dd>{resume.filename}</dd>
                    <dt>Pages</dt>
                    <dd>{resume.page_count}</dd>
                    <dt>OCR used</dt>
                    <dd>{resume.ocr_used ? "Yes" : "No"}</dd>
                    <dt>Analyzer</dt>
                    <dd>{resume.analysis?.analysis_source || "deterministic"}</dd>
                    <dt>Email</dt>
                    <dd>{resume.analysis?.contact?.email || "Not found"}</dd>
                    <dt>GitHub</dt>
                    <dd>{resume.analysis?.contact?.github || "Not found"}</dd>
                  </dl>
                  {resume.error && <p className="warning">{resume.error}</p>}
                </article>
                <article className="panel">
                  <h3>Extracted skills ({resume.analysis?.skills?.length ?? 0})</h3>
                  <div className="skill-row">
                    {resume.analysis?.skills?.map((skill) => (
                      <span className="chip" key={skill}>{skill}</span>
                    ))}
                  </div>
                  <h3>Strongest evidence</h3>
                  <ul>
                    {resume.analysis?.strongest_projects?.length ? (
                      resume.analysis.strongest_projects.map((item, i) => <li key={i}>{item}</li>)
                    ) : (
                      <li>No dedicated project lines parsed yet.</li>
                    )}
                  </ul>
                </article>
              </section>
            )}
          </div>
        )}

        {!loading && active === "Career Analysis" && (
          <div className="content">
            <section className="grid-two">
              <article className="panel">
                <span className="eyebrow">Readiness &amp; Tracks</span>
                <h2>Career readiness report</h2>
                <p className="muted">
                  {resume?.analysis?.career_readiness ||
                    "Upload a resume or update your skills in Settings to generate a tailored readiness report."}
                </p>
                <h3>Recommended directions</h3>
                <div className="skill-row">
                  {(resume?.analysis?.recommended_directions || profile?.career_interests || []).slice(0, 6).map((dir) => (
                    <span className="chip" key={dir}>{dir}</span>
                  ))}
                </div>
                <h3>Priority skill gaps</h3>
                <div className="skill-row">
                  {(resume?.analysis?.missing_skills || ["Docker", "AWS", "System Design", "Pytest"]).map((gap) => (
                    <span className="chip chip-warn" key={gap}>{gap}</span>
                  ))}
                </div>
                <h3>Resume verification notes</h3>
                <ul>
                  {(resume?.analysis?.unsupported_claims || [
                    "Quantify project outcomes with latency, accuracy, or user metrics.",
                    "Include live GitHub or demo links for independent verification.",
                  ]).map((note, idx) => (
                    <li key={idx}>{note}</li>
                  ))}
                </ul>
              </article>

              <article className="panel advisor-panel">
                <div className="panel-head">
                  <div>
                    <span className="eyebrow">Interactive Agent</span>
                    <h3>Career Scout AI Advisor</h3>
                  </div>
                  <span className="badge">
                    {dashboard?.llm_configured ? "LLM Connected" : "Local Advisor"}
                  </span>
                </div>

                <div className="advisor-prompts">
                  <button
                    type="button"
                    className="ghost-btn"
                    onClick={() => sendAdvisorMessage("What skills am I missing?")}
                  >
                    Skill gaps
                  </button>
                  <button
                    type="button"
                    className="ghost-btn"
                    onClick={() => sendAdvisorMessage("Audit my resume evidence")}
                  >
                    Audit resume
                  </button>
                  <button
                    type="button"
                    className="ghost-btn"
                    onClick={() => sendAdvisorMessage("Which top jobs should I apply to first?")}
                  >
                    Prioritize jobs
                  </button>
                </div>

                {chatJobId && (
                  <div className="focus-pill">
                    <span>
                      Focused role: {jobs.find((j) => j.id === chatJobId)?.title || `#${chatJobId}`}
                    </span>
                    <button type="button" onClick={() => setChatJobId(null)} aria-label="Clear focused role">
                      ×
                    </button>
                  </div>
                )}

                <div className="chat-log" aria-live="polite">
                  {messages.map((msg) => (
                    <div key={msg.id} className={`chat-bubble ${msg.role}`}>
                      <div className="chat-meta">
                        <strong>{msg.role === "user" ? "You" : msg.meta || "Career Scout"}</strong>
                      </div>
                      <pre className="chat-text">{msg.text}</pre>
                    </div>
                  ))}
                </div>

                <form
                  className="chat-form"
                  onSubmit={(e) => {
                    e.preventDefault();
                    sendAdvisorMessage();
                  }}
                >
                  <label htmlFor="advisor-input" className="visually-hidden">
                    Ask Career Scout AI
                  </label>
                  <input
                    id="advisor-input"
                    placeholder="Ask about skill gaps, resume bullets, or a specific role..."
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    disabled={chatBusy}
                  />
                  <button type="submit" className="primary" disabled={chatBusy || !chatInput.trim()}>
                    {chatBusy ? "Thinking..." : "Ask"}
                  </button>
                </form>
              </article>
            </section>
          </div>
        )}

        {!loading && isOpportunityView && (
          <div className="content">
            <search>
              <section className="filters" aria-label="Opportunity filters">
                <input
                  aria-label="Search opportunities"
                  placeholder="Search company, role, skill, or location"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
                <select aria-label="Job type filter" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
                  <option value="All">All types</option>
                  <option value="Internship">Internship</option>
                  <option value="Full-time">Full-time</option>
                </select>
                <select aria-label="Work mode filter" value={modeFilter} onChange={(e) => setModeFilter(e.target.value)}>
                  <option value="All">All modes</option>
                  <option value="Remote">Remote</option>
                  <option value="Hybrid">Hybrid</option>
                  <option value="On-site">On-site</option>
                </select>
                <select
                  aria-label="Verification status filter"
                  value={verifyFilter}
                  onChange={(e) => setVerifyFilter(e.target.value)}
                >
                  <option value="All">All statuses</option>
                  <option value="VERIFIED OPEN">VERIFIED OPEN</option>
                  <option value="LIKELY OPEN">LIKELY OPEN</option>
                  <option value="UNVERIFIED">UNVERIFIED</option>
                  <option value="WATCHLIST">WATCHLIST</option>
                  <option value="CLOSED">CLOSED</option>
                </select>
                <label>
                  Min fit
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={minimumScore}
                    onChange={(e) => setMinimumScore(Number(e.target.value))}
                  />
                  <b>{minimumScore}%</b>
                </label>
              </section>
            </search>

            <div className="result-count">
              <strong>{filteredJobs.length}</strong>
              <span>opportunities in {active}</span>
              <div className="result-tools">
                <label className="checkbox-inline">
                  <input
                    type="checkbox"
                    checked={hideSample}
                    onChange={(e) => setHideSample(e.target.checked)}
                  />
                  <span>Hide sample data</span>
                </label>
                {(dashboard?.sample_opportunities ?? 0) > 0 && (
                  <button type="button" className="ghost-btn" onClick={clearSamples}>
                    Clear samples
                  </button>
                )}
              </div>
            </div>

            {filteredJobs.length === 0 ? (
              <section className="panel empty">
                <strong>No matching opportunities in {active}</strong>
                <p>Adjust filters, uncheck &quot;Hide sample data&quot;, or run a Career Scan.</p>
              </section>
            ) : (
              <section className="job-grid">
                {filteredJobs.map((job) => {
                  const extUrl = safeExternalUrl(job.official_url);
                  return (
                    <article className="job-card" key={job.id}>
                      <div className="job-head">
                        <div className="company-logo" aria-hidden="true">
                          {job.company.slice(0, 2).toUpperCase() || "CO"}
                        </div>
                        <div>
                          <h3>{job.title}</h3>
                          <p>{job.company}</p>
                        </div>
                        <button
                          type="button"
                          className={job.saved ? "save saved" : "save"}
                          aria-label={job.saved ? `Unsave ${job.title}` : `Save ${job.title}`}
                          aria-pressed={job.saved}
                          onClick={() => updateJob(job, { saved: !job.saved })}
                        >
                          {job.saved ? "◆" : "◇"}
                        </button>
                      </div>

                      <div className="job-tags">
                        <span>{job.job_type}</span>
                        <span>{job.mode}</span>
                        <span>{job.location}</span>
                      </div>

                      {job.sample && <div className="sample">SAMPLE DATA</div>}

                      <div className="score-row">
                        <div>
                          <span>Fit score</span>
                          <strong>{job.fit_score}%</strong>
                        </div>
                        <div className="progress" aria-hidden="true">
                          <i style={{ width: `${job.fit_score}%` }} />
                        </div>
                      </div>

                      <p className="match-reason">{job.match_reason}</p>

                      <div className="job-meta">
                        <span className={`verify ${job.verification_status.toLowerCase().replace(/\s+/g, "-")}`}>
                          {job.verification_status}
                        </span>
                        <span>{job.eligibility_status}</span>
                      </div>

                      <div className="job-actions">
                        <div className="job-action-links">
                          {extUrl ? (
                            <a href={extUrl} target="_blank" rel="noreferrer">
                              Official
                            </a>
                          ) : (
                            <span className="muted">No URL</span>
                          )}
                          <button type="button" className="ghost-btn" onClick={() => openJobDetails(job)}>
                            Details
                          </button>
                          <button
                            type="button"
                            className="ghost-btn"
                            disabled={verifyingId === job.id || !extUrl}
                            onClick={() => verifyJobLink(job)}
                          >
                            {verifyingId === job.id ? "..." : "Verify"}
                          </button>
                        </div>
                        <select
                          aria-label={`Application status for ${job.title}`}
                          value={job.application_status}
                          onChange={(e) => updateJob(job, { application_status: e.target.value })}
                        >
                          <option>Interested</option>
                          <option>To Apply</option>
                          <option>Applied</option>
                          <option>Assessment</option>
                          <option>Interview</option>
                          <option>Rejected</option>
                          <option>Selected</option>
                          <option>Archived</option>
                        </select>
                      </div>
                    </article>
                  );
                })}
              </section>
            )}
          </div>
        )}

        {!loading && active === "Settings" && (
          <div className="content">
            <section className="panel settings-panel">
              <div>
                <span className="eyebrow">Profile &amp; Agent Configuration</span>
                <h2>Candidate &amp; API settings</h2>
              </div>

              {profile && (
                <form onSubmit={saveProfile}>
                  <div className="field">
                    <label htmlFor="prof-name">Name</label>
                    <input
                      id="prof-name"
                      name="name"
                      autoComplete="name"
                      value={profile.name}
                      onChange={(e) => setProfile({ ...profile, name: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="prof-edu">Education</label>
                    <input
                      id="prof-edu"
                      name="education"
                      value={profile.education}
                      onChange={(e) => setProfile({ ...profile, education: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="prof-inst">Institution</label>
                    <input
                      id="prof-inst"
                      name="institution"
                      value={profile.institution}
                      onChange={(e) => setProfile({ ...profile, institution: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="prof-deg">Degree</label>
                    <input
                      id="prof-deg"
                      name="degree"
                      value={profile.degree}
                      onChange={(e) => setProfile({ ...profile, degree: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="prof-grad">Graduation year</label>
                    <input
                      id="prof-grad"
                      name="graduation_year"
                      type="number"
                      min={1990}
                      max={2040}
                      value={profile.graduation_year || ""}
                      onChange={(e) =>
                        setProfile({ ...profile, graduation_year: Number(e.target.value) || 2028 })
                      }
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="prof-status">Academic status</label>
                    <input
                      id="prof-status"
                      name="academic_status"
                      value={profile.academic_status}
                      onChange={(e) => setProfile({ ...profile, academic_status: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="prof-cgpa">CGPA</label>
                    <input
                      id="prof-cgpa"
                      name="cgpa"
                      type="number"
                      step="0.01"
                      min={0}
                      max={10}
                      value={profile.cgpa}
                      onChange={(e) => setProfile({ ...profile, cgpa: Number(e.target.value) || 0 })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="prof-loc">Location</label>
                    <input
                      id="prof-loc"
                      name="location"
                      value={profile.location}
                      onChange={(e) => setProfile({ ...profile, location: e.target.value })}
                    />
                  </div>
                  <div className="field field-wide">
                    <label htmlFor="prof-skills">Skills (comma-separated)</label>
                    <input
                      id="prof-skills"
                      name="skills"
                      value={skillsDraft}
                      onChange={(e) => setSkillsDraft(e.target.value)}
                    />
                  </div>
                  <div className="field field-wide">
                    <label htmlFor="prof-interests">Career interests (comma-separated)</label>
                    <input
                      id="prof-interests"
                      name="career_interests"
                      value={interestsDraft}
                      onChange={(e) => setInterestsDraft(e.target.value)}
                    />
                  </div>
                  <div className="field-wide">
                    <button className="primary" type="submit">
                      Save profile &amp; rescore matches
                    </button>
                  </div>
                </form>
              )}

              <div className="env-note">
                <strong>Appearance preference</strong>
                <div className="theme-choices" role="radiogroup" aria-label="Color theme">
                  <label className="checkbox-inline">
                    <input
                      type="radio"
                      name="theme-pref"
                      checked={schemePref === "light dark"}
                      onChange={() => setSchemePref("light dark")}
                    />
                    <span>System ({systemDark ? "dark" : "light"})</span>
                  </label>
                  <label className="checkbox-inline">
                    <input
                      type="radio"
                      name="theme-pref"
                      checked={schemePref === "light"}
                      onChange={() => setSchemePref("light")}
                    />
                    <span>Light</span>
                  </label>
                  <label className="checkbox-inline">
                    <input
                      type="radio"
                      name="theme-pref"
                      checked={schemePref === "dark"}
                      onChange={() => setSchemePref("dark")}
                    />
                    <span>Dark</span>
                  </label>
                </div>
              </div>

              <div className="env-note">
                <strong>Live search &amp; AI provider status</strong>
                <p>
                  Search providers:{" "}
                  <code>
                    {dashboard?.search_providers?.length
                      ? dashboard.search_providers.join(", ")
                      : "None configured (Demo mode)"}
                  </code>{" "}
                  | AI Advisor:{" "}
                  <code>{dashboard?.llm_configured ? "OpenAI-compatible LLM active" : "Local deterministic advisor"}</code>
                </p>
                <p>
                  Configure <code>TAVILY_API_KEY</code>, <code>BRAVE_API_KEY</code>, <code>BING_API_KEY</code>, and/or{" "}
                  <code>OPENAI_API_KEY</code> in <code>.env</code> and restart the backend.
                </p>
              </div>
            </section>
          </div>
        )}

        {!loading && active === "Research History" && (
          <div className="content">
            <section className="panel">
              <div className="panel-head history-head">
                <div>
                  <h3>Research history</h3>
                  <div className="export-opts">
                    <label className="checkbox-inline">
                      <input
                        type="checkbox"
                        checked={exportSavedOnly}
                        onChange={(e) => setExportSavedOnly(e.target.checked)}
                      />
                      <span>Saved only</span>
                    </label>
                    <label className="checkbox-inline">
                      <input
                        type="checkbox"
                        checked={exportExcludeSample}
                        onChange={(e) => setExportExcludeSample(e.target.checked)}
                      />
                      <span>Exclude sample</span>
                    </label>
                  </div>
                </div>
                <div>
                  <button type="button" onClick={() => exportData("csv")}>Export CSV</button>
                  <button type="button" onClick={() => exportData("xlsx")}>Export Excel</button>
                  <button type="button" onClick={() => exportData("pdf")}>Export PDF</button>
                  <button type="button" onClick={() => exportData("json")}>Export JSON</button>
                </div>
              </div>

              {history.length ? (
                <table>
                  <caption>Recent career research scan sessions</caption>
                  <thead>
                    <tr>
                      <th scope="col">Date</th>
                      <th scope="col">Mode</th>
                      <th scope="col">Provider</th>
                      <th scope="col">Status</th>
                      <th scope="col">Live results</th>
                      <th scope="col">Coverage</th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.map((item) => (
                      <tr key={item.id}>
                        <td>{item.created_at?.replace("T", " ").slice(0, 16)}</td>
                        <td>{item.mode}</td>
                        <td>{item.provider}</td>
                        <td>{item.status}</td>
                        <td>{item.result_count}</td>
                        <td>
                          {item.coverage?.[0]?.detail ||
                            `${item.coverage?.filter((c) => c.status === "SEARCHED").length || 0} query batch(es)`}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <div className="empty">
                  <strong>No research scans yet</strong>
                  <p>Run a career scan to create history.</p>
                </div>
              )}
            </section>
          </div>
        )}
      </main>

      <dialog
        ref={dialogRef}
        className="job-dialog"
        aria-labelledby={dialogTitleId}
        onClose={() => setSelectedJob(null)}
        {...({ closedby: "any" } as Record<string, string>)}
      >
        {selectedJob && (
          <div className="dialog-body">
            <div className="dialog-head">
              <div>
                <span className="eyebrow">{selectedJob.company}</span>
                <h1 id={dialogTitleId}>{selectedJob.title}</h1>
              </div>
              <button type="button" className="ghost-btn" onClick={closeJobDetails} autoFocus>
                Close
              </button>
            </div>

            <div className="job-tags">
              <span>{selectedJob.job_type}</span>
              <span>{selectedJob.mode}</span>
              <span>{selectedJob.location}</span>
              <span>Fit: {selectedJob.fit_score}%</span>
              {selectedJob.sample && <span className="sample">SAMPLE DATA</span>}
            </div>

            <p className="muted">{selectedJob.description || selectedJob.match_reason}</p>

            <dl>
              <dt>Verification</dt>
              <dd>{selectedJob.verification_status}</dd>
              <dt>Eligibility</dt>
              <dd>{selectedJob.eligibility_status} — {selectedJob.eligibility || "Confirm on official site"}</dd>
              <dt>Skills</dt>
              <dd>{selectedJob.required_skills || "Not specified"}</dd>
              <dt>Compensation</dt>
              <dd>{selectedJob.salary || "Not stated"}</dd>
              <dt>Deadline</dt>
              <dd>{selectedJob.deadline || "Not stated"}</dd>
              <dt>Category</dt>
              <dd>{selectedJob.company_category || "General"}</dd>
            </dl>

            <div className="dialog-actions">
              {safeExternalUrl(selectedJob.official_url) && (
                <a
                  className="primary"
                  href={safeExternalUrl(selectedJob.official_url)!}
                  target="_blank"
                  rel="noreferrer"
                >
                  Open official posting
                </a>
              )}
              <button
                type="button"
                className="ghost-btn"
                onClick={() => verifyJobLink(selectedJob)}
                disabled={verifyingId === selectedJob.id}
              >
                {verifyingId === selectedJob.id ? "Verifying..." : "Verify live link"}
              </button>
              <button
                type="button"
                className="ghost-btn"
                onClick={() => {
                  const id = selectedJob.id;
                  const title = selectedJob.title;
                  closeJobDetails();
                  setChatJobId(id);
                  setActive("Career Analysis");
                  sendAdvisorMessage(`Evaluate my fit and action plan for ${title}`, id);
                }}
              >
                Ask AI about this role
              </button>
              <button type="button" className="danger-btn" onClick={() => removeJob(selectedJob)}>
                Delete
              </button>
            </div>
          </div>
        )}
      </dialog>
    </div>
  );
}

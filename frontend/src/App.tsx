import { useEffect, useState } from "react";
import { Activity, ArrowRight, BriefcaseBusiness, ChartNoAxesCombined, Clock3, FileText, Search, Sparkles, Trash2 } from "lucide-react";

type Run = { run_id: string; status: string; original_request?: string; created_at?: string };
type Interrupt = { kind: string; questions?: string[]; round?: number; plan?: Record<string, unknown> } | null;
type Session = { run_id: string; status: string; interrupt: Interrupt; brief?: any; markdown_report?: string };
const API = "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, { ...init, headers: { "Content-Type": "application/json", ...init?.headers } });
  if (response.status === 204) return undefined as T;
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
  return body as T;
}

export default function App() {
  const [history, setHistory] = useState<Run[]>([]);
  const [session, setSession] = useState<Session | null>(null);
  const [query, setQuery] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function refreshHistory() {
    try { setHistory(await request<Run[]>("/api/runs")); } catch { /* API may still be starting. */ }
  }
  useEffect(() => { void refreshHistory(); }, []);

  async function startRun(event: React.FormEvent) {
    event.preventDefault();
    if (query.trim().length < 3) return;
    setBusy(true); setError("");
    try {
      const run = await request<Session>("/api/runs", { method: "POST", body: JSON.stringify({ request: query.trim() }) });
      setSession(run); setAnswers({}); await refreshHistory();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to start this scout run."); }
    finally { setBusy(false); }
  }

  async function resume(path: string, body: unknown) {
    if (!session) return;
    setBusy(true); setError("");
    try {
      const next = await request<Session>(`/api/runs/${session.run_id}/${path}`, { method: "POST", body: JSON.stringify(body) });
      setSession(next); setAnswers({}); await refreshHistory();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to continue this run."); }
    finally { setBusy(false); }
  }

  async function openRun(runId: string) {
    setBusy(true); setError("");
    try { setSession(await request<Session>(`/api/runs/${runId}`)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to open this run."); }
    finally { setBusy(false); }
  }

  async function deleteRun(runId: string) {
    if (!window.confirm("Delete this recent scan and its saved report?")) return;
    setError("");
    try {
      await request<void>(`/api/runs/${runId}`, { method: "DELETE" });
      if (session?.run_id === runId) setSession(null);
      await refreshHistory();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to delete this scan."); }
  }

  const brief = session?.brief;
  return <div className="app-shell">
    <aside className="sidebar">
      <a className="brand" href="#top"><span className="brand-mark"><Sparkles size={19} /></span><span>talent<span className="brand-accent">scout</span></span></a>
      <div className="workspace-label">WORKSPACE</div>
      <button className="nav-item active"><ChartNoAxesCombined size={18} /> Market overview</button>
      <button className="nav-item" onClick={() => { setSession(null); setQuery(""); }}><Search size={18} /> New market scan</button>
      <div className="sidebar-rule" />
      <div className="history-heading"><span>RECENT SCANS</span><span className="history-count">{history.length}</span></div>
      <div className="history-list">{history.map((item) => <div className={`history-item-row ${session?.run_id === item.run_id ? "selected" : ""}`} key={item.run_id}><button className="history-item" onClick={() => void openRun(item.run_id)}><span className="history-dot" /><span className="history-copy"><strong>{item.original_request || item.run_id.slice(0, 8)}</strong><small>{item.status.replace(/_/g, " ")}</small></span></button><button className="history-delete" aria-label={`Delete ${item.original_request || "scan"}`} title="Delete scan" onClick={() => void deleteRun(item.run_id)}><Trash2 size={14} /></button></div>)}</div>
      <div className="sidebar-bottom"><div className="status-indicator" /><div><strong>Scout engine</strong><small>Ready for a new brief</small></div></div>
    </aside>

    <main id="top" className="main-content">
      <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> <strong>Market overview</strong></div><div className="topbar-meta"><span className="live-dot" /> Live data agent</div></header>
      <div className="page-wrap">
        <div className="page-intro"><div><div className="eyebrow"><span className="eyebrow-line" /> TALENT INTELLIGENCE</div><h1>Know your market<span className="pink-dot">.</span></h1><p>Turn a hiring question into a clear, evidence-backed market brief.</p></div><div className="intro-icon"><ChartNoAxesCombined size={26} /></div></div>

        {!session && <section className="search-card">
          <div className="search-card-heading"><div className="search-icon"><BriefcaseBusiness size={19} /></div><div><h2>Start a market scan</h2><p>Tell us the role and location you want to understand.</p></div></div>
          <form onSubmit={(event) => void startRun(event)}>
            <label className="input-label" htmlFor="market-query">HIRING REQUEST</label>
            <div className="query-input-wrap"><Search size={19} /><input id="market-query" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="e.g. Senior Data Analyst jobs in Bangalore, India" maxLength={500} /><button className="submit-button" disabled={busy || query.trim().length < 3}>{busy ? "Starting…" : "Build brief"}<ArrowRight size={16} /></button></div>
            <div className="input-hint"><span><Sparkles size={13} /> Specific roles give you sharper insights</span><span>{query.length}/500</span></div>
          </form>
          <div className="example-row"><span>TRY AN EXAMPLE</span>{["Data Analyst · Bangalore", "Engineer · Texas"].map((example) => <button key={example} onClick={() => setQuery(example.replace(" · ", " jobs in "))}>{example}</button>)}</div>
        </section>}

        {session && !brief && <section className="result-card">
          <div className="result-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> SCOUT RUN</div><h2>{session.status === "clarification" ? "A little more context" : session.status === "plan_approval" ? "Review your search plan" : "Working on your brief"}</h2><p>{session.status === "clarification" ? "A couple of details will help us search the right talent pool." : session.status === "plan_approval" ? "Confirm the search scope before we fetch live job postings." : session.status.replace(/_/g, " ")}</p></div><button className="quiet-button" onClick={() => setSession(null)}>New scan</button></div>
          {session.interrupt?.kind === "clarification" && <form className="clarification-form" onSubmit={(event) => { event.preventDefault(); void resume("clarification", { answers }); }}>
            {(session.interrupt.questions || []).map((question) => <label className="field-label" key={question}>{question}<input required value={answers[question] || ""} onChange={(event) => setAnswers({ ...answers, [question]: event.target.value })} placeholder="Your answer" /></label>)}
            <button className="submit-button" disabled={busy || Object.keys(answers).length === 0}>Continue search <ArrowRight size={16} /></button>
          </form>}
          {session.interrupt?.kind === "plan_approval" && <div className="plan-box"><pre>{JSON.stringify(session.interrupt.plan, null, 2)}</pre><button className="submit-button" disabled={busy} onClick={() => void resume("plan", { approved: true })}>Approve and fetch <ArrowRight size={16} /></button></div>}
          {!session.interrupt && <div className="progress-box"><div className="spinner" /><span>Preparing the market report. This may take a few minutes for larger searches. Current state: {session.status.replace(/_/g, " ")}.</span></div>}
        </section>}

        {brief && <section className="report-grid">
          <div className="report-main"><div className="report-title-row"><div><div className="eyebrow"><span className="eyebrow-line" /> MARKET BRIEF</div><h2>{brief.role}</h2><p className="location-line">{brief.location} <span>·</span> {brief.relevant_postings} unique postings analysed</p></div><div className="outlook-pill">{brief.hiring_outlook}</div></div>
            <div className="summary-panel"><div className="summary-top"><Sparkles size={16} /><span>MARKET SUMMARY</span></div><p>{brief.summary}</p></div>
            <div className="section-title"><h3>Demand signals</h3><span>From retrieved postings</span></div>
            <div className="stats-row"><div className="stat-card"><span className="stat-label">UNIQUE POSTINGS</span><strong>{brief.relevant_postings}</strong><small>Observed API sample</small></div><div className="stat-card"><span className="stat-label">PAY DISCLOSURE</span><strong>{brief.salary.disclosure_rate}%</strong><small>{brief.salary.verified_salary_count} verified annual records</small></div><div className="stat-card"><span className="stat-label">TOP SKILLS FOUND</span><strong>{brief.top_skills.length}</strong><small>From available descriptions</small></div></div>
            <div className="section-title"><h3>Skills employers mention</h3><span>Counts are per posting</span></div>
            <div className="skill-list">{brief.top_skills.map((skill: any, index: number) => <div className="skill-row" key={skill.skill}><span className="skill-rank">{String(index + 1).padStart(2, "0")}</span><strong>{skill.skill}</strong><div className="skill-track"><span style={{ width: `${Math.max(skill.percentage, 2)}%` }} /></div><b>{skill.percentage}%</b></div>)}</div>
            <div className="section-title"><h3>Evidence and findings</h3><span>Traceable to source postings</span></div>
            <div className="insight-list">{brief.insights.map((insight: any, index: number) => <article className="insight-card" key={index}><div><span className={`confidence ${insight.confidence.toLowerCase()}`}>{insight.confidence} confidence</span><p>{insight.finding}</p><small>{insight.explanation}</small></div><span className="evidence-count">{insight.evidence_count} ads</span></article>)}</div>
          </div>
          <aside className="report-side"><div className="side-card salary-card"><div className="side-card-heading"><span className="side-icon pink"><ChartNoAxesCombined size={17} /></span><h3>Compensation</h3></div>{brief.salary.median == null ? <><p className="empty-value">Not enough verified annual pay data.</p>{brief.salary.indicative_band && <div className="indicative-salary"><span>INDICATIVE PLANNING RANGE</span><strong>{brief.salary.indicative_band}</strong><small>{brief.salary.indicative_basis}</small></div>}</> : <><div className="salary-median"><span>MEDIAN</span><strong>{Math.round(brief.salary.median).toLocaleString()} <small>{brief.salary.currency}</small></strong></div><div className="salary-range"><span>LOW</span><strong>{Math.round(brief.salary.minimum).toLocaleString()}</strong><div className="range-line"><i /></div><span>HIGH</span><strong>{Math.round(brief.salary.maximum).toLocaleString()}</strong></div></>}<div className="salary-footnote">Predicted excluded: {brief.salary.predicted_salary_count} · Unverified excluded: {brief.salary.unverified_salary_count}</div></div>
            <div className="side-card"><div className="side-card-heading"><span className="side-icon"><BriefcaseBusiness size={17} /></span><h3>Top employers</h3></div>{brief.top_employers.map((employer: any) => <div className="employer-row" key={employer.company}><span>{employer.company}</span><b>{employer.posting_count} · {employer.percentage}%</b></div>)}{brief.top_employers.length === 0 && <p className="empty-value">Employer names unavailable.</p>}</div>
            <div className="side-card recommendation-card"><div className="side-card-heading"><span className="side-icon pink"><Sparkles size={17} /></span><h3>Recommended focus</h3></div><strong>{brief.recommendations.suggested_job_title}</strong><p>{brief.recommendations.salary_band}</p><div className="tag-list">{brief.recommendations.top_skills.map((skill: string) => <span key={skill}>{skill}</span>)}</div></div>
            <div className="side-card notes-card"><div className="side-card-heading"><span className="side-icon"><FileText size={17} /></span><h3>Limitations</h3></div>{brief.limitations.map((item: string) => <p key={item}>• {item}</p>)}</div>
            <a className="download-link" href={`data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(brief, null, 2))}`} download="talent-market-brief.json"><FileText size={16} /> Download JSON brief</a>
            <a className="download-link" href={`data:text/markdown;charset=utf-8,${encodeURIComponent(session.markdown_report || "")}`} download="talent-market-brief.md"><FileText size={16} /> Download Markdown brief</a>
          </aside>
        </section>}

        {!session && <div className="feature-row"><div className="feature"><span><Activity size={17} /></span><div><strong>Live job signals</strong><small>Public postings, sourced from Adzuna</small></div></div><div className="feature"><span><Clock3 size={17} /></span><div><strong>Human in the loop</strong><small>Clarify and approve before search</small></div></div><div className="feature"><span><FileText size={17} /></span><div><strong>Evidence-backed reports</strong><small>Every finding traces to job ads</small></div></div></div>}
        {error && <div className="error-toast" role="alert">{error}</div>}
        <footer className="page-footer"><span>Talent Market Scout</span><span>Market signals are directional and based on available source postings.</span></footer>
      </div>
    </main>
  </div>;
}

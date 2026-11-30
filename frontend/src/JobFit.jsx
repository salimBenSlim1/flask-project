import { useState } from "react";
import * as api from "./api";

const STATUS_LABELS = { match: "Supported", partial: "Partial", missing: "Not shown" };

function JobCard({ recommendation }) {
  const { job, score, summary, requirements } = recommendation;
  return (
    <article className="card job-result">
      <header className="job-result-head">
        <div>
          <p className="job-eyebrow">{job.company}</p>
          <h2>{job.title}</h2>
          <p className="job-result-meta">{[job.location, job.job_type, job.level, job.salary].filter(Boolean).join(" · ")}</p>
        </div>
        <div className="job-fit-score"><strong>{score}</strong><span>% fit</span></div>
      </header>
      <p className="job-match-summary">{summary}</p>
      <ul className="job-match-list">
        {requirements.map((item, index) => (
          <li key={`${item.requirement}-${index}`}>
            <span className={`requirement-status ${item.status}`}>{STATUS_LABELS[item.status]}</span>
            <span className="job-match-detail"><strong>{item.requirement}</strong>{item.cv_evidence && <small>CV: “{item.cv_evidence}”</small>}</span>
          </li>
        ))}
      </ul>
      <footer className="job-result-footer">
        <span>Source: <strong>Jobicy</strong>{job.published_at ? ` · ${new Date(job.published_at).toLocaleDateString()}` : ""}</span>
        <a href={job.source_url} target="_blank" rel="noreferrer">View listing ↗</a>
      </footer>
    </article>
  );
}

function Report({ report }) {
  return (
    <section className="job-report" aria-live="polite">
      <div className="job-score card">
        <div className="score-ring" aria-label={`Advisory fit score ${report.score} out of 100`}>
          <strong>{report.score}</strong><span>/ 100</span>
        </div>
        <div><p className="job-eyebrow">ADVISORY FIT SCORE</p><h2>Your experience, mapped to the role</h2><p className="muted">{report.summary}</p><p className="small-note muted">{report.score_method}</p></div>
      </div>

      <section className="card requirements-card">
        <div className="report-heading"><h2>Role requirements</h2><p className="muted">Evidence is quoted from your CV.</p></div>
        <ul className="requirement-list">
          {report.requirements.map((item, index) => (
            <li key={`${item.requirement}-${index}`} className="requirement-row">
              <div className="requirement-title"><span>{item.requirement}</span><span className={`requirement-status ${item.status}`}>{STATUS_LABELS[item.status]}</span></div>
              {item.cv_evidence ? <blockquote>“{item.cv_evidence}”</blockquote> : <p className="muted small-note">No direct evidence found in the CV text.</p>}
            </li>
          ))}
        </ul>
      </section>

      {report.recommendations?.length > 0 && <section className="card"><h2>Ways to strengthen your application</h2><ul className="job-bullets">{report.recommendations.map((item, i) => <li key={i}>{item}</li>)}</ul></section>}
      {report.interview_questions?.length > 0 && <section className="card"><h2>Questions to prepare for</h2><ul className="job-bullets">{report.interview_questions.map((item, i) => <li key={i}>{item}</li>)}</ul></section>}
      <p className="job-disclaimer">{report.disclaimer}</p>
    </section>
  );
}

export default function JobFit() {
  const [mode, setMode] = useState("discover");
  const [cv, setCv] = useState(null);
  const [description, setDescription] = useState("");
  const [query, setQuery] = useState("");
  const [geo, setGeo] = useState("anywhere");
  const [report, setReport] = useState(null);
  const [matches, setMatches] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function selectCv(file) {
    setCv(file);
    setReport(null);
    setMatches(null);
    setError("");
  }

  async function discover(event) {
    event.preventDefault();
    if (!cv || busy) return;
    setBusy(true);
    setMatches(null);
    setError("");
    try {
      const result = await api.recommendJobs(cv, { query: query.trim(), geo });
      setMatches(result.jobs || []);
    } catch (err) {
      setError(`${err.message || "We couldn't find matching jobs. Please try again."}${err.requestId ? ` Reference ID: ${err.requestId}.` : ""}`);
    } finally {
      setBusy(false);
    }
  }

  async function scoreOne(event) {
    event.preventDefault();
    if (!cv || !description.trim() || busy) return;
    setBusy(true);
    setError("");
    setReport(null);
    try {
      setReport(await api.analyzeJob(cv, description.trim()));
    } catch (err) {
      setError(`${err.message || "We couldn't analyze this job. Please try again."}${err.requestId ? ` Reference ID: ${err.requestId}.` : ""}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="job-fit-page">
      <header className="job-fit-intro">
        <p className="job-eyebrow">YOUR NEXT OPPORTUNITY</p>
        <h1>Find roles that fit your experience.</h1>
        <p className="muted">Discover recent remote jobs and see why your CV matches—or where it doesn’t.</p>
      </header>

      <section className="card cv-upload-card">
        <label className="field">
          <span>Your CV (PDF)</span>
          <input type="file" accept="application/pdf,.pdf" onChange={(event) => selectCv(event.target.files?.[0] || null)} disabled={busy} />
          <small className="muted">PDF only, up to 10 MB. Scanned image-only PDFs aren’t supported yet.</small>
        </label>
        <p className="job-privacy">Your CV is sent to our AI service for this request, not to Jobicy. It isn’t saved to your account.</p>
      </section>

      <nav className="job-mode-tabs" aria-label="Job matching options">
        <button type="button" aria-current={mode === "discover" ? "page" : undefined} onClick={() => { setMode("discover"); setError(""); }}>Find remote jobs</button>
        <button type="button" aria-current={mode === "score" ? "page" : undefined} onClick={() => { setMode("score"); setError(""); }}>Score a job description</button>
      </nav>

      {mode === "discover" ? (
        <form className="card job-fit-form job-discovery-form" onSubmit={discover}>
          <div className="job-search-fields">
            <label className="field"><span>Role or skills <small>(optional)</small></span><input value={query} onChange={(event) => setQuery(event.target.value)} maxLength={70} placeholder="e.g. product designer, Python, customer support" disabled={busy} /><small className="muted">Leave blank to match against the latest remote roles.</small></label>
            <label className="field"><span>Remote region</span><select value={geo} onChange={(event) => setGeo(event.target.value)} disabled={busy}>
              <option value="anywhere">Anywhere</option><option value="usa">United States</option><option value="canada">Canada</option><option value="europe">Europe</option><option value="apac">Asia Pacific</option><option value="latam">Latin America</option>
            </select></label>
          </div>
          <button type="submit" className="btn primary" disabled={busy || !cv || query.trim().length === 1}>{busy ? "Comparing jobs to your CV…" : "Find my best matches"}</button>
          <p className="job-source-note">Recent remote roles from Jobicy. Listings are ranked against your CV; check the source for current availability.</p>
          {error && <div role="alert" className="alert">{error}</div>}
        </form>
      ) : (
        <form className="card job-fit-form" onSubmit={scoreOne}>
          <label className="field">
            <span>Job description</span>
            <textarea value={description} onChange={(event) => setDescription(event.target.value)} maxLength={20000} rows={9} placeholder="Paste the full job description here…" required disabled={busy} />
          </label>
          <button type="submit" className="btn primary" disabled={busy || !cv || !description.trim()}>{busy ? "Comparing your experience…" : "Analyze job fit"}</button>
          <p className="job-source-note">For roles outside the remote feed, paste the job description here.</p>
          {error && <div role="alert" className="alert">{error}</div>}
        </form>
      )}

      {busy && <div className="card job-loading" role="status"><span className="thinking-dots" aria-hidden="true"><i /><i /><i /></span><span>{mode === "discover" ? "Reviewing recent roles against your CV" : "Reviewing the role requirements against your CV"}</span></div>}
      {mode === "discover" && matches && !busy && (
        <section className="job-results" aria-live="polite">
          <div className="job-results-heading"><h2>Your strongest matches</h2><span className="muted">{matches.length} {matches.length === 1 ? "role" : "roles"}</span></div>
          {matches.length ? matches.map((item) => <JobCard key={item.job.id} recommendation={item} />) : <div className="card job-empty"><h3>No strong matches in this search</h3><p className="muted">Try a different region or role keyword, or paste a job description to score it directly.</p></div>}
          <p className="job-disclaimer">AI matches are guidance, not hiring decisions. Job listings can close; follow the source link for the latest details.</p>
        </section>
      )}
      {mode === "score" && report && <Report report={report} />}
    </main>
  );
}

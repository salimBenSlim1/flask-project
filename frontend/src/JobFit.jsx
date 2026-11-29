import { useState } from "react";
import * as api from "./api";

const STATUS_LABELS = { match: "Supported", partial: "Partial", missing: "Not shown" };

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
  const [cv, setCv] = useState(null);
  const [description, setDescription] = useState("");
  const [report, setReport] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    if (!cv || !description.trim() || busy) return;
    setBusy(true);
    setError("");
    setReport(null);
    try {
      setReport(await api.analyzeJob(cv, description.trim()));
    } catch (err) {
      setError(err.message || "We couldn't analyze these documents. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="job-fit-page">
      <header className="job-fit-intro">
        <p className="job-eyebrow">YOUR NEXT OPPORTUNITY</p>
        <h1>Find the fit between your experience and the role.</h1>
        <p className="muted">Get a clear, evidence-based view of what matches, what is missing, and how to prepare.</p>
      </header>

      <form className="card job-fit-form" onSubmit={submit}>
        <label className="field">
          <span>Your CV (PDF)</span>
          <input type="file" accept="application/pdf,.pdf" onChange={(event) => setCv(event.target.files?.[0] || null)} required disabled={busy} />
          <small className="muted">PDF only, up to 10 MB. Scanned image-only PDFs are not supported yet.</small>
        </label>
        <label className="field">
          <span>Job description</span>
          <textarea value={description} onChange={(event) => setDescription(event.target.value)} maxLength={20000} rows={10} placeholder="Paste the full job description here…" required disabled={busy} />
          <small className="muted">Paste the job text for now; we don’t fetch LinkedIn pages.</small>
        </label>
        {error && <div role="alert" className="alert">{error}</div>}
        <button type="submit" className="btn primary" disabled={busy || !cv || !description.trim()}>{busy ? "Comparing your experience…" : "Analyze job fit"}</button>
        <p className="job-privacy">Your CV and job description are analyzed for this request and are not saved to your account.</p>
      </form>

      {busy && <div className="card job-loading" role="status"><span className="thinking-dots" aria-hidden="true"><i /><i /><i /></span><span>Reviewing the role requirements against your CV</span></div>}
      {report && <Report report={report} />}
    </main>
  );
}

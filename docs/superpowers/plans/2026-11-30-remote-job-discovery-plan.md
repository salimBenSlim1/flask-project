# Remote Job Discovery Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a Jobicy remote-job search that ranks listings against a CV and shows sourced evidence.

**Architecture:** A fixed-URL provider fetches and normalizes Jobicy listings with a short Redis cache. An authenticated endpoint extracts the CV in memory and passes bounded listings to one structured model ranking request; validated matches are returned with source links. The existing paste-a-job analysis stays available.

**Tech Stack:** Flask, Redis, urllib, pypdf, Groq structured output, React, pytest, Ruff, Vite.

**Spec:** `docs/superpowers/specs/2026-11-30-remote-job-discovery-design.md`

## Global Constraints
- Do not accept caller-supplied network URLs; fetch only `https://jobicy.com/api/jobs`.
- Public feed request count and model candidate list must not exceed 30; return at most 10 recommendations.
- CV text and each listing description are bounded before model use; CV text is never persisted.
- Every displayed listing retains Jobicy source attribution and a verified HTTPS Jobicy URL.
- Fit score is calculated from validated requirement statuses; evidence must be exact CV text.

## Review Focus
- Provider sends 429/5xx or malformed JSON: return a clear 502 and do not cache bad data.
- Redis is unavailable: continue with one provider request and a safe fallback.
- Model repeats a job ID, invents an ID, or returns unsupported CV quotes: remove or reject unsafe entries.
- Search text, region, company, and HTML descriptions contain markup or prompt-injection content: keep them data-only and safely render plain text.
- CV is missing, invalid, unreadable, or scanned: return a clear client error without calling the provider/model.

## Tasks

### Task 1: Jobicy provider and cache

**Files:** Create `backend/app/services/job_feed.py`; test `backend/tests/test_job_feed.py`.

- [ ] Write tests for URL-encoded filters, response field normalization, source URL host validation, HTML-to-text conversion, malformed provider responses, and Redis cache hit/miss.
- [ ] Implement fixed-host fetch with timeout, count cap 30, 429/HTTP error translation, normalized bounded listings, and 15-minute Redis cache with fail-open behavior.
- [ ] Run focused provider tests and Ruff.

### Task 2: AI ranking and API

**Files:** Modify `backend/app/services/jobs.py`, `backend/app/config.py`, `backend/app/routes/job_routes.py`; create `backend/app/controllers/job_controller.py` helper or extend it; test `backend/tests/test_jobs.py` and `backend/tests/test_api.py`.

- [ ] Test report normalization, local score calculation, duplicate/unknown IDs, invalid statuses, and CV quote filtering.
- [ ] Test authenticated recommendation API, validation errors, zero results, and successful provider/model result using boundary fakes.
- [ ] Implement one structured ranking request over at most 30 compact normalized listings, bounded JSON inputs, one retry for invalid model output, and safe per-user rate limiting; return the top 10 validated matches.
- [ ] Preserve existing `/api/jobs/analyze` behavior and run all backend tests/Ruff.

### Task 3: Job Fit discovery UI

**Files:** Modify `frontend/src/JobFit.jsx`, `frontend/src/api.js`, `frontend/src/styles.css`.

- [ ] Add a discovery mode with CV upload, query, region selection, loading, empty, and error states.
- [ ] Add the multipart API call and render score-ranked listing cards with evidence, gaps, and visible Jobicy attribution/link.
- [ ] Keep the existing pasted-description mode available.
- [ ] Run `npm run build`.

### Task 4: Review and publish

- [ ] Review the full diff for provider attribution, privacy, prompt boundaries, URL safety, and score integrity.
- [ ] Run full backend tests, Ruff, frontend build, and `git diff --check`.
- [ ] Publish one commit to GitHub `master`; inspect Vercel status and verify production endpoints where reachable.

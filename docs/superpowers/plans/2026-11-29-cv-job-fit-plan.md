# CV and Job Fit Implementation Plan

## Task 1: Validated analysis service

**Files:** Create `backend/app/services/jobs.py`; modify `backend/app/config.py`; test `backend/tests/test_jobs.py`.

- [ ] Test requirement status normalization, removal of evidence not present in the CV, and deterministic score calculation.
- [ ] Test parsing a valid model JSON report and rejecting malformed output.
- [ ] Implement a JSON-only prompt, bounded input/output, exact quote validation, recommendation filtering, and score from requirement statuses.
- [ ] Add job description character limit and per-user analysis rate limit config.
- [ ] Run the focused service tests.

## Task 2: Authenticated API

**Files:** Modify `backend/app/schemas.py`, `backend/app/routes/__init__.py`; create `backend/app/routes/job_routes.py`; modify `backend/tests/test_api.py`.

- [ ] Test unauthenticated rejection, invalid/missing fields, successful PDF/text analysis and response shape, and empty/scanned PDF rejection.
- [ ] Register `POST /api/jobs/analyze` behind login and the job-analysis rate limiter.
- [ ] Extract PDF text in memory, enforce the existing byte limit, validate job text, call the analysis service, and return structured JSON.
- [ ] Run all backend tests and Ruff.

## Task 3: Job fit experience

**Files:** Modify `frontend/src/Shell.jsx`, `frontend/src/api.js`, `frontend/src/styles.css`; create `frontend/src/JobFit.jsx`.

- [ ] Implement form validation and prevent duplicate submissions.
- [ ] Add the authenticated multipart API call with normalized errors.
- [ ] Render score, matched/partial/missing requirements, exact CV evidence, recommendations, and interview questions; handle loading and errors.
- [ ] Add privacy/disclaimer copy and responsive styling consistent with current visual system.
- [ ] Run `npm run build`.

## Task 4: Review and publish

- [ ] Review the full diff for scope, privacy, prompt-injection handling, and API consistency.
- [ ] Run backend tests, Ruff, frontend build, and `git diff --check`.
- [ ] Publish the changed files to GitHub `master`, then inspect Vercel status and production health when reachable.

## Review focus
- A model response cannot inject unsupported evidence or dictate the calculated fit score.
- A CV with no extractable text receives a clear validation response, and no request material is stored.
- API response remains within a bounded predictable schema and excludes raw CV/job text.
- User can understand that this score is advisory and not a hiring decision.

# CV and Job Fit Design

## Intent
Give job seekers a private, explainable comparison between their CV and a job description, with practical recommendations they can act on. This extends the authenticated Flask/React app and its existing Groq-backed assistant.

## Goals
- Let an authenticated user upload a PDF CV and paste a job description.
- Return a structured fit report with matched, partial, and missing requirements, CV evidence, recommendations, interview questions, and an advisory score.
- Provide the same report through an authenticated JSON API.
- Ground claims in extracted CV/job text, ignore instructions embedded in either document, and avoid protected-attribute inference.
- Keep analysis stateless: do not persist uploaded CVs, descriptions, or reports.

## Non-goals
- Scraping or importing LinkedIn pages in this release; pasted job text is the supported path.
- Hiring decisions, predictions about protected traits, or guarantees of job success.
- Storing user CVs or building a job board.

## Constraints and decisions
- Use existing Flask, React, authentication, rate limiting, pypdf, and configured Groq model.
- Limit CV PDF size using the existing `MAX_UPLOAD_MB` setting; require extractable text and bound job description length.
- Treat CV and job text as untrusted evidence. Validate structured model output and exact CV evidence excerpts. Compute the score from requirement statuses rather than trusting a free-form model score.
- Pasted job description is the reliable initial approach. LinkedIn extraction is deferred because access restrictions and page structure make it an unreliable dependency.
- User explicitly asked to proceed; implementation details use these defaults without another approval step.

## Approaches
1. Add a stateless CV + pasted-description analyzer to the existing app (chosen): uses current auth/model, yields an API and usable UI quickly, and keeps privacy risks low.
2. Persist CV profiles and job analyses: enables saved jobs and history but requires data-retention, deletion, and migration design before launch.
3. Import LinkedIn URLs first: tempting convenience, but brittle and potentially restricted; it would make the core experience dependent on scraping.

## Experience
Add a “Job fit” section. The user provides a PDF CV and job description, submits once, and receives an advisory score, a short summary, evidence-linked requirement rows, improvement suggestions, and interview questions. Show a concise privacy note and a disclaimer that the score is guidance, not a hiring decision.

## API
`POST /api/jobs/analyze` accepts multipart `cv` (PDF) and `job_description` (text); it requires the existing bearer auth. It returns a validated JSON report. Apply a per-user rate limit and never persist request contents.

## Success checks
- API tests cover authentication, input validation, grounded evidence filtering, score calculation, model failure, and rate limiting behavior where practical.
- Frontend build succeeds and backend tests/lint pass.
- Production deploy state is checked after publishing; end-to-end production testing requires the live API route to work.

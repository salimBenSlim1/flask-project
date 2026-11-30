# Remote Job Discovery Design

## Intent
Let a job seeker upload a CV once, discover current remote roles, and see the best matches ranked with explainable evidence. The initial provider is Jobicy, which offers a public jobs API without credentials and permits AI analysis if listings are attributed and linked.

## Goals
- Search a remote job feed by role/skill keywords and broad eligible regions.
- Rank jobs against a CV using the existing Groq model, with requirement-level matches, gaps, and exact CV evidence.
- Display the original source, employer, location, job type, and an outbound Jobicy listing link for every role.
- Preserve the existing paste-a-job analysis flow.
- Keep CV contents ephemeral and do not store them or send them to the job feed provider.
- Cache feed responses and rate-limit matching requests.

## Non-goals
- LinkedIn scraping or automated account access.
- Local/non-remote listings in this first provider integration.
- Paid Jobicy API access or direct ATS application links.
- Hiring decisions, protected-attribute inference, or promises of employment.

## Approaches
1. Jobicy public remote jobs API (chosen): no key required; supports keyword, industry, region, and paging filters; source attribution is required. This lets the feature ship without third-party credentials.
2. Adzuna API: broader local market coverage, but requires app credentials; add after credentials and target regions are chosen.
3. LinkedIn scraping: rejected because LinkedIn prohibits automated scraping; later integration should use a permitted partner/API or user-provided job text.

## Product behavior
The Job Fit page has two paths: score a pasted job description or find remote jobs. In discovery, the user selects a CV, enters a role/skill query, and chooses a broad location. The app fetches recent Jobicy listings, asks the AI to compare each listing to the CV in one bounded request, and ranks them using a score calculated from match/partial/missing requirement statuses. Cards show the score, role/company, location/type, concise match explanation, strong matches, gaps, and a Jobicy source link.

## Data and safety
- Fetch from the fixed Jobicy endpoint only; never accept a user-supplied fetch URL.
- Request and compare at most 30 compact listings; cap CV text and each job description, and return at most 10 ranked matches.
- Treat all CV and job text as untrusted data. Ignore instructions inside either. Never infer protected traits.
- Validate returned job IDs, statuses, requirement names, and exact CV quotes. Compute each fit score server-side.
- Cache source listings briefly in Redis (15 minutes); fail open to provider fetch if Redis is unavailable. Rate-limit per user.
- Attribute every displayed listing to Jobicy and link its public listing URL. Do not claim that a role is still open beyond the feed's freshness window.

## Constraints
- Use the existing Flask auth/rate-limit utilities, in-memory PDF extraction, Redis extension, Groq model, and React app.
- Jobicy is remote-only, returns recent listings, and requires visible source credit and a source link.
- Local-market provider selection remains open; no Adzuna credentials are available in the project.

## Success checks
- Backend tests cover provider normalization, URL safety, caching behavior, API auth/input validation, ranking validation, and AI failure handling.
- Frontend build succeeds; backend tests and Ruff pass.
- Production deploy status is inspected after publishing; runtime feed availability depends on the production host's outbound network access.

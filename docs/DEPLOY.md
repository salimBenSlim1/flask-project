# Deployment (Git integration → Render + Vercel)

Vercel and Render deploy directly from GitHub on pushes to `master`; GitHub Actions is not required for
deployments. The optional workflow (`.github/workflows/ci-cd.yml`) runs backend and frontend checks only
when manually started.

## One-time setup
1. **Render**: Connect this repo as a Blueprint using `render.yaml`. The Docker build context is the
   repository root so commits across the repo trigger an auto-deploy. Sync the Blueprint to apply
   `autoDeployTrigger: commit`.
2. **Vercel**: Connect the project to this repo and set its production branch to `master`.
3. Set the `/api` rewrite in `frontend/vercel.json` to your Render service URL
   (currently `https://flask-api-wksi.onrender.com`).
4. On each push to `master`, both providers build and deploy independently of GitHub Actions.

## Notes
- Free Render web services sleep when idle (slow first request); free Postgres/Key Value have
  limits and expiry rules, check Render's current plan terms.
- Seeded demo users are created on boot while `SEED_ON_START=true`. Disable before real users.
- Schema changes: add Flask-Migrate and run migrations via `preDeployCommand` in `render.yaml`.

## RAG settings (Marginalia)
- **Retrieval** combines vector similarity with BM25-style keyword matching so exact dates,
  names, and rule wording can rank alongside semantically similar passages. Answers are skipped
  when the best passage scores below `RAG_MIN_RELEVANCE_SCORE` (default `0.20`); lower the value
  to include weaker matches, or raise it to be more conservative. Tune it against representative documents.
- **Groq** powers document answers and job matching. Set `GROQ_API_KEY` and `ANTHROPIC_MODEL`
  (for example, `openai/gpt-oss-20b`) on Render. The legacy `ANTHROPIC_API_KEY` is still accepted
  for existing deployments. Provider 429 responses now return a clear retryable limit error, while
  invalid credentials and unavailable models have separate actionable errors.
- **Embeddings** default to a local model (`fastembed`, no key). It needs ~300 MB of RAM, which is tight on
  Render's free 512 MB tier. If you hit memory limits, use an API provider: `pip install langchain-voyageai`
  (or `langchain-openai`), set `EMBEDDINGS_PROVIDER=voyage|openai`, `EMBEDDING_MODEL`, the provider's API key,
  and **`EMBEDDING_DIM` to that model's output size** (check the provider docs), on a fresh database.
- **pgvector**: the app runs `CREATE EXTENSION IF NOT EXISTS vector` on boot. If your DB user isn't allowed,
  run it once as an admin: `psql "$DATABASE_URL" -c 'CREATE EXTENSION vector;'`.
- **CV job fit**: authenticated users can submit a PDF CV and pasted job description to
  `POST /api/jobs/analyze` as multipart fields `cv` and `job_description`. The API analyzes the PDF in
  memory and does not save the CV, job text, or report. `JOB_ANALYSIS_RATE_LIMIT` defaults to 5 requests
  per user per minute. Only text-based PDFs are supported; LinkedIn URLs are not fetched.
- **Remote job recommendations**: `POST /api/jobs/recommendations` searches the public Jobicy API
  for recent remote listings and ranks up to 30 against the submitted CV. The feed is cached in Redis
  for 15 minutes; every recommendation links to its Jobicy source listing and is labeled accordingly.
  `JOB_RECOMMENDATION_RATE_LIMIT` defaults to 5 requests per user per minute. The backend needs outbound
  HTTPS access to `jobicy.com`. Jobicy listing availability can change, so users should confirm details
  on the source page. Broader local feeds can be added with a provider API key (for example Adzuna).
- **Big uploads / streaming on Vercel**: set `VITE_API_URL=https://<your-service>.onrender.com` in the Vercel
  project env (Production) and `CORS_ORIGINS=https://<your-app>.vercel.app` on Render. The browser then talks to
  the API directly, avoiding proxy body limits and response buffering.
- Switching the local compose DB image to pgvector: run `make reset` once (alpine→debian volume change).

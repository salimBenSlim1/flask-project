# Marginalia

<p align="center">
  <img src="./Capture%20d'%C3%A9cran%202026-11-29%20112650.png" alt="Marginalia — PDF document chat interface" width="100%" />
</p>

<p align="center">
  <strong>A thoughtful workspace for understanding your PDFs.</strong><br />
  Upload a document, ask questions in natural language, and explore answers grounded in the original pages.
</p>

<p align="center">
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white" />
  <img alt="React" src="https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white" />
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white" />
  <img alt="Docker" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white" />
</p>

---

## Overview

Marginalia is a full-stack PDF question-answering application built around a simple idea: understanding a document should feel like having a conversation with it.

Upload a PDF to your library, open it, and ask about its content. Marginalia retrieves relevant passages and uses them to generate answers, with page references that help you verify the information in the original document.

The interface takes an editorial approach: a dark, calm workspace, clear typography, focused document navigation, and a spacious chat experience.

## Product experience

- **Ask your documents** — ask natural-language questions about an uploaded PDF.
- **Grounded answers** — responses are generated from retrieved document context and include page references.
- **Streaming responses** — read answers as they are generated.
- **Document library** — upload, browse, open, and manage your PDFs.
- **Authentication** — register and sign in to access your account.
- **Posts** — a separate lightweight posts area is included in the application.

## How it works

At a high level, the document-question-answering flow follows retrieval-augmented generation (RAG):

1. A user uploads a PDF.
2. The backend extracts its text and splits it into smaller chunks.
3. Chunks are embedded using the configured embedding provider and stored in PostgreSQL with pgvector.
4. When a question is submitted, the backend retrieves relevant chunks from the document.
5. The retrieved context is sent to the configured Groq model to generate an answer.
6. The answer is streamed back to the frontend with references to the source pages.

~~~mermaid
flowchart TD
    A[PDF upload] --> B[Text extraction]
    B --> C[Chunking]
    C --> D[Local embeddings]
    D --> E[(PostgreSQL + pgvector)]
    F[User question] --> G[Similarity search]
    E --> G
    G --> H[Retrieved context]
    H --> I[Groq LLM]
    I --> J[Streamed answer + page references]
~~~

## Tech stack

| Layer | Technologies |
| --- | --- |
| Frontend | React 19, Vite |
| Backend | Python, Flask, Flask-SQLAlchemy |
| Authentication | JWT |
| RAG pipeline | LangChain text splitters, PyPDF, Groq |
| Vector storage | PostgreSQL 16, pgvector |
| Embeddings | FastEmbed (BAAI/bge-small-en-v1.5) by default |
| Supporting services | Redis |
| Infrastructure | Docker, Docker Compose, Nginx |
| Deployment | Vercel (frontend), Render (API) |

The default embedding model produces **384-dimensional vectors**. FastEmbed runs locally, so a separate embedding API key is not required.

## Run locally

The quickest way to run the complete application is with Docker Compose through the included Makefile.

### Prerequisites

- [Git](https://git-scm.com/)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) with Docker Compose
- GNU Make
- A [Groq API key](https://console.groq.com/keys) for AI-generated answers

> The application can start without a Groq key, but asking questions requires one.

### 1. Clone the repository

~~~bash
git clone https://github.com/salimBenSlim1/flask-project.git
cd flask-project
~~~

### 2. Create your environment file

~~~bash
make env
~~~

This creates a local .env file from .env.example and generates a development secret key if the file does not already exist.

Open .env and configure the Groq settings:

~~~env
ANTHROPIC_API_KEY=your_groq_api_key
ANTHROPIC_MODEL=openai/gpt-oss-20b
~~~

**Why are the variables named ANTHROPIC_*?** These names are retained for compatibility with the existing Render environment configuration. In this project, the configured provider is Groq.

Keep your real .env file and API keys private. Never commit secrets to Git.

### 3. Start the application

Make sure Docker Desktop is running, then execute:

~~~bash
make up
~~~

This command builds and starts the frontend, Flask API, PostgreSQL, and Redis containers. It waits for the services to become healthy and seeds the local demo users.

The first startup can take a few minutes because Docker needs to build the images and FastEmbed needs to download its embedding model.

### 4. Open Marginalia

| Service | Local URL |
| --- | --- |
| Web application | [http://localhost:3000](http://localhost:3000) |
| API health check | [http://localhost:5000/health](http://localhost:5000/health) |

The local demo account is:

~~~text
Email:    alice@example.com
Password: Alice1234!
~~~

Use this account for local development only.

## Useful commands

Run these commands from the repository root:

| Command | Description |
| --- | --- |
| make help | List available Make targets |
| make up | Build and start the full stack |
| make down | Stop containers while preserving data |
| make restart | Rebuild and restart services |
| make logs | Follow container logs |
| make test | Run backend tests |
| make reset | Remove containers and volumes, then start fresh |
| make infra | Start only PostgreSQL and Redis |
| make front | Run the Vite development server |

> **Warning:** make reset deletes the PostgreSQL and Redis Docker volumes. Local database data will be lost.

## Development without a full Docker stack

You can also run the frontend and Flask API separately while using Docker only for PostgreSQL and Redis.

Start the supporting services:

~~~bash
make infra
~~~

Run the API locally (from the project root, with backend dependencies installed):

~~~bash
cd backend
python -m pip install -r requirements.txt
flask --app run seed
flask --app run run --debug --port 5000
~~~

In another terminal, start the frontend:

~~~bash
cd frontend
npm ci
npm run dev
~~~

The Vite development server is configured to proxy API requests to Flask.

## Tests and production build

### Backend tests

The backend test suite uses an in-memory SQLite database, so it does not require the Docker database:

~~~bash
make test
~~~

Or run pytest directly:

~~~bash
cd backend
python -m pytest -q
~~~

### Frontend production build

Use Node.js 22 or newer:

~~~bash
cd frontend
npm ci
npm run build
~~~

## Repository structure

~~~text
.
├── backend/
│   ├── app/
│   │   ├── controllers/
│   │   ├── middleware/
│   │   ├── models/
│   │   ├── routes/
│   │   └── services/
│   ├── tests/
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── src/
│   ├── Dockerfile
│   └── package.json
├── docs/
│   └── DEPLOY.md
├── docker-compose.yml
├── Makefile
├── render.yaml
└── .env.example
~~~

## Deployment

The deployment configuration targets:

- **Frontend:** Vercel
- **API:** Render

See [docs/DEPLOY.md](docs/DEPLOY.md) for the deployment setup and environment configuration.

For production, configure secrets in the hosting provider's environment settings, use strong production credentials, and disable demo-data seeding.

---

<p align="center">
  Built with care for people who want to get more out of the documents they read.
</p>

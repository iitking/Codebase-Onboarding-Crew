# Codebase Onboarding Crew

> Point it at any GitHub repo. A crew of AI agents maps the architecture, digs through commits, PRs and issues to explain **why** things were built, writes a personalized learning path, and quizzes you. Output: an interactive **Day 1 to Day 7** onboarding guide.

**Twist:** other tools explain *what the code does*. This one explains the **history and decisions** behind it.

---

## Quick Start

```bash
git clone https://github.com/iitking/Codebase-Onboarding-Crew.git
cd Codebase-Onboarding-Crew

python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env        # add your LLM key (and GITHUB_TOKEN, recommended)
uvicorn app.main:app --reload
```

Open **http://localhost:8000**, paste a repo URL, and watch the agents work.

- No GPU or vector DB server needed. Retrieval runs locally (BM25 + embeddings).
- Faster first run: set `USE_EMBEDDINGS=0` in `.env` (BM25 only, no model download).
- Docker: `docker build -t onboarding-crew . && docker run -p 8000:8000 --env-file .env onboarding-crew`
- Tests: `pytest` | Evals: `python -m evals.run_evals <job_id>`

---

## Architecture

### 1. System overview

```mermaid
flowchart TD
    U[User: repo URL, level, goal] --> UI[Web UI - static/index.html]
    UI -->|POST /analyze| API[FastAPI - main.py]
    API -->|background task| PL[Pipeline - pipeline.py]

    subgraph Ingestion [Phase 1: Ingestion]
        CL[clone.py - git clone] --> HI[github_api.py - commits, PRs, issues]
        CL --> CH[chunker.py - structure-aware code chunks]
    end

    subgraph Index [Phase 2: Index]
        VS[vectorstore.py - BM25 + embeddings + RRF]
    end

    subgraph Crew [Phase 3-4: CrewAI]
        T[tools.py] --- A[agents.py]
        A --- TK[tasks.py]
    end

    PL --> CL
    HI --> VS
    CH --> VS
    VS --> T
    TK --> RC[crew.py - run_crew]
    PL --> RC
    RC --> GB[builder.py - Guide JSON + Markdown]
    GB --> ST[(data/jobs/*.json)]
    UI -->|poll /status, GET /guide| API
    API --> ST
    UI -->|POST /quiz/submit| PR[progress.py - scores and weak topics]
    PR -->|POST /adapt| AD[adapt_plan - Tutor + Quizzer re-plan]
    AD --> ST
```

### 2. Agent hand-offs

```mermaid
flowchart LR
    CART[Cartographer<br/>architecture map] --> TUT
    HIST[Historian<br/>decision timeline with citations] --> TUT
    HIST --> QUIZ
    TUT[Tutor<br/>7-day plan] --> QUIZ[Quizzer<br/>quiz per day]
    QUIZ --> OUT[Guide]
    TUT --> OUT
    CART --> OUT
    HIST --> OUT
```

| Agent | Tools | Produces |
|---|---|---|
| **Cartographer** | Get Repo Overview, List Directory, Read File, Search Code | Summary, module table, entry points, Mermaid diagram |
| **Historian** | Search History, File History, Search Code | Decision timeline; every claim cites a commit SHA or PR/issue number |
| **Tutor** | List Directory, Read File | `LearningPlan` (7 days: files, why it matters, exercise, topic tags) |
| **Quizzer** | Read File | `Quiz` (4 multiple-choice questions per day, at least one "why" question from history) |

Structured outputs (`LearningPlan`, `Quiz`) use Pydantic via CrewAI `output_pydantic`, so the UI can render them reliably.

### 3. Request flow

```mermaid
sequenceDiagram
    participant UI
    participant API as FastAPI
    participant P as Pipeline
    participant C as Crew
    UI->>API: POST /analyze {repo_url, level, goal}
    API-->>UI: {job_id}
    API->>P: run_pipeline(job_id) in background
    P->>P: clone, fetch history, chunk, index
    P->>C: kickoff(inputs)
    C-->>P: map, history, plan, quiz
    P->>P: build Guide and save
    loop every 2s
        UI->>API: GET /status/{job_id}
        API-->>UI: status, progress, log
    end
    UI->>API: GET /guide/{job_id}
    UI->>API: POST /quiz/{job_id}/submit
    API-->>UI: scores, weak topics
    UI->>API: POST /adapt/{job_id}
    API->>P: run_adapt (re-plan remaining days)
```

### 4. Data model

```
Job   : id, repo, level, goal, status, progress, log[], quiz_results[], weak_topics[]
Guide : repo, level, goal, architecture_md, history_md, plan, quiz, stats
Plan  : days[ {day, title, focus, files[], why_it_matters, exercise, topics[]} ]
Quiz  : days[ {day, questions[ {question, options[4], answer_index, explanation, topic} ]} ]
Chunk : id, path, language, start, end, symbol, text            (code index)
Item  : kind(commit|pr|issue), ref(SHA or #n), date, title, text (history index)
```

### 5. API

| Method | Path | Purpose |
|---|---|---|
| POST | `/analyze` | Start a job. Body: `repo_url`, `level`, `goal`. Returns `job_id` |
| GET | `/status/{job_id}` | Status, progress (0-100), live agent log |
| GET | `/guide/{job_id}` | Final guide as JSON |
| GET | `/guide/{job_id}/markdown` | Guide as a Markdown file |
| POST | `/quiz/{job_id}/submit` | Score answers, return weak topics |
| POST | `/adapt/{job_id}` | Re-plan remaining days around weak topics |

---

## Project Structure (and where each phase lives)

```
codebase-onboarding-crew/
├── app/
│   ├── main.py               # Phase 5: FastAPI routes, serves the UI
│   ├── pipeline.py           # Phase 1-5 glue + adaptive re-plan
│   ├── config.py             # env settings
│   ├── models.py             # Pydantic schemas
│   ├── jobs.py               # JSON job store
│   ├── progress.py           # Phase 7: quiz scoring, weak topics
│   ├── ingestion/
│   │   ├── clone.py          # Phase 1: clone (cached)
│   │   ├── github_api.py     # Phase 1: commits, PRs, issues
│   │   └── chunker.py        # Phase 1: ast / regex / heading chunking
│   ├── index/vectorstore.py  # Phase 2: hybrid search (BM25 + dense, RRF)
│   ├── crew/
│   │   ├── tools.py          # Phase 3: agent tools
│   │   ├── agents.py         # Phase 4: four agents
│   │   ├── tasks.py          # Phase 4: tasks and context hand-offs
│   │   └── crew.py           # Phase 4 + 7: run_crew, adapt_plan
│   ├── guide/builder.py      # Phase 5: Guide + Markdown export
│   └── static/index.html     # Phase 6: UI (tabs, Mermaid, quizzes, progress)
├── evals/run_evals.py        # Phase 8: citation accuracy, quiz sanity, latency
├── tests/test_core.py        # chunker + search tests
├── Dockerfile
├── requirements.txt
└── .env.example
```

---

## How Each Phase Works

| Phase | What happens | Key idea |
|---|---|---|
| 1. Ingestion | Clone repo, read commits (local git) plus PRs/issues (GitHub API), chunk code | Chunk by **function/class** (Python `ast`, regex for other languages), never by raw characters |
| 2. Index | Build one index for code and one for history | **Hybrid search**: BM25 catches function names and error strings, embeddings catch meaning, fused with Reciprocal Rank Fusion |
| 3. Tools | Give agents search, read, list, file history | Agents are only as good as their tools; paths are sandboxed to the repo |
| 4. Crew | Map, History, Plan, Quiz tasks with context hand-offs | Historian must **cite** SHAs/PR numbers, which is what stops hallucinated reasons |
| 5. API | Background job + status polling + guide endpoints | Crew runs take minutes, so never block the request |
| 6. UI | Live agent log, tabs for architecture/history/Day 1-7, interactive quiz | Mermaid diagram rendered in the browser, all LLM output sanitized |
| 7. Adaptive | Quiz scores give weak topics; Tutor + Quizzer rewrite the remaining days | Finished days stay unchanged |
| 8. Evals and deploy | Citation accuracy, quiz validity, latency; Dockerfile | If citations are not verifiable, the project is only a demo |

---

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `LLM_MODEL` | `gpt-4o-mini` | Any LiteLLM model string (`anthropic/...`, `gpt-...`, `ollama/...`) |
| `LLM_API_KEY` | none | Or use the provider's own env var |
| `GITHUB_TOKEN` | none | Needed for PRs/issues at a reasonable rate limit |
| `USE_EMBEDDINGS` | `1` | `0` = BM25 only |
| `HISTORY_LIMIT` | `300` | Max commits/PRs/issues per type |
| `MAX_CHUNKS` | `6000` | Cap for very large repos |
| `PARALLEL_AGENTS` | `0` | `1` runs Cartographer and Historian concurrently |

---

## Evaluation

```bash
python -m evals.run_evals <job_id>
```

| Metric | How |
|---|---|
| Citation accuracy | Every SHA / `#number` in the history is checked against the real fetched history |
| Quiz validity | 4 options, valid `answer_index` |
| Plan shape | Exactly 7 days |
| Latency | Seconds per job |

Manual checks worth doing: compare the architecture map with the repo's own docs on 5 known repos, and ask 3 to 5 developers to rate the plan from 1 to 5.

---

---

## Advanced Features (Items 4 to 8)

### 4. Tree-Sitter Exact AST Chunking
The ingestion engine uses `tree-sitter` for exact AST symbol parsing across 10+ languages (Python, TypeScript, JavaScript, Go, Rust, Java, C, C++, Ruby, PHP). It parses functions, classes, interfaces, traits, and types with their associated docstrings, with automatic fallback to AST/regex.

### 5. Pluggable Vector Store Backends (Hybrid / Qdrant / PgVector)
Switch backends effortlessly via `.env`:
```env
VECTOR_STORE=hybrid     # Local BM25 + dense NumPy cosine similarity (zero server needed)
VECTOR_STORE=qdrant     # Qdrant client (local or cloud at QDRANT_URL)
VECTOR_STORE=pgvector   # PostgreSQL + pgvector (at PGVECTOR_URL)
```

### 6. Model Context Protocol (MCP) Server
External AI tools (Claude Desktop, Cursor, Antigravity) can directly connect to the onboarding crew's tools:
- **Stdio transport**: `python -m mcp_server.server`
- **HTTP / SSE endpoint**: `POST /mcp` on the FastAPI server
- **Available MCP Tools**: `filesystem_list_directory`, `filesystem_read_file`, `filesystem_get_overview`, `github_fetch_commits`, `github_fetch_pull_requests`, `github_fetch_issues`, `codebase_search_hybrid`.

### 7. Next.js Frontend & User Authentication
A full-featured Next.js application is located in `frontend/`:
```bash
cd frontend
npm install
npm run dev
```
- Multi-user authentication (PBKDF2-HMAC-SHA256 password hashing + JWT access tokens).
- User dashboard tracking active onboardings, saved bookmarked guides, day completion checkoffs, and quiz scores.
- Endpoints: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/user/jobs`, `GET /api/user/saved`, `POST /api/user/progress/{job_id}/day`.

### 8. PDF Export, VS Code Extension & Private Repositories
- **PDF Export**: Download guides as beautifully formatted PDFs via `GET /guide/{job_id}/pdf` (ReportLab engine with print-HTML fallback).
- **Private Repository Support**: Authenticate private repos by passing `github_token` in `/analyze` or setting `GITHUB_TOKEN` in `.env`. Tokens are automatically masked from all git logs and error traces.
- **VS Code Extension** (`vscode-extension/`):
  - Automatically detects the git remote origin of your workspace.
  - Sidebar 7-day learning tree view in the activity bar.
  - Clicking recommended files in Day 1-7 opens them directly in the VS Code editor!
  - Built-in interactive Webview for viewing architecture diagrams and taking daily quizzes.

---

## 🛠️ Tech Stack

| Category | Technologies | Description |
|---|---|---|
| **Multi-Agent AI** | **CrewAI**, **LiteLLM**, OpenAI GPT-4o / Claude / Ollama | 4 autonomous collaborative agents (Cartographer, Historian, Tutor, Quizzer) with context hand-offs |
| **AST Parsing & Code Analysis** | **Tree-sitter**, Python `ast` | Exact structural AST symbol parsing across 10+ languages (Python, TS, JS, Go, Rust, Java, C/C++, Ruby) |
| **RAG & Hybrid Search** | **BM25**, **Sentence-Transformers** (`all-MiniLM-L6-v2`), **RRF** | Reciprocal Rank Fusion fusing keyword frequency with dense semantic cosine similarity |
| **Vector Databases** | **Qdrant**, **PostgreSQL + pgvector**, In-Memory / Local NumPy | Pluggable vector store backends selectable via single environment variable |
| **Backend & API** | **FastAPI**, **Uvicorn**, **Pydantic v2**, **Pydantic-Settings** | High-performance async REST API with live Server-Sent Events (SSE) streaming |
| **Tool Protocol (MCP)** | **Model Context Protocol (MCP)** | JSON-RPC 2.0 stdio server & HTTP `/mcp` endpoints for Cursor, Claude Desktop, Antigravity |
| **Security & Hardening** | **SlowAPI**, **Bleach**, **PBKDF2-HMAC-SHA256**, **JWT** | Helmet-style CSP/HSTS middleware, strict CORS, SSRF guards, path sandboxing, token masking |
| **Frontend & UI** | **Next.js 14** (App Router), **React 18**, **Tailwind CSS**, **Mermaid.js** | Interactive full-stack web portal with user progress, quiz grading, and dark/light mode |
| **Extensions & Integrations** | **VS Code Extension API**, **GitHub REST API**, **GitPython** | In-editor 7-day onboarding sidebar, click-to-open files, automated remote repository detection |
| **Document Export** | **ReportLab**, **Marked.js**, **DOMPurify** | Print-ready PDF compiler and sanitized markdown report downloads |
| **DevOps & Containers** | **Docker** (Multi-stage), **Pytest**, **Structlog** | Production-hardened containerization with non-root security and JSON logging |

---

## Known Limitations

- Crews run **one at a time** (tool context is global). Scale with one worker per job or a queue.
- Job store is JSON files; use PostgreSQL/Redis for production.
- Very large repos: history is limited by `HISTORY_LIMIT`, code by `MAX_CHUNKS`.
- Private repos: supported via Personal Access Token (PAT) with automatic token masking; OAuth app flow planned for cloud multi-tenant deployment.

## License

MIT

---

## 👨💻 Author

<div align="center">

<a href="https://github.com/iitking">
  <img src="https://github.com/iitking.png" width="110" height="110" style="border-radius:50%" alt="Nivesh Kumar Meena" />
</a>

### **Nivesh Kumar Meena**

**AI Architect · MLOps Engineer** | B.Tech Electrical Engineering, **IIT Roorkee**

*Building agentic AI systems, RAG pipelines and production-ready ML.*

<a href="https://www.linkedin.com/in/nivesh-kumar-meena-a31465221/"><img src="https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white" alt="LinkedIn" /></a>
<a href="https://github.com/iitking"><img src="https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub" /></a>
<a href="mailto:niveshkr149@gmail.com"><img src="https://img.shields.io/badge/Email-D14836?style=for-the-badge&logo=gmail&logoColor=white" alt="Email" /></a>

<br/><br/>

⭐ **If you found this project useful, please give it a star!** ⭐

<sub>Open to AI/ML engineering opportunities and collaborations.</sub>

</div>

---

<div align="center">
  <sub>Made with ❤️ by <a href="https://github.com/iitking">Nivesh Kumar Meena</a> · © 2026 · MIT License</sub>
</div>

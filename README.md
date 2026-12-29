<div align="center">

<img src="./assets/banner.jpg" alt="CareerPilot Agent Banner" width="100%" />

<br />

[![CI Pipeline](https://img.shields.io/github/actions/workflow/status/pravashsingh775/careerpilot-agent/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI%20Pipeline)](https://github.com/pravashsingh775/careerpilot-agent/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/Tests-19%20Passing%20(16%20API%2FCore%20%2B%203%20UI)-16a34a?style=for-the-badge&logo=pytest&logoColor=white)](#-test-suite--ci-verification)
![Python](https://img.shields.io/badge/Python-3.10-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.8-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy%202.0-003B57?style=for-the-badge&logo=sqlite&logoColor=white)

<p>
  <strong>Evidence-based PDF resume intelligence, multi-provider job scouting, SSRF-guarded live posting verification, calibrated 0–100 fit scoring, and an interactive AI Career Advisor — bundled into a one-click unified web application.</strong>
</p>

[Architecture](#-system-architecture) •
[Core Features](#-key-capabilities) •
[Test & CI Coverage](#-test-suite--ci-verification) •
[One-Click Setup](#-quick-start) •
[API Reference](#-api-endpoints)

</div>

---

## 🎯 Why CareerPilot Agent?

Most AI job tools wrap an LLM prompt and hallucinate openings or inflate match scores. **CareerPilot Agent** is engineered as a **verifiable, production-grade agentic pipeline**:

- **Zero Fabricated Vacancies:** Strictly separates clearly labeled `SAMPLE DATA` from live provider results (`Tavily`, `Brave`, `Bing`).
- **Live URL Verification:** Probes candidate posting URLs with SSRF protection (`ipaddress` private-range blocking) to detect `VERIFIED OPEN`, `LIKELY OPEN`, `CLOSED`, or `UNVERIFIED` status.
- **Evidence-Grounded Resume Parsing:** Combines `PyMuPDF` + `pdfplumber` fallback with word-boundary regex skill extraction (`C++`, `FastAPI`, `JavaScript` without false substring hits) and optional OpenAI-compatible LLM enrichment.
- **Transparent 0–100 Fit Scoring:** Calibrated breakdown across skills, career track alignment, student/graduation eligibility, posting verification, and location/work-mode fit—automatically re-scored whenever the resume or profile changes.
- **One-Click Unified Deployment:** Serves the compiled React 19 + TypeScript dashboard directly from FastAPI on `http://127.0.0.1:8000`, launchable via a single double-click with [`CareerScoutAI.bat`](./CareerScoutAI.bat).

---

## ✨ Key Capabilities

| Module | Implementation | Highlights |
| :--- | :--- | :--- |
| **📄 Resume Intelligence** | [`resume_parser.py`](./backend/app/resume_parser.py) | `PyMuPDF` + `pdfplumber` fallback, scanned/text-poor page detection, regex word-boundary skill taxonomy (60+ skills), GitHub/LinkedIn/CGPA/project extraction, optional LLM deep analysis |
| **🔎 Multi-Provider Scouting** | [`research.py`](./backend/app/research.py) | Concurrent-ready provider abstraction supporting **Tavily**, **Brave Search**, and **Bing Web Search** across 6 scan modes (`quick`, `deep`, `internship`, `fulltime`, `ai`, `all`) with location & target-company scoping |
| **🛡️ Posting Verifier** | [`research.py`](./backend/app/research.py) | SSRF-safe public URL validation, HTTP status checks, active vs. expired/closed page signal detection, and multi-signal company classification (`Product`, `Service`, `Startups`, `GCCs`, `Research & Gov`) |
| **📊 Calibrated Matcher** | [`matcher.py`](./backend/app/matcher.py) | Deterministic 100-point scoring (`40` Skills + `20` Direction + `20` Eligibility + `10` Verification + `10` Location/Mode) with human-readable match evidence and skill-gap notes |
| **🤖 Interactive AI Advisor** | [`llm_agent.py`](./backend/app/llm_agent.py) | Grounded Career Scout chat (`POST /api/agent/chat`) using OpenAI-compatible LLM (`OPENAI_API_KEY`) or deterministic local career advisor when offline |
| **📁 Safe Multi-Format Exports** | [`exports.py`](./backend/app/exports.py) | `CSV`, `XLSX` (styled headers + auto-widths), multi-page wrapped `PDF` (`ReportLab`), and `JSON` with CSV/XLSX formula-injection neutralization and `saved_only` / `exclude_sample` filters |
| **🎨 Accessible Modern UI** | [`App.tsx`](./frontend/src/App.tsx) · [`styles.css`](./frontend/src/styles.css) | React 19 + TypeScript dashboard, category-filtered views, native `<dialog>` details modal with light-dismiss, 3-state `light-dark()` theme, keyboard focus rings, and responsive mobile dock |

---

## 🏗 System Architecture

```mermaid
flowchart LR
    classDef ui fill:#1e293b,stroke:#8b9cf8,stroke-width:2px,color:#f8fafc
    classDef api fill:#0f3d3e,stroke:#64c9a5,stroke-width:2px,color:#f8fafc
    classDef core fill:#2b2144,stroke:#a78bfa,stroke-width:2px,color:#f8fafc
    classDef ext fill:#3b2714,stroke:#f59e0b,stroke-width:2px,color:#fef3c7
    classDef db fill:#1f2937,stroke:#60a5fa,stroke-width:2px,color:#f8fafc

    User["👤 Candidate / Recruiter<br/>Browser on :8000"]:::ui -->|"SPA + REST JSON"| FastAPI["⚡ FastAPI Unified Server<br/>main.py + schemas.py"]:::api

    subgraph Agent["🧠 CareerPilot Agent Core"]
        direction TB
        Parser["📄 Resume Parser<br/>PyMuPDF + pdfplumber"]:::core
        Planner["🔎 Query Planner & Search<br/>Tavily · Brave · Bing"]:::core
        Verifier["🛡️ SSRF-Safe Verifier<br/>HTTP Open/Closed Signals"]:::core
        Matcher["📊 Calibrated Matcher<br/>0–100 Fit & Gap Scorer"]:::core
        Advisor["🤖 LLM / Local Advisor<br/>Chat & Enrichment"]:::core
        Exporter["📁 Export Engine<br/>CSV · XLSX · PDF · JSON"]:::core
    end

    FastAPI --> Parser
    FastAPI --> Planner
    FastAPI --> Advisor
    FastAPI --> Exporter

    Planner --> Verifier
    Verifier --> Matcher
    Parser --> Matcher

    Planner -.->|"Live Web Search"| Providers["🌐 Search APIs<br/>Tavily / Brave / Bing"]:::ext
    Verifier -.->|"Safe HTTP GET"| CareerPages["🏢 Official Career & ATS Pages<br/>Greenhouse · Lever · Ashby"]:::ext
    Advisor -.->|"Optional LLM"| OpenAI["✨ OpenAI-Compatible API<br/>gpt-4o-mini / Custom Base URL"]:::ext

    FastAPI --> SQLite[("🗄️ SQLite DB<br/>career_scout.db")]:::db
    Parser --> Uploads[("📂 PDF Storage<br/>uploads/")]:::db
```

### 🔄 Autonomous Agent Execution Flow

```mermaid
sequenceDiagram
    autonumber
    actor U as Candidate / User
    participant UI as React 19 Dashboard
    participant API as FastAPI Server
    participant RP as Resume Parser
    participant RS as Search & Verifier
    participant MT as Calibrated Matcher
    participant AI as LLM / Local Advisor

    U->>UI: Upload PDF Resume
    UI->>API: POST /api/resume/upload
    API->>RP: Extract text (PyMuPDF + pdfplumber) & skills
    RP-->>API: Structured skills, projects, gaps & contacts
    API->>MT: Rescore tracked jobs & sync profile
    MT-->>UI: Updated fit scores & readiness report

    U->>UI: Run Career Scan (mode, location, company)
    UI->>API: POST /api/research/scan
    API->>RS: Query Tavily / Brave / Bing + SSRF-safe URL verify
    RS-->>API: Deduplicated openings (VERIFIED OPEN / LIKELY OPEN / CLOSED)
    API->>MT: Compute 0-100 fit score & match evidence
    MT-->>UI: Ranked opportunities & coverage logs

    U->>UI: Ask Career Advisor
    UI->>API: POST /api/agent/chat
    API->>AI: Grounded prompt (profile + resume + jobs)
    AI-->>UI: Actionable gap & application plan
```

### 🎯 Match Scoring Architecture (`0–100` Scale)

```mermaid
pie showData
    title Calibrated Fit Score Weights (Max 100 pts)
    "Skill Overlap & Coverage" : 40
    "Career Track & Interests" : 20
    "Academic & Batch Eligibility" : 20
    "Live Posting Verification" : 10
    "Location & Remote Mode Fit" : 10
```

---

## 🧪 Test Suite & CI Verification

Every push and pull request to `main` runs automated verification via [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) across isolated temporary SQLite databases (never touching production data).

| Suite | Runner | Cases | What Is Verified |
| :--- | :--- | :---: | :--- |
| **Backend API Integration** | `pytest` (`TestClient` + temp DB) | **9 / 9** | Health & provider status, profile update + job rescoring, sample labeling & query filtering, job tracking & deletion, transparent missing-provider scan, PDF upload validation + skill extraction, AI advisor chat, all 4 export formats (`csv`/`json`/`xlsx`/`pdf`), unified SPA serving & `/api/*` 404 |
| **Backend Agent Core** | `pytest` | **7 / 7** | Query variants (`quick`, `deep`, `internship`, company scoping), job deduplication, multi-signal company classification, calibrated `85+` match scoring, word-boundary skill regex (`C++` vs `Java`/`JavaScript`), live result normalization + SSRF IP blocking, CSV formula-injection neutralization |
| **Frontend UI & Security** | `vitest` + `tsc -b` + `vite build` | **3 / 3** | Navigation integrity, view/category/watchlist/saved filtering logic, unsafe `javascript:` URL rejection, strict TypeScript compilation & Vite production bundle |

<details>
<summary><strong>📋 View all 19 verified test case names</strong></summary>

**Backend API Tests ([`backend/tests/test_api.py`](./backend/tests/test_api.py))**
- `test_health`
- `test_profile_defaults_update_and_rescore`
- `test_jobs_are_sample_labeled_and_filterable`
- `test_job_tracking_and_delete`
- `test_scan_missing_provider_is_transparent`
- `test_resume_upload_validation_and_extraction`
- `test_agent_chat_local_advisor`
- `test_exports_all_formats`
- `test_unified_frontend_and_api_404`

**Backend Core Unit Tests ([`backend/tests/test_core.py`](./backend/tests/test_core.py))**
- `test_query_generation_has_search_variants`
- `test_duplicate_detection`
- `test_company_classification_is_not_name_only`
- `test_matcher_returns_explanation_and_reaches_excellent`
- `test_resume_skill_extraction_word_boundaries`
- `test_normalize_live_results_and_ssrf_guard`
- `test_csv_formula_injection_protection`

**Frontend Tests ([`frontend/src/App.test.ts`](./frontend/src/App.test.ts))**
- `defines the required opportunity navigation`
- `filters views by company category, watchlist, and saved status`
- `rejects unsafe non-http URLs`

</details>

---

## 🚀 Quick Start

### Option 1: One-Click Windows Launch (Recommended)

Double-click **[`CareerScoutAI.bat`](./CareerScoutAI.bat)** (or run `.\CareerScoutAI.bat --rebuild` after UI edits).

It automatically creates `.env` if missing, bootstraps `.venv` and `frontend/dist`, starts the unified FastAPI + React server on `http://127.0.0.1:8000`, and opens your browser.

### Option 2: Manual Developer Setup

```powershell
# 1. Clone & enter repository
git clone https://github.com/pravashsingh775/careerpilot-agent.git
cd careerpilot-agent

# 2. Configure environment (optional keys for live search / LLM)
copy .env.example .env

# 3. Setup Python backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt

# 4. Build or run React frontend
cd frontend
npm install
npm run build
cd ..

# 5. Launch unified server (UI + API on port 8000)
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open **`http://127.0.0.1:8000`** for the dashboard or **`http://127.0.0.1:8000/docs`** for interactive OpenAPI/Swagger docs.

---

## ⚙️ Configuration (`.env`)

All keys are optional—the app runs immediately in transparent **Demo + Local Advisor** mode without any API keys.

| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `TAVILY_API_KEY` | Live web search via Tavily API | `""` |
| `BRAVE_API_KEY` | Live web search via Brave Search API | `""` |
| `BING_API_KEY` | Live web search via Bing Web Search v7 | `""` |
| `OPENAI_API_KEY` | Enables LLM resume intelligence, job enrichment & chat advisor | `""` |
| `OPENAI_BASE_URL` | Custom OpenAI-compatible endpoint (OpenAI, OpenRouter, Groq, Ollama) | `https://api.openai.com/v1` |
| `OPENAI_MODEL` | Model name for LLM extraction & advisory | `gpt-4o-mini` |
| `DATABASE_URL` | SQLAlchemy database connection string | `sqlite:///./career_scout.db` |
| `MAX_UPLOAD_MB` | Maximum allowed resume PDF upload size | `10` |

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Server health, configured search providers, and LLM status |
| `GET` / `PUT` | `/api/profile` | Fetch or update candidate profile and rescore all opportunities |
| `GET` | `/api/resume/latest` | Retrieve latest parsed resume metadata and analysis |
| `POST` | `/api/resume/upload` | Validate & parse PDF resume, sync profile skills, and rescore |
| `GET` | `/api/jobs` | List & filter opportunities (`q`, `job_type`, `mode`, `min_score`, `saved`, `include_sample`) |
| `PATCH` / `DELETE` | `/api/jobs/{job_id}` | Toggle bookmark/saved status, update application stage, or delete |
| `POST` | `/api/jobs/{job_id}/verify` | Live SSRF-safe HTTP check of the official posting URL |
| `DELETE` | `/api/jobs/samples` | Remove seeded sample records |
| `POST` | `/api/research/scan` | Execute multi-provider career scan (`mode`, `location`, `company`, `verify_links`) |
| `GET` | `/api/research/history` | View recent scan sessions and provider coverage logs |
| `POST` | `/api/agent/chat` | Interactive Career Scout Advisor chat (optional `job_id` focus) |
| `GET` | `/api/dashboard` | Aggregated opportunity, verification, and match metrics |
| `GET` | `/api/export/{format}` | Export `csv`, `xlsx`, `pdf`, or `json` (`saved_only`, `exclude_sample`) |

---

## 📂 Project Structure

```text
careerpilot-agent/
├── .github/workflows/ci.yml    # Automated Backend (pytest) + Frontend (vitest + build) CI
├── assets/
│   └── banner.jpg              # Project hero banner
├── CareerScoutAI.bat           # One-click Windows setup, build, and browser launcher
├── .env.example                # Environment template (search & OpenAI-compatible keys)
├── backend/
│   ├── app/
│   │   ├── main.py             # Unified FastAPI server (API + React SPA serving)
│   │   ├── config.py           # Pydantic settings & provider capability detection
│   │   ├── database.py         # SQLAlchemy engine, SQLite pragmas & session lifecycle
│   │   ├── models.py           # ORM models (CandidateProfile, ResumeRecord, Company, Job, ResearchSession)
│   │   ├── schemas.py          # Strict request validation schemas
│   │   ├── resume_parser.py    # PyMuPDF + pdfplumber PDF extractor & skill taxonomy
│   │   ├── research.py         # Multi-provider search (Tavily/Brave/Bing) & SSRF-safe verifier
│   │   ├── matcher.py          # Calibrated 0–100 fit scorer & evidence generator
│   │   ├── llm_agent.py        # OpenAI-compatible enrichment & deterministic advisor fallback
│   │   └── exports.py          # Sanitized CSV, styled XLSX, multi-page PDF, and JSON exports
│   ├── tests/
│   │   ├── conftest.py         # Isolated temp SQLite & upload fixtures
│   │   ├── test_api.py         # 9 end-to-end FastAPI integration tests
│   │   └── test_core.py        # 7 core agent, matcher, parser & security unit tests
│   └── requirements.txt
└── frontend/
    ├── index.html              # FOUC-safe light/dark color-scheme setup
    ├── src/
    │   ├── App.tsx             # React 19 + TypeScript dashboard, modal & advisor chat
    │   ├── App.test.ts         # 3 frontend logic & URL-safety Vitest tests
    │   ├── styles.css          # Accessible light-dark() theme & responsive layout
    │   └── main.tsx
    ├── package.json
    └── vite.config.ts
```

---

## 🛡 Running Tests Locally

```powershell
# Backend tests (16 cases)
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# Frontend tests & production build (3 cases + tsc + vite)
cd frontend
npm test
npm run build
```

<div align="center">
  <sub>Built with FastAPI, React 19, TypeScript, PyMuPDF, and SQLAlchemy • Designed for verifiable AI career research.</sub>
</div>

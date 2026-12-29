# Career Scout AI

Career Scout AI is a local, modular resume intelligence and career research dashboard.

## Technology

- React 19, TypeScript, Vite
- FastAPI, Pydantic, SQLAlchemy, SQLite
- PyMuPDF + pdfplumber resume parsing
- Multi-provider search abstraction (Tavily, Brave, Bing) + live URL verification
- OpenAI-compatible AI enrichment & interactive Career Scout Advisor (with deterministic fallback)
- ReportLab, openpyxl, CSV and JSON exports

## Installation

```powershell
cd C:\Users\PRAVASH\Desktop\Resume
python -m venv .venv
& .\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
cd frontend
npm install
cd ..
```

Copy `.env.example` to `.env` and configure only the providers you use. No key is required for demo mode.

## Run

### One-click launch (Windows)

Double-click `CareerScoutAI.bat` (or run `.\CareerScoutAI.bat --rebuild` after editing frontend files). It prepares `.env` / `.venv` if needed, builds the frontend bundle into the unified server, starts Career Scout AI on `http://127.0.0.1:8000`, and opens your browser automatically.

### Manual developer mode

Terminal 1:

```powershell
cd C:\Users\PRAVASH\Desktop\Resume
$env:PYTHONPATH="backend"
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Terminal 2:

```powershell
cd C:\Users\PRAVASH\Desktop\Resume\frontend
npm run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173`.

## Live search & AI enrichment

Set `TAVILY_API_KEY`, `BRAVE_API_KEY`, or `BING_API_KEY` in `.env` (and optionally `OPENAI_API_KEY` for LLM resume intelligence, job enrichment, and interactive advisor chat), restart the backend, then run a career scan. If no provider is configured, the UI stays usable with a local deterministic advisor and clearly labeled sample opportunities.

## Tests

```powershell
cd C:\Users\PRAVASH\Desktop\Resume
$env:PYTHONPATH="backend"
& .\.venv\Scripts\python.exe -m pytest backend\tests -q
cd frontend
npm test
npm run build
npm audit
```

## Verification and limitations

- Resume extraction uses PyMuPDF and detects text-poor/scanned pages.
- OCR requires Tesseract and is not silently claimed when unavailable.
- Live results require a configured provider and must be independently checked against official postings.
- Only explicit live provider results are inserted as non-sample records.
- The app does not submit applications or contact recruiters.


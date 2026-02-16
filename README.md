# FinLens AI

**Local financial intelligence platform powered by open-source AI.**

Analyze credit card statements, bank transactions, and tax documents — all processed locally on your machine. Your financial data never leaves your computer.

<p align="center">
  <img src="logo.svg" alt="FinLens AI Logo" width="128">
</p>

---

## What It Does

| Tool | Description |
|------|-------------|
| **Statement Analyzer** | Upload credit card/bank statements (PDF, Excel, CSV, images). AI categorizes every transaction, shows spending charts, and exports structured data. |
| **Tax Advisor** | Upload W-2s, 1099s, receipts. Get plain-English summaries and ask follow-up questions in a conversational chat. |
| **Saved Reports** | All analysis results are saved as standalone HTML reports you can share or archive. |

## Key Features

- 100% local processing — no cloud APIs, no data uploads, no accounts needed
- Supports PDF, Excel (.xlsx), CSV, images (JPG/PNG/WEBP), and text files
- AI-powered transaction categorization (Groceries, Dining, Travel, Tech, etc.)
- Two analysis modes: Quick (30-60s) and Deep (60-120s)
- Conversational chat for tax document Q&A
- Export results as JSON, CSV, or HTML reports
- Beautiful dark-mode UI with drag-and-drop uploads

## Architecture

```
Your Files (PDF/Excel/CSV/Image)
        |
        v
  FinLens AI (FastAPI web app on localhost:8000)
        |
        v
  Ollama (local AI inference on localhost:11434)
        |
        v
  Structured Results (charts, tables, reports)
```

Everything runs on `localhost`. Nothing touches the internet.

## Tech Stack

- **Backend:** Python 3.10+, FastAPI, Uvicorn
- **AI Engine:** Ollama (local LLM inference)
- **Document Processing:** pdfplumber, openpyxl
- **Frontend:** Vanilla HTML/CSS/JS (no frameworks)
- **Models Used:** qwen2.5vl:7b (vision), qwen2.5:3b (text), phi3:mini (chat), finance-llama-8b (deep analysis), llama3 (deep chat)

## Quick Start

### Prerequisites

1. **Python 3.10+** — [python.org/downloads](https://www.python.org/downloads/)
2. **Ollama** — [ollama.com/download](https://ollama.com/download)

### Setup (One Time)

**Windows:** Double-click `SETUP.bat` — it handles everything automatically.

**Manual setup:**

```bash
# Install Python dependencies
pip install -r requirements.txt

# Download AI models (~10 GB total, one-time)
ollama pull qwen2.5vl:7b
ollama pull qwen2.5:3b
ollama pull phi3:mini
ollama pull llama3
```

### Launch

**Windows:** Double-click `FinLens.bat`

**Manual:**

```bash
# Make sure Ollama is running
ollama serve

# Start the web app
python -m uvicorn webapp.app:app --host 0.0.0.0 --port 8000
```

Then open [http://localhost:8000](http://localhost:8000) in your browser.

## Project Structure

```
FinLens-AI/
  webapp/
    app.py                  # FastAPI application (main backend)
    templates/
      landing.html          # Home page
      index.html            # Statement analyzer UI
      tax.html              # Tax advisor UI
      reports.html          # Saved reports viewer
  samples/
    sample_statement.txt    # Example credit card statement (fake data)
    sample_w2.txt           # Example W-2 form (fake data)
  requirements.txt          # Python dependencies
  docker-compose.yml        # Optional: Docker setup with n8n + Ollama
  FinLens.bat               # Windows launcher
  SETUP.bat                 # Windows one-time setup
  launch.sh                 # Linux/Mac Docker launcher
  GUIDE.html                # Interactive setup & user guide
  validate.py               # Ollama connection test script
  test_app.py               # API integration tests
  logo.svg                  # Project logo
```

## Sample Data

The `samples/` folder contains fake financial data for testing:

- `sample_statement.txt` — A fictional Visa credit card statement with 18 transactions (account: John Doe, all data fabricated)
- `sample_w2.txt` — A fictional W-2 form (employer: Tech Solutions Inc., employee: John Doe, all data fabricated)

**No real personal or financial information is included in this repository.**

## Hardware Requirements

| Tier | Specs | Analysis Time |
|------|-------|---------------|
| Minimum | 8 GB RAM, 4-core CPU | 60-120 seconds |
| Recommended | 16 GB RAM + NVIDIA GPU (6GB+ VRAM) | 10-30 seconds |
| Optimal | 32 GB RAM + RTX 3060+ | Under 10 seconds |

## Docker Alternative

If you prefer Docker, a `docker-compose.yml` is included that sets up Ollama + n8n:

```bash
docker compose up -d
```

## License

MIT

---

Built with FastAPI and Ollama. Your data, your machine, your privacy.

import base64
import csv
import json
import os
import re
import time
import uuid
from datetime import datetime
from typing import List, Dict

import aiohttp
import openpyxl
import pdfplumber
from fastapi import FastAPI, File, UploadFile, Form, Request, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

# --- Configuration ---
os.makedirs("input", exist_ok=True)
os.makedirs("output", exist_ok=True)

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")

# Model Configuration - Quick vs Deep Analysis
MODEL_CONFIG = {
    "quick": {
        "vision": "qwen2.5vl:7b",  # Still use vision model for images
        "text": "qwen2.5:3b",       # Fast structured extraction (1.9GB)
        "chat": "phi3:mini",        # Fast reasoning (2.5GB)
        "description": "⚡ Fast - Uses smaller models for quick analysis (30-60sec)",
    },
    "deep": {
        "vision": "qwen2.5vl:7b",  # Vision model for images
        "text": "martain7r/finance-llama-8b:q4_k_m",  # Finance-specific (4.9GB)
        "chat": "llama3:latest",   # Deep reasoning (4.7GB)
        "description": "🔍 Thorough - Uses larger, specialized models for detailed analysis (60-120sec)",
    }
}

# Default models (for backward compatibility)
VISION_MODEL = MODEL_CONFIG["quick"]["vision"]
CHAT_MODEL = MODEL_CONFIG["quick"]["chat"]


# --- FastAPI App Initialization ---
app = FastAPI(title="FinLens AI", version="1.0")
templates = Jinja2Templates(directory="webapp/templates")

# In-memory storage for chat history
chat_sessions: Dict[str, List[Dict[str, str]]] = {}

# ============================================================
#  HELPER FUNCTIONS
# ============================================================

async def ollama_generate(model: str, prompt: str, images: List[str] = []):
    """Call Ollama's /api/generate for single-shot completions."""
    url = f"{OLLAMA_HOST}/api/generate"
    payload = {"model": model, "prompt": prompt, "stream": False, "images": images}
    timeout = aiohttp.ClientTimeout(total=300)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        try:
            async with session.post(url, json=payload) as response:
                response.raise_for_status()
                return await response.json()
        except aiohttp.ClientError as e:
            raise HTTPException(status_code=503, detail=f"Error connecting to Ollama: {e}")


async def ollama_chat(model: str, messages: List[Dict[str, str]]):
    """Call Ollama's /api/chat for multi-turn conversations."""
    url = f"{OLLAMA_HOST}/api/chat"
    payload = {"model": model, "messages": messages, "stream": False, "options": {"temperature": 0.3}}
    timeout = aiohttp.ClientTimeout(total=300)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        try:
            async with session.post(url, json=payload) as response:
                response.raise_for_status()
                return await response.json()
        except aiohttp.ClientError as e:
            raise HTTPException(status_code=503, detail=f"Error connecting to Ollama: {e}")


def extract_text_from_pdf(file_path: str) -> str:
    """Extracts text content from a PDF file."""
    try:
        with pdfplumber.open(file_path) as pdf:
            return "\n".join(page.extract_text() for page in pdf.pages if page.extract_text())
    except Exception as e:
        print(f"Error reading PDF {file_path}: {e}")
        return ""


def encode_image_to_base64(file_path: str) -> str:
    """Encodes an image file to a Base64 string."""
    try:
        with open(file_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    except Exception as e:
        print(f"Error encoding image {file_path}: {e}")
        return ""


def extract_content_from_file(file_path: str, file_extension: str):
    """Extract text content and/or image data from any supported file type."""
    content = ""
    image_data = None

    if file_extension == ".pdf":
        content = extract_text_from_pdf(file_path)
    elif file_extension in [".png", ".jpg", ".jpeg", ".webp"]:
        image_data = encode_image_to_base64(file_path)
    elif file_extension == ".csv":
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f)
            rows = list(reader)
            if rows:
                content = "| " + " | ".join(rows[0]) + " |\n"
                content += "| " + " | ".join(["---"] * len(rows[0])) + " |\n"
                for row in rows[1:]:
                    content += "| " + " | ".join(row) + " |\n"
    elif file_extension in [".xlsx", ".xls"]:
        wb = openpyxl.load_workbook(file_path, data_only=True)
        sheet = wb.active
        rows = list(sheet.iter_rows(values_only=True))
        if rows:
            headers = [str(h) if h else "" for h in rows[0]]
            content = "| " + " | ".join(headers) + " |\n"
            content += "| " + " | ".join(["---"] * len(headers)) + " |\n"
            for row in rows[1:]:
                row_vals = [str(c) if c else "" for c in row]
                content += "| " + " | ".join(row_vals) + " |\n"
    else:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

    return content, image_data


def parse_json_from_llm(text: str) -> dict:
    """Robustly extract JSON from LLM output."""
    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try code block extraction
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    # Try bare JSON object
    match = re.search(r"(\{.*\})", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    return {}


def save_html_report(data: dict, meta: dict) -> str:
    """Save analysis results as a standalone HTML report file."""
    txns = data.get("transactions", [])
    summary = data.get("summary", {})
    total = summary.get("total_spend", 0)
    stmt_date = summary.get("statement_date", "Unknown")

    # Build category totals
    cat_totals = {}
    for t in txns:
        cat = t.get("category", "Other")
        cat_totals[cat] = cat_totals.get(cat, 0) + t.get("amount", 0)

    cat_rows = ""
    for cat, amt in sorted(cat_totals.items(), key=lambda x: -x[1]):
        pct = (amt / total * 100) if total else 0
        cat_rows += f"<tr><td>{cat}</td><td>${amt:.2f}</td><td>{pct:.1f}%</td></tr>\n"

    txn_rows = ""
    for t in txns:
        txn_rows += f"<tr><td>{t.get('date','')}</td><td>{t.get('merchant','')}</td><td>{t.get('category','')}</td><td style='text-align:right'>${t.get('amount',0):.2f}</td></tr>\n"

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    report_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>FinLens Report - {stmt_date}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:'Segoe UI',system-ui,sans-serif;background:#0f172a;color:#e2e8f0;padding:2rem}}
.container{{max-width:900px;margin:0 auto}}
h1{{font-size:1.8rem;background:linear-gradient(135deg,#38bdf8,#818cf8,#c084fc);-webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:0.25rem}}
.meta{{color:#64748b;font-size:0.85rem;margin-bottom:2rem}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:1rem;margin:1.5rem 0}}
.card{{background:#1e293b;border:1px solid #334155;border-radius:12px;padding:1.25rem}}
.card .label{{color:#64748b;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.05em}}
.card .val{{font-size:1.4rem;font-weight:700;color:#38bdf8;margin-top:0.3rem}}
table{{width:100%;border-collapse:collapse;margin:1rem 0}}
th{{text-align:left;padding:0.6rem 1rem;background:#1e293b;color:#64748b;font-size:0.7rem;text-transform:uppercase;letter-spacing:0.05em;border-bottom:1px solid #334155}}
td{{padding:0.6rem 1rem;border-bottom:1px solid #1e293b;font-size:0.9rem}}
tr:hover{{background:#1e293b60}}
.section{{background:#1e293b;border:1px solid #334155;border-radius:12px;padding:1.5rem;margin:1.5rem 0}}
.section h2{{color:#cbd5e1;font-size:1.1rem;margin-bottom:1rem}}
.footer{{text-align:center;color:#475569;font-size:0.8rem;margin-top:2rem;padding:1rem}}
</style>
</head>
<body>
<div class="container">
<h1>FinLens AI Report</h1>
<div class="meta">Generated {timestamp} | File: {meta.get('filename','')} | Model: {meta.get('model','')} | Time: {meta.get('processing_time','')}s</div>

<div class="cards">
<div class="card"><div class="label">Total Spend</div><div class="val">${total:,.2f}</div></div>
<div class="card"><div class="label">Statement Period</div><div class="val" style="color:#e2e8f0">{stmt_date}</div></div>
<div class="card"><div class="label">Transactions</div><div class="val" style="color:#4ade80">{len(txns)}</div></div>
<div class="card"><div class="label">Categories</div><div class="val" style="color:#c084fc">{len(cat_totals)}</div></div>
</div>

<div class="section">
<h2>Spending by Category</h2>
<table>
<thead><tr><th>Category</th><th>Amount</th><th>% of Total</th></tr></thead>
<tbody>{cat_rows}</tbody>
</table>
</div>

<div class="section">
<h2>All Transactions</h2>
<table>
<thead><tr><th>Date</th><th>Merchant</th><th>Category</th><th style="text-align:right">Amount</th></tr></thead>
<tbody>{txn_rows}</tbody>
</table>
</div>

<div class="footer">FinLens AI &mdash; Local Financial Intelligence | Your data never left your machine</div>
</div>
</body>
</html>"""

    report_filename = f"report_{report_id}.html"
    report_path = os.path.join("output", report_filename)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(html)

    return report_filename


# ============================================================
#  PYDANTIC MODELS
# ============================================================

class ChatRequest(BaseModel):
    question: str
    session_id: str = "default_tax_chat"


# ============================================================
#  SYSTEM PROMPTS
# ============================================================

STATEMENT_PROMPT = """### IDENTITY
You are a strict Data Extraction Agent. You do not chat; you only extract data.

### OBJECTIVE
Convert the raw credit card or bank statement text provided by the user into a structured JSON summary of expenses.

### RULES
1. IGNORE administrative text (headers, footers, "page 1 of 4", privacy notices, account numbers, payment info).
2. IDENTIFY transactions (Date, Merchant/Description, Amount).
3. CLEAN merchant names (e.g., convert "AMZN MKTPLC WA" -> "Amazon", "UBER *EATS PENDING SF CA" -> "Uber Eats").
4. CATEGORIZE each transaction into: [Groceries, Tech, Utilities, Dining, Travel, Shopping, Entertainment, Health, Transport, Salary, Transfer, Other].
5. For bank statements: deposits/credits should have positive amounts, debits/expenses should have positive amounts. Add a "type" field: "debit" or "credit".

### OUTPUT SCHEMA (JSON ONLY - no other text)
{
  "summary": {
    "total_spend": 123.45,
    "total_income": 0.00,
    "statement_date": "YYYY-MM"
  },
  "transactions": [
    { "date": "YYYY-MM-DD", "merchant": "Name", "category": "Type", "amount": 10.00, "type": "debit" }
  ]
}"""

TAX_W2_PROMPT = """### IDENTITY
You are a Tax Document Analysis Agent specializing in W-2 forms and tax documents.

### OBJECTIVE
Extract ALL financial information from the W-2 or tax document and present it in a clear, organized summary.

### WHAT TO EXTRACT
For W-2 forms, extract these boxes:
- Box 1: Wages, tips, other compensation
- Box 2: Federal income tax withheld
- Box 3: Social security wages
- Box 4: Social security tax withheld
- Box 5: Medicare wages and tips
- Box 6: Medicare tax withheld
- Box 12: Various codes (401k contributions, etc.)
- Box 15-17: State wages and state tax withheld
- Employer name and EIN
- Employee name and SSN (last 4 only for privacy)

### OUTPUT FORMAT
Provide a clear summary with:
1. **Income Summary**: Total wages, any other compensation
2. **Federal Taxes**: Federal income tax withheld, Social Security tax, Medicare tax
3. **State Taxes**: State income tax withheld (if applicable)
4. **Retirement**: Any 401k/retirement contributions (Box 12)
5. **Key Takeaway**: A plain-English sentence like "You earned $X and had $Y in total taxes withheld"

Do NOT invent numbers. Only report what is in the document."""

# Structured extraction prompt - returns JSON for instant follow-up answers
TAX_W2_JSON_PROMPT = """Extract ONLY the following fields from this W-2 document as JSON.
Use the exact dollar amounts from the document. If a field is not present, use null.
Return ONLY valid JSON, no other text.

{
  "employer": "Employer name",
  "ein": "Employer EIN",
  "employee": "Employee name",
  "ssn_last4": "Last 4 of SSN",
  "wages": "$XX,XXX.XX",
  "federal_tax": "$XX,XXX.XX",
  "ss_wages": "$XX,XXX.XX",
  "ss_tax": "$X,XXX.XX",
  "medicare_wages": "$XX,XXX.XX",
  "medicare_tax": "$X,XXX.XX",
  "retirement_401k": "$X,XXX.XX",
  "health_coverage": "$XX,XXX.XX",
  "state": "XX",
  "state_wages": "$XX,XXX.XX",
  "state_tax": "$X,XXX.XX"
}"""

TAX_GENERAL_JSON_PROMPT = """Extract ALL dollar amounts and key facts from this financial document as JSON.
Use the exact values from the document. If a field is not present, use null.
Return ONLY valid JSON, no other text.

{
  "document_type": "type of document",
  "total_income": "$XX,XXX.XX",
  "federal_tax": "$XX,XXX.XX",
  "state_tax": "$XX,XXX.XX",
  "payer": "name of payer/employer",
  "payee": "name of recipient",
  "tax_year": "YYYY",
  "key_amounts": {"label": "$amount"}
}"""

TAX_GENERAL_PROMPT = """### IDENTITY
You are a Tax Document Analysis Agent.

### OBJECTIVE
Analyze the financial document and provide a comprehensive summary of all tax-relevant information.

### WHAT TO LOOK FOR
- Income amounts (wages, interest, dividends, capital gains)
- Tax withholdings (federal, state, local)
- Deductions and credits
- Employer/payer information
- Filing period or tax year
- Any amounts that would be reported on a tax return

### OUTPUT FORMAT
Provide a clear, organized summary with:
1. **Document Type**: What kind of document this appears to be
2. **Key Financial Data**: All dollar amounts with labels
3. **Tax Impact**: Plain-English explanation of what this means for taxes
4. **Important Notes**: Any deadlines, special codes, or items needing attention

Do NOT invent information. Only report what is in the document."""

# ============================================================
#  ROUTES - General
# ============================================================

@app.get("/models")
async def get_models():
    """Returns a list of available models from Ollama."""
    try:
        url = f"{OLLAMA_HOST}/api/tags"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    model_names = [model["name"] for model in data.get("models", [])]
                    return {"models": model_names, "default": VISION_MODEL}
                else:
                    return {"error": f"Failed to fetch models: {response.status}", "models": [], "default": ""}
    except Exception as e:
        return {"error": f"Ollama offline: {str(e)}", "models": [], "default": ""}


async def _warmup_task(model: str):
    """Background task to warm up Ollama model."""
    url = f"{OLLAMA_HOST}/api/generate"
    payload = {"model": model, "prompt": " ", "stream": False, "keep_alive": "5m"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as response:
                pass
    except Exception as e:
        print(f"Background warmup failed for {model}: {e}")


@app.post("/warmup")
async def warmup_model(background_tasks: BackgroundTasks, model: str = Form(None)):
    """Triggers a model load in the background."""
    target_model = model if model else VISION_MODEL
    background_tasks.add_task(_warmup_task, target_model)
    return {"status": "warming_up_in_background", "model": target_model}


@app.get("/", response_class=HTMLResponse)
async def get_landing_page(request: Request):
    return templates.TemplateResponse("landing.html", {"request": request})


@app.get("/analyzer", response_class=HTMLResponse)
async def get_statement_analyzer(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/tax", response_class=HTMLResponse)
async def get_tax_advisor(request: Request):
    chat_sessions["default_tax_chat"] = []
    return templates.TemplateResponse("tax.html", {"request": request})


# ============================================================
#  ROUTES - Statement Analyzer
# ============================================================

@app.post("/analyze")
async def analyze_statement(file: UploadFile = File(...), mode: str = Form("quick")):
    """Handles statement upload, text extraction, and Ollama analysis."""
    start_time = time.time()

    if not file.filename:
        return JSONResponse(status_code=400, content={"error": "No file selected", "success": False})

    file_extension = os.path.splitext(file.filename)[1].lower()
    file_path = os.path.join("input", f"stmt_{uuid.uuid4()}{file_extension}")

    try:
        with open(file_path, "wb") as buffer:
            buffer.write(await file.read())

        content, image_data = extract_content_from_file(file_path, file_extension)

        if not content and not image_data:
            return JSONResponse(status_code=400, content={"error": "Could not extract content from file.", "success": False})

        # Select model based on mode and file type
        mode = mode.lower() if mode in ["quick", "deep"] else "quick"
        config = MODEL_CONFIG[mode]
        
        if image_data:
            model_to_use = config["vision"]
        else:
            model_to_use = config["text"]


        # Build prompt
        if image_data:
            prompt = f"{STATEMENT_PROMPT}\n\n### DATA TO PROCESS:\nThis is an image of a financial statement. Extract all transaction data you can see."
        else:
            prompt = f"{STATEMENT_PROMPT}\n\n### DATA TO PROCESS:\n{content}"

        response_data = await ollama_generate(model=model_to_use, prompt=prompt, images=[image_data] if image_data else [])
        result_text = response_data.get("response", "")

        data = parse_json_from_llm(result_text)

        if not data:
            return JSONResponse(content={"success": False, "error": "Failed to parse AI response as JSON", "raw": result_text})

        processing_time = round(time.time() - start_time, 2)

        meta = {
            "filename": file.filename,
            "filetype": file_extension,
            "model": model_to_use,
            "mode": mode,
            "processing_time": processing_time,
        }

        # Save HTML report to output/
        report_file = save_html_report(data, meta)

        return JSONResponse(content={
            "success": True,
            "data": data,
            "meta": meta,
            "report_file": report_file,
        })

    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)


# ============================================================
#  ROUTES - Tax Advisor
# ============================================================

def detect_document_type(content: str) -> str:
    """Detect if document is a W-2, 1099, or general tax doc."""
    content_lower = content.lower()
    if any(kw in content_lower for kw in ["w-2", "w2", "wage and tax statement", "form w-2"]):
        return "w2"
    if any(kw in content_lower for kw in ["1099", "miscellaneous income", "nonemployee compensation"]):
        return "1099"
    return "general"


@app.post("/tax/upload")
async def tax_upload_and_analyze(file: UploadFile = File(...), mode: str = Form("quick")):
    """Handles document upload for the Tax Advisor, extracts content, and gets a summary."""
    try:
        if not file.filename:
            return JSONResponse(status_code=400, content={"error": "No file uploaded"})

        file_extension = os.path.splitext(file.filename)[1].lower()
        file_path = os.path.join("input", f"taxdoc_{uuid.uuid4()}{file_extension}")

        with open(file_path, "wb") as buffer:
            buffer.write(await file.read())

        content, image_data = extract_content_from_file(file_path, file_extension)

        if not content and not image_data:
            return JSONResponse(status_code=400, content={"error": "Could not extract any content from the uploaded file."})

        # Select model based on mode and file type
        mode = mode.lower() if mode in ["quick", "deep"] else "quick"
        config = MODEL_CONFIG[mode]

        if image_data:
            model_to_use = config["vision"]
        else:
            model_to_use = config["text"]

        # Truncate very long content for quick mode to keep response times reasonable
        analysis_content = content
        if mode == "quick" and content and len(content) > 6000:
            analysis_content = content[:6000] + "\n\n[Document truncated for quick analysis]"

        # Detect document type and select appropriate prompt
        doc_type = detect_document_type(content) if content else "general"
        if doc_type == "w2":
            analysis_prompt = TAX_W2_PROMPT
        else:
            analysis_prompt = TAX_GENERAL_PROMPT

        # Build the full prompt — ask for BOTH a summary AND JSON in one call
        json_prompt = TAX_W2_JSON_PROMPT if doc_type == "w2" else TAX_GENERAL_JSON_PROMPT
        combined_prompt = (
            f"{analysis_prompt}\n\n### DOCUMENT CONTENT:\n"
            f"{analysis_content if not image_data else 'This is an image of a financial/tax document. Extract all information you can see.'}"
            f"\n\n---\nAFTER your summary, output a line containing only '---JSON---' "
            f"followed by a JSON block with the extracted data:\n{json_prompt}"
        )

        images_payload = [image_data] if image_data else []

        response_data = await ollama_generate(model=model_to_use, prompt=combined_prompt, images=images_payload)
        full_response = response_data.get("response", "Could not generate a summary.")

        # Split summary and JSON
        extracted_data = {}
        summary = full_response
        if "---JSON---" in full_response:
            parts = full_response.split("---JSON---", 1)
            summary = parts[0].strip()
            extracted_data = parse_json_from_llm(parts[1].strip())
        else:
            # Try to extract any JSON from the end of the response
            extracted_data = parse_json_from_llm(full_response)
            if extracted_data:
                # If we found JSON, use the non-JSON part as summary
                idx = full_response.find("{")
                if idx > 50:
                    summary = full_response[:idx].strip()

        # Store the selected mode for chat
        session_id = "default_tax_chat"

        # Initialize chat history with document context
        system_msg = (
            "You are a helpful tax advisor AI. The user has uploaded a financial document. "
            "Answer questions based ONLY on the document content provided below. "
            "When the user asks about income, taxes withheld, deductions, or any financial figure, "
            "refer to the extracted data. If asked 'how much did I make', provide the total wages/income. "
            "If asked about taxes, provide federal and state withholdings. "
            "Do not invent information. If you're unsure, say so.\n\n"
        )
        if doc_type == "w2":
            system_msg += (
                "This is a W-2 form. Key boxes: Box 1=wages, Box 2=federal tax withheld, "
                "Box 3=social security wages, Box 4=SS tax, Box 5=Medicare wages, Box 6=Medicare tax, "
                "Box 15-17=state info. Help the user understand their tax situation.\n\n"
            )
        if extracted_data:
            system_msg += f"Extracted data (JSON): {json.dumps(extracted_data)}\n\n"

        chat_sessions[session_id] = {
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": f"Here is the content of the document I've uploaded:\n\n{content or '[Image document - see summary]'}"},
                {"role": "assistant", "content": summary},
            ],
            "mode": mode,
            "doc_type": doc_type,
        }

        return JSONResponse(content={
            "summary": summary,
            "doc_type": doc_type,
            "extracted_data": extracted_data,
        })

    except Exception as e:
        import traceback
        import sys
        error_details = traceback.format_exc()
        sys.stderr.write(f"\n{'='*80}\n")
        sys.stderr.write(f"ERROR in /tax/upload: {str(e)}\n")
        sys.stderr.write(f"{error_details}\n")
        sys.stderr.write(f"{'='*80}\n")
        sys.stderr.flush()
        return JSONResponse(status_code=500, content={"error": f"Internal Server Error: {str(e)}"})
    finally:
        if 'file_path' in locals() and os.path.exists(file_path):
            os.remove(file_path)


@app.post("/tax/chat")
async def tax_chat(request_data: ChatRequest):
    """Handles follow-up questions for the Tax Advisor."""
    session_id = request_data.session_id
    question = request_data.question

    if session_id not in chat_sessions:
        return JSONResponse(status_code=404, content={"error": "Chat session not found. Please upload a document first."})

    session = chat_sessions[session_id]
    # Support both old list format and new dict format
    if isinstance(session, list):
        messages = session
        chat_model = CHAT_MODEL
    else:
        messages = session["messages"]
        mode = session.get("mode", "quick")
        chat_model = MODEL_CONFIG[mode]["chat"]

    messages.append({"role": "user", "content": question})

    try:
        response_data = await ollama_chat(model=chat_model, messages=messages)
        answer = response_data.get("message", {}).get("content", "I'm sorry, I couldn't process that question.")
        messages.append({"role": "assistant", "content": answer})
        return JSONResponse(content={"answer": answer})
    except HTTPException as e:
        messages.pop()
        return JSONResponse(status_code=e.status_code, content={"error": e.detail})


# ============================================================
#  ROUTES - Reports
# ============================================================

@app.get("/reports", response_class=HTMLResponse)
async def list_reports(request: Request):
    """List all saved reports in the output directory."""
    reports = []
    output_dir = "output"
    if os.path.exists(output_dir):
        for f in sorted(os.listdir(output_dir), reverse=True):
            if f.endswith(".html"):
                stat = os.stat(os.path.join(output_dir, f))
                reports.append({
                    "filename": f,
                    "size": f"{stat.st_size / 1024:.1f} KB",
                    "created": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
                })
    return templates.TemplateResponse("reports.html", {"request": request, "reports": reports})


@app.get("/reports/{filename}", response_class=HTMLResponse)
async def view_report(filename: str):
    """Serve a saved report."""
    report_path = os.path.join("output", filename)
    if not os.path.exists(report_path) or ".." in filename:
        raise HTTPException(status_code=404, detail="Report not found")
    with open(report_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

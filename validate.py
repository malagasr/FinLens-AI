"""
End-to-end validation: Send test statement to local Ollama and get structured JSON back.
This simulates exactly what the n8n workflow does, but without Docker/n8n.
"""

import json
import requests
import sys
import time

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "llama3"

SYSTEM_PROMPT = """### IDENTITY
You are a strict Data Extraction Agent. You do not chat; you only extract data.

### OBJECTIVE
Convert the raw credit card statement text provided by the user into a structured JSON summary of expenses.

### RULES
1. IGNORE administrative text (headers, footers, "page 1 of 4", privacy notices, account numbers, payment info).
2. IDENTIFY transactions (Date, Merchant, Amount).
3. CLEAN merchant names (e.g., convert "AMZN MKTPLC WA" -> "Amazon", "UBER *EATS PENDING SF CA" -> "Uber Eats").
4. CATEGORIZE each transaction into: [Groceries, Tech, Utilities, Dining, Travel, Shopping, Entertainment, Health, Transport, Other].

### OUTPUT SCHEMA (JSON ONLY - no other text)
{
  "summary": {
    "total_spend": 123.45,
    "statement_date": "YYYY-MM"
  },
  "transactions": [
    { "date": "YYYY-MM-DD", "merchant": "Name", "category": "Type", "amount": 10.00 }
  ]
}"""


def main():
    # Read test statement
    statement_path = "samples/sample_statement.txt"
    try:
        with open(statement_path, "r") as f:
            statement_text = f.read()
    except FileNotFoundError:
        print(f"ERROR: {statement_path} not found. Run from the local-financial-agent directory.")
        sys.exit(1)

    # Check Ollama is running
    print("=" * 60)
    print("  CREDIT CARD ANALYZER - Validation Test")
    print("=" * 60)
    print()
    print(f"Model: {MODEL}")
    print(f"Statement: {statement_path}")
    print()

    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=5)
        models = [m["name"] for m in r.json().get("models", [])]
        print(f"Available models: {models}")
        if not any(MODEL in m for m in models):
            print(f"ERROR: Model '{MODEL}' not found. Run: ollama pull {MODEL}")
            sys.exit(1)
    except requests.ConnectionError:
        print("ERROR: Ollama is not running. Start it with: ollama serve")
        sys.exit(1)

    # Send to Ollama
    print()
    print("Sending statement to AI for analysis...")
    print("(This may take 30-60 seconds on first run)")
    print()

    start_time = time.time()

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": statement_text},
        ],
        "stream": False,
        "options": {"temperature": 0.1},
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=300)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"ERROR: Request failed: {e}")
        sys.exit(1)

    elapsed = time.time() - start_time
    result_text = response.json()["message"]["content"]

    print(f"Response received in {elapsed:.1f}s")
    print()
    print("-" * 60)
    print("RAW AI RESPONSE:")
    print("-" * 60)
    print(result_text)
    print()

    # Try to parse JSON from the response
    try:
        # Try direct parse first
        data = json.loads(result_text)
    except json.JSONDecodeError:
        # Try to extract JSON from markdown code blocks
        import re
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", result_text, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group(1))
        else:
            print("WARNING: Could not parse response as JSON")
            print("The AI may need prompt tuning for cleaner output.")
            sys.exit(0)

    # Pretty-print the structured result
    print("-" * 60)
    print("PARSED STRUCTURED OUTPUT:")
    print("-" * 60)
    print(json.dumps(data, indent=2))

    # Validation summary
    print()
    print("=" * 60)
    print("  VALIDATION RESULTS")
    print("=" * 60)
    txn_count = len(data.get("transactions", []))
    total = data.get("summary", {}).get("total_spend", "N/A")
    stmt_date = data.get("summary", {}).get("statement_date", "N/A")
    print(f"  Statement Date:    {stmt_date}")
    print(f"  Total Spend:       ${total}")
    print(f"  Transactions:      {txn_count} found (expected: 18)")
    print(f"  Response Time:     {elapsed:.1f}s")
    print(f"  JSON Valid:        YES")
    print()

    if txn_count >= 15:
        print("  STATUS: PASS - Concept validated!")
    else:
        print(f"  STATUS: PARTIAL - Only {txn_count}/18 transactions found")

    # Save output
    output_path = "validation_output.json"
    with open(output_path, "w") as f:
        json.dumps(data, f, indent=2) if False else f.write(json.dumps(data, indent=2))
    print(f"\n  Output saved to: {output_path}")
    print()


if __name__ == "__main__":
    main()

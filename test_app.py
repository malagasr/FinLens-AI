import requests
import json

BASE_URL = "http://localhost:8000"

print("=" * 80)
print("FINLENS AI - COMPREHENSIVE TESTING")
print("=" * 80)

# Test 1: Statement Analyzer - Quick Mode
print("\n[TEST 1] Statement Analyzer - Quick Mode with sample_statement.txt")
try:
    with open("samples/sample_statement.txt", "rb") as f:
        files = {"file": ("sample_statement.txt", f, "text/plain")}
        data = {"mode": "quick"}
        response = requests.post(f"{BASE_URL}/analyze", files=files, data=data, timeout=120)
        print(f"Status Code: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"SUCCESS - Model: {result['meta']['model']}, Mode: {result['meta']['mode']}")
            print(f"Categories found: {len(result.get('categories', []))}")
        else:
            print(f"FAILED - {response.text}")
except Exception as e:
    print(f"ERROR: {e}")

# Test 2: Tax Advisor - Quick Mode
print("\n[TEST 2] Tax Advisor - Quick Mode with sample_w2.txt")
try:
    with open("samples/sample_w2.txt", "rb") as f:
        files = {"file": ("sample_w2.txt", f, "text/plain")}
        data = {"mode": "quick"}
        response = requests.post(f"{BASE_URL}/tax/upload", files=files, data=data, timeout=120)
        print(f"Status Code: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"SUCCESS - Doc Type: {result.get('doc_type')}")
            print(f"Summary length: {len(result.get('summary', ''))}")
        else:
            print(f"FAILED - {response.text}")
except Exception as e:
    print(f"ERROR: {e}")

# Test 3: Statement Analyzer - Deep Mode
print("\n[TEST 3] Statement Analyzer - Deep Mode with sample_statement.txt")
try:
    with open("samples/sample_statement.txt", "rb") as f:
        files = {"file": ("sample_statement.txt", f, "text/plain")}
        data = {"mode": "deep"}
        response = requests.post(f"{BASE_URL}/analyze", files=files, data=data, timeout=180)
        print(f"Status Code: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"SUCCESS - Model: {result['meta']['model']}, Mode: {result['meta']['mode']}")
        else:
            print(f"FAILED - {response.text}")
except Exception as e:
    print(f"ERROR: {e}")

print("\n" + "=" * 80)
print("TESTING COMPLETE")
print("=" * 80)

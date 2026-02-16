#!/bin/bash
# ============================================
# Credit Card Analyzer - Launch Script
# ============================================
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Step 1: Checking Docker ==="
if ! command -v docker &> /dev/null; then
    echo "ERROR: Docker is not installed or not in PATH."
    echo "Install Docker Desktop from https://www.docker.com/products/docker-desktop/"
    exit 1
fi
echo "Docker found: $(docker --version)"

echo ""
echo "=== Step 2: Starting containers (n8n + Ollama) ==="
docker compose up -d

echo ""
echo "=== Step 3: Waiting for Ollama to be ready ==="
for i in $(seq 1 30); do
    if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo "Ollama is ready!"
        break
    fi
    echo "  Waiting... ($i/30)"
    sleep 2
done

echo ""
echo "=== Step 4: Pulling Llama 3 model (this may take a while) ==="
docker exec ollama ollama pull llama3
echo "Model downloaded successfully!"

echo ""
echo "=== Step 5: Verifying n8n ==="
for i in $(seq 1 15); do
    if curl -s http://localhost:5678 > /dev/null 2>&1; then
        echo "n8n is ready!"
        break
    fi
    echo "  Waiting... ($i/15)"
    sleep 2
done

echo ""
echo "============================================"
echo "  ALL SYSTEMS GO!"
echo "============================================"
echo ""
echo "  n8n UI:     http://localhost:5678"
echo "  Ollama API: http://localhost:11434"
echo ""
echo "  Next steps:"
echo "  1. Open http://localhost:5678 in your browser"
echo "  2. Create an account (first time only)"
echo "  3. Click 'Add Workflow' > 'Import from File'"
echo "  4. Select: $SCRIPT_DIR/financial_workflow.json"
echo "  5. Drop your PDF statements in: $SCRIPT_DIR/input/"
echo "  6. Click 'Execute Workflow'"
echo ""

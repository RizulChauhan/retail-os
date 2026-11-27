#!/usr/bin/env bash
# Startup script for RetailAI Prototype (Group 22)
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "=========================================================="
echo "⚡  RetailAI: On-Device Qwen Copilot (Group 22 LPU)"
echo "   Lead Systems Developer: Rizul Chauhan (12525959)"
echo "   Course: K4P25GM - Artificial Intelligence Foundations"
echo "=========================================================="

# 1. Start Qwen llama.cpp server if not already running on port 8080
if ! ss -tulpn | grep -q ":8080"; then
    echo "Starting local Qwen 3.5 LLM on port 8080 (Snapdragon Oryon ARM64)..."
    /home/animeonly24h/git/llama.cpp/build/bin/llama-server \
        -m /home/animeonly24h/.cache/huggingface/hub/models--unsloth--Qwen3.5-2B-GGUF/snapshots/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf \
        --port 8080 -c 2048 -t 4 --host 127.0.0.1 --reasoning off > /tmp/llama-server.log 2>&1 &
    sleep 2
else
    echo "Local Qwen LLM server already active on port 8080."
fi

# 2. Start FastAPI Modern Web UI on port 8501
source venv/bin/activate
echo "Starting Modern Web App on http://localhost:8501..."
python3 -m uvicorn modern_app.main:app --host 0.0.0.0 --port 8501 --reload

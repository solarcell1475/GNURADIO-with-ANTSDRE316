#!/bin/bash
# Start vLLM server optimized for RTX 4090 16GB

set -e

PROJECT_ROOT="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
VENV_PATH="$HOME/fpga_ai_env"
LOG_DIR="$PROJECT_ROOT/logs/vllm"

mkdir -p "$LOG_DIR"

# Activate virtual environment
source "$VENV_PATH/bin/activate"

# Configuration for 16GB GPU
MODEL="mistralai/Mistral-7B-Instruct-v0.3"
HOST="localhost"
PORT=8000
GPU_MEMORY_UTIL=0.85
MAX_MODEL_LEN=8192

echo "========================================"
echo "Starting vLLM Server"
echo "========================================"
echo "Model: $MODEL"
echo "Host: $HOST"
echo "Port: $PORT"
echo "GPU Memory Utilization: $GPU_MEMORY_UTIL"
echo "Max Model Length: $MAX_MODEL_LEN"
echo "Log directory: $LOG_DIR"
echo "========================================"
echo ""
echo "Server will start in a few seconds..."
echo "API will be available at: http://$HOST:$PORT/v1"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

# Start vLLM with OpenAI-compatible API
python -m vllm.entrypoints.openai.api_server \
    --model "$MODEL" \
    --host "$HOST" \
    --port "$PORT" \
    --gpu-memory-utilization "$GPU_MEMORY_UTIL" \
    --max-model-len "$MAX_MODEL_LEN" \
    --tensor-parallel-size 1 \
    --disable-log-requests \
    2>&1 | tee "$LOG_DIR/vllm_$(date +%Y%m%d_%H%M%S).log"






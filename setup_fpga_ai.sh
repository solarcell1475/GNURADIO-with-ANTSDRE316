#!/bin/bash
# FPGA AI Closed-Loop Platform Setup Script
# Optimized for RTX 4090 16GB VRAM

set -e  # Exit on error

echo "========================================"
echo "FPGA AI Closed-Loop Platform Setup"
echo "Optimized for RTX 4090 (16GB VRAM)"
echo "========================================"

# Get project root
PROJECT_ROOT="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$PROJECT_ROOT"

# Configuration
VENV_PATH="$HOME/fpga_ai_env"
VLLM_PORT=8000
PYTHON_CMD=python3

echo ""
echo "Project root: $PROJECT_ROOT"
echo "Virtual environment: $VENV_PATH"
echo ""

# Step 1: Install system dependencies
echo "[1/8] Installing system dependencies..."
sudo apt-get update
sudo apt-get install -y \
    python3-pip \
    python3-venv \
    python3-dev \
    libiio-dev \
    libiio-utils \
    python3-libiio \
    build-essential \
    git \
    curl \
    wget

# Step 2: Create virtual environment
echo "[2/8] Creating Python virtual environment..."
if [ ! -d "$VENV_PATH" ]; then
    $PYTHON_CMD -m venv "$VENV_PATH"
    echo "Virtual environment created at $VENV_PATH"
else
    echo "Virtual environment already exists at $VENV_PATH"
fi

# Activate virtual environment
source "$VENV_PATH/bin/activate"

# Upgrade pip
pip install --upgrade pip setuptools wheel

# Step 3: Install PyTorch with CUDA support
echo "[3/8] Installing PyTorch with CUDA 12.1 support..."
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# Step 4: Install vLLM
echo "[4/8] Installing vLLM..."
pip install vllm

# Step 5: Install RAG and vector DB dependencies
echo "[5/8] Installing RAG/Vector DB dependencies..."
pip install \
    faiss-cpu \
    sentence-transformers \
    transformers \
    langchain \
    langchain-community \
    pypdf \
    python-docx \
    tiktoken

# Step 6: Install MCP and utilities
echo "[6/8] Installing MCP server and utilities..."
pip install \
    mcp \
    httpx \
    aiohttp \
    pydantic \
    pyyaml \
    python-dotenv

# Step 7: Install project requirements
echo "[7/8] Installing project-specific requirements..."
if [ -f "$PROJECT_ROOT/requirements.txt" ]; then
    pip install -r "$PROJECT_ROOT/requirements.txt"
fi

# Install additional tools
pip install \
    numpy \
    scipy \
    matplotlib \
    pandas \
    pylibiio

# Step 8: Download Mistral model (optimized for 16GB)
echo "[8/8] Setting up Mistral model..."
echo "Note: We'll use mistralai/Mistral-7B-Instruct-v0.3 (fits well in 16GB)"
echo "Model will be downloaded on first vLLM startup"

# Create directories
mkdir -p "$PROJECT_ROOT/tools"
mkdir -p "$PROJECT_ROOT/vivado"
mkdir -p "$PROJECT_ROOT/vivado/reports"
mkdir -p "$PROJECT_ROOT/rag_corpus/hdl"
mkdir -p "$PROJECT_ROOT/rag_corpus/logs"
mkdir -p "$PROJECT_ROOT/rag_corpus/docs"
mkdir -p "$PROJECT_ROOT/rag_index"
mkdir -p "$PROJECT_ROOT/mcp"
mkdir -p "$PROJECT_ROOT/agents"
mkdir -p "$PROJECT_ROOT/logs/closed_loop"
mkdir -p "$PROJECT_ROOT/logs/vllm"

# Create config file
cat > "$PROJECT_ROOT/config/fpga_ai_config.yaml" <<EOF
# FPGA AI Closed-Loop Platform Configuration

# GPU Configuration (RTX 4090 16GB)
gpu:
  memory_utilization: 0.85
  max_model_len: 8192
  tensor_parallel_size: 1

# vLLM Configuration
vllm:
  host: "localhost"
  port: 8000
  model: "mistralai/Mistral-7B-Instruct-v0.3"
  api_base: "http://localhost:8000/v1"

# Vivado Configuration (update with your paths)
vivado:
  install_path: "/tools/Xilinx/Vivado/2023.2"  # UPDATE THIS
  version: "2023.2"  # UPDATE THIS
  part: "xc7z020clg400-2"  # ANTSDR E316 uses Zynq-7020

# ANTSDR Configuration
antsdr:
  ip: "192.168.1.10"  # UPDATE THIS
  default_freq_mhz: 100
  default_sample_rate: 10000000
  default_bandwidth: 5000000

# RAG Configuration
rag:
  embedding_model: "sentence-transformers/all-MiniLM-L6-v2"
  chunk_size: 512
  chunk_overlap: 50
  top_k: 5

# Agent Configuration
agent:
  max_iterations: 5
  timing_target_wns: 0.0  # nanoseconds
  utilization_target_lut_pct: 80
  utilization_target_ff_pct: 80
EOF

echo ""
echo "========================================"
echo "Setup complete!"
echo "========================================"
echo ""
echo "Next steps:"
echo "1. Update configuration: config/fpga_ai_config.yaml"
echo "   - Set your Vivado path"
echo "   - Set your ANTSDR IP address"
echo ""
echo "2. Activate the environment:"
echo "   source $VENV_PATH/bin/activate"
echo ""
echo "3. Start vLLM server:"
echo "   ./start_vllm.sh"
echo ""
echo "4. Test the installation:"
echo "   python3 tools/test_environment.py"
echo ""
echo "Virtual environment: $VENV_PATH"
echo "Project root: $PROJECT_ROOT"
echo ""


w
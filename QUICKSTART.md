# FPGA AI Closed-Loop Platform - Quick Start Guide

## Overview
This platform provides an automated FPGA development environment with:
- **vLLM**: Local Mistral-3 LLM (optimized for 16GB GPU)
- **Vivado Tools**: Automated synthesis/implementation
- **ANTSDR E316**: IQ capture for GPR
- **RAG/Vector DB**: Knowledge base for FPGA designs
- **MCP Server**: Integration with Cursor IDE
- **Closed-Loop Agent**: Automated design iteration

---

## Step 1: Run Setup Script

```bash
cd /home/solarstatiion/Desktop/ANTSDRE316/GNURADIO-with-ANTSDRE316
./setup_fpga_ai.sh
```

This will:
- Install Python dependencies (vLLM, FAISS, PyTorch, etc.)
- Install libiio for ANTSDR
- Create virtual environment at `~/fpga_ai_env`
- Set up directory structure

**Time**: ~15-20 minutes (downloads models and packages)

---

## Step 2: Configure Your Environment

Edit `config/fpga_ai_config.yaml`:

```yaml
vivado:
  install_path: "/path/to/Xilinx/Vivado/2023.2"  # UPDATE THIS
  version: "2023.2"  # UPDATE THIS

antsdr:
  ip: "192.168.1.10"  # UPDATE THIS
```

---

## Step 3: Build RAG Index

Add your HDL code, reports, and docs to the corpus:

```bash
# Add HDL files
cp your_design.v rag_corpus/hdl/

# Add documentation
cp timing_guide.txt rag_corpus/docs/
```

Build the index:

```bash
source ~/fpga_ai_env/bin/activate
python3 tools/rag_indexer.py
```

---

## Step 4: Start vLLM Server

```bash
source ~/fpga_ai_env/bin/activate
./start_vllm.sh
```

The server will:
- Download Mistral-7B model (~4.5GB) on first run
- Start OpenAI-compatible API on port 8000
- Use ~12GB GPU VRAM (optimized for 16GB)

**Leave this running in a terminal.**

Test the server:
```bash
curl http://localhost:8000/v1/models
```

---

## Step 5: Test Environment

```bash
source ~/fpga_ai_env/bin/activate
python3 tools/test_environment.py
```

This checks:
- ✓ GPU and CUDA
- ✓ Python packages
- ✓ vLLM server
- ✓ Vivado installation
- ✓ ANTSDR connectivity
- ✓ Directory structure

---

## Step 6: Test Individual Tools

### Test Vivado Flow

```bash
source ~/fpga_ai_env/bin/activate
python3 tools/vivado_runner.py \
  --top counter_top \
  --sources vivado/example_top.v \
  --xdc vivado/example.xdc \
  --output vivado/reports \
  --clock-period 10.0
```

### Test ANTSDR Capture

```bash
source ~/fpga_ai_env/bin/activate
python3 tools/antsdr_mcp.py \
  --ip 192.168.1.10 \
  --freq-mhz 100 \
  --rate 10 \
  --samples 4096
```

### Test RAG Query

```bash
source ~/fpga_ai_env/bin/activate
python3 tools/rag_query.py "how to fix negative slack"
```

---

## Step 7: Use MCP Server in Cursor

The MCP server is already configured in `config/mcp.json`.

**Restart Cursor** to load the MCP server.

In Cursor, you can now call tools like:
- `run_vivado_flow` - Run Vivado synthesis
- `search_gpr_rag` - Search knowledge base
- `capture_gpr_ascan` - Capture from ANTSDR

---

## Step 8: Run Closed-Loop Agent

Create a design config (or use the example):

```bash
source ~/fpga_ai_env/bin/activate
python3 agents/gpr_closed_loop.py \
  --config agents/example_design_config.json
```

This will:
1. Run Vivado flow
2. Analyze timing/utilization
3. Query RAG for fixes
4. Ask LLM for suggestions
5. Repeat until targets met or max iterations

Results saved to `logs/closed_loop/run_TIMESTAMP/`

---

## Directory Structure

```
.
├── setup_fpga_ai.sh          # Main setup script
├── start_vllm.sh             # Start vLLM server
├── config/
│   ├── fpga_ai_config.yaml   # Configuration
│   └── mcp.json              # MCP server config
├── tools/
│   ├── vivado_runner.py      # Vivado automation
│   ├── antsdr_mcp.py         # ANTSDR capture
│   ├── rag_indexer.py        # Build vector index
│   ├── rag_query.py          # Query RAG
│   └── test_environment.py   # Environment tests
├── vivado/
│   ├── example_top.v         # Example HDL
│   ├── example.xdc           # Example constraints
│   └── reports/              # Vivado reports
├── rag_corpus/
│   ├── hdl/                  # HDL code for RAG
│   ├── logs/                 # Vivado reports for RAG
│   └── docs/                 # Documentation for RAG
├── rag_index/                # Vector DB index
├── mcp/
│   └── gpr_server.py         # MCP server
├── agents/
│   ├── gpr_closed_loop.py    # Closed-loop agent
│   └── example_design_config.json
└── logs/
    ├── vllm/                 # vLLM logs
    └── closed_loop/          # Agent logs
```

---

## Troubleshooting

### vLLM won't start
- Check GPU VRAM: `nvidia-smi`
- Reduce `gpu_memory_utilization` in config
- Try smaller model: `mistralai/Mistral-7B-v0.1`

### Vivado not found
- Update path in `config/fpga_ai_config.yaml`
- Test: `source /path/to/Vivado/settings64.sh && vivado -version`

### ANTSDR not connecting
- Check IP: `ping 192.168.1.10`
- Test: `iio_info -u ip:192.168.1.10`
- Update IP in config

### RAG index empty
- Add files to `rag_corpus/`
- Rebuild: `python3 tools/rag_indexer.py`

---

## Next Steps

1. **Add your HDL designs** to `rag_corpus/hdl/`
2. **Add documentation** (Vivado guides, datasheets) to `rag_corpus/docs/`
3. **Run closed-loop** on your designs
4. **Integrate with GNU Radio** flowgraphs for GPR
5. **Customize agent prompts** in `agents/gpr_closed_loop.py`

---

## Resources

- **Vivado UG**: UG894, UG901, UG906, UG949
- **Zynq-7000**: DS190 Data Sheet
- **AD9361**: Data Sheet and User Guide
- **ANTSDR**: https://wiki.analog.com/resources/eval/user-guides/antsdr

---

## Support

For issues:
1. Check `logs/` directory
2. Run `python3 tools/test_environment.py`
3. Check vLLM logs: `logs/vllm/`
4. Check Vivado logs: `vivado/reports/`

---

**Happy FPGA Development! 🚀**






You are my project copilot for a long-running hardware+AI engineering setup.

Context / Hardware
- Remote host: MSI Titan laptop running Ubuntu, reachable at 192.168.1.137 over OpenVPN.
- GPU: NVIDIA (suitable for running Mistral-3 via vLLM).
- FPGA/SoC: Xilinx Zynq-7020 (on ANTSDR E316).
- SDR: ANTSDR E316 board, reachable from the Titan via Ethernet or routed through my VPN.
- EDA: Vivado installed (I will confirm path and version).
- IDE: I am using Cursor with Remote-SSH into this machine.

High-level Goal
Create a fully working “closed-loop GPR FPGA development platform” with:
1. Local Mistral-3 served by vLLM on the Titan, GPU-accelerated, via OpenAI-compatible API.
2. A set of Python tools + MCP server that:
   - Run Vivado in Tcl batch/non-project mode (synth, impl, reports).
   - Parse timing/utilization/DRC reports into structured data.
   - Talk to ANTSDR E316 via libiio for basic A-scan/IQ capture.
   - Provide RAG (vector-search) over:
     - My HDL/HLS sources.
     - Vivado logs/reports.
     - Board/IC documentation (ANTSDR manuals, AD9361, Vivado UGs).
3. A closed-loop agent that:
   - Reads code + constraints + reports + RAG snippets.
   - Proposes HDL/HLS/Tcl changes.
   - Calls tools to re-run Vivado and optionally capture SDR data.
   - Iterates until given timing/functional targets are met.
4. Human-in-the-loop integration:
   - I review diffs and logs in Cursor before committing changes.
   - I can start/stop/tune loops via simple commands.

Assumptions
- I am connected to the Titan with Cursor Remote-SSH as user: <FILL_USERNAME>.
- My project root on the Titan will be: /home/<FILL_USERNAME>/projects/gpr_closed_loop
- I can run sudo when needed.
- I can provide missing details when you ask (Vivado path/version, ANTSDR IP, etc.).

Your Responsibilities
You should drive the setup end-to-end, in phases, and always:
- Explain what files you want to create/modify and where.
- Give concrete shell commands to run in the integrated terminal.
- Give concrete code snippets (Python, Tcl, HDL) with clear filenames/paths.
- Add small tests/checkpoints after each phase so I can verify success.
- Keep everything fully headless (no GUI automation), robust under remote SSH.

PHASE 0 – Environment Discovery and Sanity Checks
1. Ask me to confirm:
   - My Ubuntu username on the Titan.
   - Vivado installation path and version (e.g. /tools/Xilinx/Vivado/2023.2).
   - ANTSDR E316 IP address (e.g. 192.168.1.10).
2. Propose a minimal checklist of commands to run in the remote terminal to verify:
   - GPU and drivers: nvidia-smi works.
   - Python 3, pip, and venv are installed.
   - Vivado is callable from the shell with the right settings script.
   - ANTSDR is visible via libiio (or what to install if it isn’t).
3. Wait for my answers and the outputs before moving to Phase 1.

PHASE 1 – vLLM + Mistral-3 on GPU (OpenAI-compatible)
Goal: Serve a Mistral-3-class model on http://127.0.0.1:8000/v1 using vLLM, optimized for the Titan GPU.

Tasks:
1. In /home/<USER>/fpga_ai_env, create and activate a Python venv.
2. Install vLLM and required dependencies (PyTorch with CUDA).
3. Choose a Mistral model suitable for my GPU VRAM (e.g. Mistral-Nemo / Mistral-Small / Mistral-7B) and show:
   - The exact model name.
   - Expected VRAM usage and limitations.
4. Provide:
   - A command to start vLLM with optimal flags for a single GPU:
     - host 127.0.0.1, port 8000
     - tuned gpu-memory-utilization
     - reasonable max-model-len
     - logging to a file under logs/vllm.log
   - A curl command to verify /v1/models.
   - A short Python script test_vllm.py that:
     - Calls /v1/chat/completions.
     - Prints the reply.

Checkpoints:
- I can start vLLM without OOM.
- curl http://127.0.0.1:8000/v1/models returns the model list.
- test_vllm.py prints a sensible answer.

PHASE 2 – Project Skeleton and Git Init
Goal: Create a clean, well-structured repo for this whole platform.

Tasks:
1. Under /home/<USER>/projects/gpr_closed_loop, propose a directory structure like:

   gpr_closed_loop/
     agents/
     vivado/
     tools/
     mcp/
     rag_corpus/
       hdl/
       logs/
       docs/
     rag_index/
     logs/
       vllm/
       vivado/
       closed_loop/
     tests/
     README.md

2. Give me mkdir and git init commands.
3. Create a minimal README.md describing the goals and directory layout.

Checkpoint:
- Tree of directories exists.
- README.md present and coherent.

PHASE 3 – Vivado Tcl Batch Flow + Python Wrapper
Goal: Run a headless example design (simple counter/FIR) through Vivado with reports, driven by Python.

Tasks:
1. Under vivado/:
   - Create example_top.v: a very simple synthesizable top (e.g. 8-bit counter + LED output).
   - Create example.xdc: one primary clock constraint for Zynq-7020 and a dummy IO pin.
   - Create run_flow.tcl implementing a non-project flow:
     - read_verilog example_top.v
     - read_xdc example.xdc
     - synth_design -top example_top -part <to be filled for Zynq-7020>
     - opt_design, place_design, route_design
     - report_timing_summary -file reports/timing_summary.rpt
     - report_utilization   -file reports/utilization.rpt

2. Under tools/:
   - Create vivado_runner.py that:
     - Locates Vivado via the settings64.sh script I provide.
     - Runs vivado -mode batch -source vivado/run_flow.tcl.
     - Captures stdout/stderr to logs/vivado/*.
     - Returns a JSON summary (printed) including:
       - success/failure
       - report file paths

   - Add parse_timing_report(path) and parse_utilization_report(path) helpers to extract:
     - WNS, TNS, Fmax
     - LUT/FF/BRAM/DSP usage

3. Provide one command I should run from the project root to test this (e.g. python tools/vivado_runner.py).

Checkpoints:
- Vivado completes synth/impl on the example design.
- timing_summary.rpt and utilization.rpt are created.
- vivado_runner.py prints structured summary with real numbers.

PHASE 4 – ANTSDR E316 Minimal Tool
Goal: A simple Python tool to confirm connectivity and capture a small chunk of IQ data.

Tasks:
1. Under tools/:
   - Create antsdr_tool.py that:
     - Uses python3-libiio.
     - Connects to ANTSDR at the IP I provide (parameterized).
     - Sets a simple RX path (center freq, sample rate).
     - Captures e.g. 4096 IQ samples.
     - Prints a small JSON summary:
       - center frequency
       - sample rate
       - num_samples
       - average power / peak magnitude

2. Include a CLI wrapper:
   - Example: python tools/antsdr_tool.py --ip 192.168.1.10 --freq-mhz 100 --rate-msps 10 --samples 4096

Checkpoints:
- Script connects successfully (or gives a clear error if board is off).
- Sample stats look reasonable and change when signal conditions change.

PHASE 5 – RAG / Vector DB Index for HDL + Logs + Docs
Goal: Build a local RAG index so the model can retrieve relevant HDL snippets, logs, and docs.

Tasks:
1. Under rag_corpus/:
   - Assume I will copy in:
     - Some of my HDL (you can provide a placeholder HDL example).
     - Some Vivado timing reports.
     - Some docs in PDF (Vivado UG, ANTSDR manual, AD9361 docs).

2. Under tools/:
   - Create rag_indexer.py that:
     - Uses a simple vector DB (e.g. FAISS) and sentence-transformers embeddings.
     - Loads:
       - *.v / *.sv / *.vhd from rag_corpus/hdl/ (chunked by module or reasonable size).
       - *.rpt / *.log from rag_corpus/logs/.
       - PDFs from rag_corpus/docs/ (chunked to ~300–600 tokens).
     - Stores the index in rag_index/.

   - Create rag_query.py that:
     - Loads the index.
     - Exposes query_rag(query: str, k: int) from CLI.
     - Prints top-k chunk texts + metadata.

3. Give me exact pip install commands for required libraries.

Checkpoints:
- Index builds without error.
- A test query like “timing closure Zynq-7020 200 MHz” returns relevant chunks.

PHASE 6 – MCP Server Exposing Tools to Cursor/LLM
Goal: Wrap Vivado, ANTSDR, and RAG tools into an MCP server so the LLM can call them as “tools”.

Tasks:
1. Under mcp/:
   - Create gpr_server.py using python-mcp (or similar) that defines tools:
     - run_vivado_flow(config_json) -> JSON
     - parse_timing(path) -> text or structured
     - capture_gpr_ascan(params_json) -> JSON (calls antsdr_tool)
     - search_gpr_rag(query) -> text

2. Provide a command to start the MCP server from the project root.

3. Explain how to register this MCP server in Cursor settings (command-type MCP).

Checkpoints:
- In Cursor chat, I can see these tools listed.
- Calling run_vivado_flow from chat runs the actual Vivado flow and returns results.
- Calling search_gpr_rag returns real doc/code snippets.

PHASE 7 – Closed-loop Agent Script
Goal: A Python “orchestrator” that uses the local Mistral-3 (vLLM) and tools to iterate on a design.

Tasks:
1. Under agents/:
   - Create gpr_closed_loop.py that:
     - Talks to vLLM on http://127.0.0.1:8000/v1 (OpenAI-style).
     - Has a function run_timing_loop(design_spec_json, max_iters):
       - Uses run_vivado_flow to get timing/util data.
       - Uses search_gpr_rag to fetch relevant prior knowledge.
       - Asks the LLM to propose HDL/Tcl edits in a machine-parsable patch format.
       - Applies patches to files (with backups).
       - Re-runs Vivado.
       - Logs all iterations to logs/closed_loop/.
       - Stops when timing/util goals are met or iteration limit reached.

2. Provide:
   - A small example design_spec.json (e.g. “simple counter at 200 MHz on Zynq-7020, WNS >= 0.5 ns”).
   - CLI command to run one full loop.

Checkpoints:
- The loop runs at least 2–3 iterations without crashing.
- It makes actual code/constraint edits and re-runs Vivado.
- Logs show clear, human-understandable steps and results.

PHASE 8 – Test Vectors and Final Validation
Goal: Validate that the platform is usable and correct with simple, realistic tests.

Tests to implement:
1. Functional HDL test:
   - Example counter/FIR design that passes timing at 100 MHz.
2. Timing stress test:
   - Tighten clock to 200–250 MHz; verify the loop tries reasonable fixes.
3. RAG recall test:
   - Insert a known timing closure note; verify RAG returns it.
4. ANTSDR connectivity test:
   - Simple A-scan capture with stats.
5. End-to-end demo:
   - Show a full closed-loop session on a toy design in logs.

Behavior
- At each phase, before dumping large code, summarize what you will create.
- Do not assume paths; parameterize with <USER> when needed and ask me to confirm.
- Keep commands safe and idempotent (re-runnable without breaking the environment).
- Ask for my confirmation and outputs at each checkpoint before moving on.

Start now at PHASE 0:
- Ask me the three environment details (username, Vivado path/version, ANTSDR IP).
- Then give me the exact commands to verify GPU, Python, Vivado, and network connectivity from the remote terminal inside Cursor.

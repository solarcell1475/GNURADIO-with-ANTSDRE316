#!/usr/bin/env python3
"""
Environment Test Suite for FPGA AI Closed-Loop Platform
Tests all components: GPU, vLLM, Vivado, ANTSDR, RAG
"""

import sys
import subprocess
import os
import yaml
from pathlib import Path

# Colors for terminal output
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
RESET = '\033[0m'

def print_test(name, status, message=""):
    """Print test result with color"""
    if status == "PASS":
        print(f"[{GREEN}✓{RESET}] {name}")
        if message:
            print(f"    {message}")
    elif status == "FAIL":
        print(f"[{RED}✗{RESET}] {name}")
        if message:
            print(f"    {RED}{message}{RESET}")
    elif status == "WARN":
        print(f"[{YELLOW}!{RESET}] {name}")
        if message:
            print(f"    {YELLOW}{message}{RESET}")
    elif status == "INFO":
        print(f"[{BLUE}i{RESET}] {name}")
        if message:
            print(f"    {message}")

def run_command(cmd, check=False):
    """Run shell command and return output"""
    try:
        result = subprocess.run(
            cmd, 
            shell=True, 
            capture_output=True, 
            text=True,
            timeout=10
        )
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        return False, "", str(e)

def test_gpu():
    """Test GPU availability and VRAM"""
    print("\n" + "="*50)
    print("GPU Tests")
    print("="*50)
    
    success, stdout, stderr = run_command("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader")
    if success and stdout:
        gpu_info = stdout.strip().split(',')
        gpu_name = gpu_info[0].strip()
        gpu_vram = gpu_info[1].strip()
        print_test(f"GPU Detected: {gpu_name}", "PASS", f"VRAM: {gpu_vram}")
        return True
    else:
        print_test("GPU Detection", "FAIL", "nvidia-smi failed")
        return False

def test_python_env():
    """Test Python environment and packages"""
    print("\n" + "="*50)
    print("Python Environment Tests")
    print("="*50)
    
    # Python version
    py_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print_test(f"Python Version: {py_version}", "PASS")
    
    # Required packages
    packages = [
        "torch",
        "vllm",
        "faiss",
        "sentence_transformers",
        "mcp",
        "yaml",
        "numpy"
    ]
    
    all_installed = True
    for package in packages:
        try:
            __import__(package)
            print_test(f"Package: {package}", "PASS")
        except ImportError:
            print_test(f"Package: {package}", "FAIL", "Not installed")
            all_installed = False
    
    return all_installed

def test_torch_cuda():
    """Test PyTorch CUDA support"""
    print("\n" + "="*50)
    print("PyTorch CUDA Tests")
    print("="*50)
    
    try:
        import torch
        cuda_available = torch.cuda.is_available()
        
        if cuda_available:
            device_count = torch.cuda.device_count()
            device_name = torch.cuda.get_device_name(0)
            print_test("CUDA Available", "PASS", f"{device_count} GPU(s): {device_name}")
            
            # Test tensor allocation
            try:
                x = torch.randn(1000, 1000).cuda()
                print_test("GPU Tensor Allocation", "PASS")
                return True
            except Exception as e:
                print_test("GPU Tensor Allocation", "FAIL", str(e))
                return False
        else:
            print_test("CUDA Available", "FAIL", "PyTorch cannot see GPU")
            return False
    except Exception as e:
        print_test("PyTorch CUDA Test", "FAIL", str(e))
        return False

def test_vllm_server():
    """Test vLLM server connectivity"""
    print("\n" + "="*50)
    print("vLLM Server Tests")
    print("="*50)
    
    try:
        import httpx
        
        # Try to connect to vLLM server
        client = httpx.Client(timeout=5.0)
        try:
            response = client.get("http://localhost:8000/v1/models")
            if response.status_code == 200:
                models = response.json()
                print_test("vLLM Server", "PASS", f"Available models: {len(models.get('data', []))}")
                return True
            else:
                print_test("vLLM Server", "FAIL", f"HTTP {response.status_code}")
                return False
        except httpx.ConnectError:
            print_test("vLLM Server", "WARN", "Server not running. Start with: ./start_vllm.sh")
            return False
        finally:
            client.close()
    except Exception as e:
        print_test("vLLM Server Test", "FAIL", str(e))
        return False

def test_vivado():
    """Test Vivado availability"""
    print("\n" + "="*50)
    print("Vivado Tests")
    print("="*50)
    
    # Load config
    config_path = Path(__file__).parent.parent / "config" / "fpga_ai_config.yaml"
    if config_path.exists():
        with open(config_path) as f:
            config = yaml.safe_load(f)
            vivado_path = config.get('vivado', {}).get('install_path', '')
    else:
        vivado_path = '/tools/Xilinx/Vivado/2023.2'
    
    # Check if Vivado exists
    vivado_exe = Path(vivado_path) / "bin" / "vivado"
    if vivado_exe.exists():
        print_test("Vivado Installation", "PASS", f"Found at {vivado_path}")
        
        # Try to get version
        settings_file = Path(vivado_path) / "settings64.sh"
        if settings_file.exists():
            cmd = f"source {settings_file} && vivado -version | head -1"
            success, stdout, _ = run_command(cmd)
            if success:
                print_test("Vivado Version", "PASS", stdout.strip())
                return True
        
        return True
    else:
        print_test("Vivado Installation", "WARN", 
                  f"Not found at {vivado_path}. Update config/fpga_ai_config.yaml")
        return False

def test_antsdr():
    """Test ANTSDR connectivity"""
    print("\n" + "="*50)
    print("ANTSDR E316 Tests")
    print("="*50)
    
    # Check if iio_info exists
    success, _, _ = run_command("which iio_info")
    if not success:
        print_test("libiio tools", "FAIL", "iio_info not found. Run: sudo apt install libiio-utils")
        return False
    
    print_test("libiio tools", "PASS")
    
    # Load config for IP
    config_path = Path(__file__).parent.parent / "config" / "fpga_ai_config.yaml"
    if config_path.exists():
        with open(config_path) as f:
            config = yaml.safe_load(f)
            antsdr_ip = config.get('antsdr', {}).get('ip', '192.168.1.10')
    else:
        antsdr_ip = '192.168.1.10'
    
    # Try to connect
    success, stdout, stderr = run_command(f"timeout 5 iio_info -u ip:{antsdr_ip} 2>&1 | head -5")
    if success and "IIO context" in stdout:
        print_test(f"ANTSDR Connection", "PASS", f"Connected to {antsdr_ip}")
        return True
    else:
        print_test(f"ANTSDR Connection", "WARN", 
                  f"Cannot connect to {antsdr_ip}. Check network and update config.")
        return False

def test_directories():
    """Test project directory structure"""
    print("\n" + "="*50)
    print("Directory Structure Tests")
    print("="*50)
    
    project_root = Path(__file__).parent.parent
    required_dirs = [
        "tools",
        "vivado",
        "vivado/reports",
        "rag_corpus/hdl",
        "rag_corpus/logs",
        "rag_corpus/docs",
        "rag_index",
        "mcp",
        "agents",
        "logs/closed_loop",
        "logs/vllm",
        "config"
    ]
    
    all_exist = True
    for dir_path in required_dirs:
        full_path = project_root / dir_path
        if full_path.exists():
            print_test(f"Directory: {dir_path}", "PASS")
        else:
            print_test(f"Directory: {dir_path}", "FAIL", "Missing")
            all_exist = False
    
    return all_exist

def main():
    """Run all tests"""
    print(f"\n{BLUE}{'='*50}")
    print("FPGA AI Closed-Loop Platform - Environment Test")
    print(f"{'='*50}{RESET}\n")
    
    results = {
        "GPU": test_gpu(),
        "Python Environment": test_python_env(),
        "PyTorch CUDA": test_torch_cuda(),
        "vLLM Server": test_vllm_server(),
        "Vivado": test_vivado(),
        "ANTSDR": test_antsdr(),
        "Directories": test_directories()
    }
    
    # Summary
    print(f"\n{BLUE}{'='*50}")
    print("Test Summary")
    print(f"{'='*50}{RESET}\n")
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for name, result in results.items():
        status = "PASS" if result else "FAIL/WARN"
        print_test(f"{name}: {status}", "PASS" if result else "WARN")
    
    print(f"\n{BLUE}Results: {passed}/{total} tests passed{RESET}\n")
    
    if passed == total:
        print(f"{GREEN}All tests passed! System is ready.{RESET}\n")
        return 0
    else:
        print(f"{YELLOW}Some tests failed or have warnings. Check messages above.{RESET}\n")
        return 1

if __name__ == "__main__":
    sys.exit(main())






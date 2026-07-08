#!/usr/bin/env python3
"""
GPR Closed-Loop Agent
Automatically iterates on FPGA designs using Vivado, RAG, and vLLM
"""

import sys
import json
import argparse
from pathlib import Path
from datetime import datetime
import yaml
import shutil

sys.path.insert(0, str(Path(__file__).parent.parent))

from tools.vivado_runner import VivadoRunner
from tools.rag_query import RAGQuery

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False
    print("ERROR: httpx not installed. Run: pip install httpx")

class ClosedLoopAgent:
    """Automated FPGA design iteration agent"""
    
    def __init__(self, config_path=None):
        """Initialize agent with configuration"""
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config" / "fpga_ai_config.yaml"
        
        with open(config_path) as f:
            self.config = yaml.safe_load(f)
        
        self.vllm_config = self.config.get('vllm', {})
        self.agent_config = self.config.get('agent', {})
        
        self.api_base = self.vllm_config.get('api_base', 'http://localhost:8000/v1')
        self.model = self.vllm_config.get('model', 'mistralai/Mistral-7B-Instruct-v0.3')
        
        self.max_iterations = self.agent_config.get('max_iterations', 5)
        self.target_wns = self.agent_config.get('timing_target_wns', 0.0)
        self.target_lut_pct = self.agent_config.get('utilization_target_lut_pct', 80)
        
        self.vivado = VivadoRunner()
        
        # Try to load RAG
        index_dir = Path(__file__).parent.parent / "rag_index"
        if index_dir.exists():
            try:
                self.rag = RAGQuery(index_dir)
            except:
                self.rag = None
                print("Warning: RAG not available")
        else:
            self.rag = None
        
        self.log_dir = Path(__file__).parent.parent / "logs" / "closed_loop"
        self.log_dir.mkdir(parents=True, exist_ok=True)
    
    def call_llm(self, messages, temperature=0.7, max_tokens=2000):
        """Call vLLM API"""
        if not HTTPX_AVAILABLE:
            raise ImportError("httpx not installed")
        
        url = f"{self.api_base}/chat/completions"
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }
        
        client = httpx.Client(timeout=120.0)
        try:
            response = client.post(url, json=payload)
            response.raise_for_status()
            result = response.json()
            return result['choices'][0]['message']['content']
        except httpx.ConnectError:
            raise ConnectionError(f"Cannot connect to vLLM server at {self.api_base}. Start with: ./start_vllm.sh")
        except Exception as e:
            raise RuntimeError(f"LLM call failed: {e}")
        finally:
            client.close()
    
    def analyze_results(self, vivado_result):
        """Analyze Vivado results and determine if targets are met"""
        timing = vivado_result.get('timing', {})
        util = vivado_result.get('utilization', {})
        
        wns = timing.get('wns', -999)
        lut_pct = util.get('lut', {}).get('percent', 0)
        
        timing_met = wns >= self.target_wns
        util_met = lut_pct <= self.target_lut_pct
        
        analysis = {
            "timing_met": timing_met,
            "utilization_met": util_met,
            "all_targets_met": timing_met and util_met,
            "wns": wns,
            "target_wns": self.target_wns,
            "lut_percent": lut_pct,
            "target_lut_percent": self.target_lut_pct
        }
        
        return analysis
    
    def query_rag_for_fixes(self, analysis):
        """Query RAG for relevant timing/utilization fixes"""
        if self.rag is None:
            return "No RAG knowledge base available"
        
        # Build query based on issues
        queries = []
        if not analysis['timing_met']:
            queries.append(f"fix negative slack timing closure {analysis['wns']} ns")
        if not analysis['utilization_met']:
            queries.append(f"reduce LUT utilization {analysis['lut_percent']}%")
        
        all_results = []
        for query in queries:
            results = self.rag.query(query, top_k=3)
            all_results.extend(results)
        
        # Format results
        formatted = []
        for r in all_results[:5]:  # Limit to top 5
            formatted.append(f"--- {r['metadata'].get('filename', 'unknown')} ---\n{r['text'][:300]}")
        
        return "\n\n".join(formatted)
    
    def generate_fix_suggestions(self, vivado_result, analysis, rag_context, iteration):
        """Ask LLM for fix suggestions"""
        
        system_prompt = """You are an expert FPGA design engineer specializing in Xilinx Zynq-7020.
Your job is to analyze Vivado timing and utilization reports and suggest specific HDL or constraint changes
to meet timing and resource targets.

Provide concrete, actionable suggestions such as:
- Adding pipeline stages
- Adjusting clock constraints
- Using DSP blocks instead of LUTs
- Reducing logic depth
- Register placement hints

Format your response as a numbered list of specific changes."""
        
        user_prompt = f"""# Design Iteration {iteration}

## Current Results:
- WNS (Worst Negative Slack): {analysis['wns']:.3f} ns (target: {self.target_wns} ns)
- LUT Utilization: {analysis['lut_percent']:.1f}% (target: < {self.target_lut_pct}%)

## Timing Status: {'✓ MET' if analysis['timing_met'] else '✗ VIOLATED'}
## Utilization Status: {'✓ MET' if analysis['utilization_met'] else '✗ EXCEEDED'}

## Full Vivado Results:
{json.dumps(vivado_result, indent=2)}

## Relevant Design Patterns from Knowledge Base:
{rag_context}

## Task:
Suggest 2-3 specific, high-impact changes to improve timing and/or reduce utilization.
Be concrete and implementable. Focus on the biggest issues first.
"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        try:
            response = self.call_llm(messages, temperature=0.7, max_tokens=1500)
            return response
        except Exception as e:
            return f"ERROR calling LLM: {e}"
    
    def run_loop(self, design_config):
        """Run closed-loop optimization"""
        
        print("\n" + "="*70)
        print("GPR CLOSED-LOOP FPGA OPTIMIZATION")
        print("="*70)
        print(f"Design: {design_config['top_module']}")
        print(f"Max iterations: {self.max_iterations}")
        print(f"Target WNS: >= {self.target_wns} ns")
        print(f"Target LUT: <= {self.target_lut_pct}%")
        print("="*70 + "\n")
        
        # Create iteration log directory
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        run_dir = self.log_dir / f"run_{timestamp}"
        run_dir.mkdir(parents=True, exist_ok=True)
        
        # Save initial design config
        with open(run_dir / "config.json", 'w') as f:
            json.dump(design_config, f, indent=2)
        
        iteration_log = []
        
        for iteration in range(1, self.max_iterations + 1):
            print(f"\n{'='*70}")
            print(f"ITERATION {iteration}/{self.max_iterations}")
            print(f"{'='*70}\n")
            
            iter_dir = run_dir / f"iter_{iteration:02d}"
            iter_dir.mkdir(exist_ok=True)
            
            # Backup current design files
            for src_file in design_config['source_files']:
                src_path = Path(src_file)
                if src_path.exists():
                    shutil.copy(src_path, iter_dir / src_path.name)
            
            # Run Vivado
            print(f"[{iteration}] Running Vivado flow...")
            vivado_result = self.vivado.run_flow(
                top_module=design_config['top_module'],
                src_files=design_config['source_files'],
                constraint_file=design_config['constraint_file'],
                output_dir=str(iter_dir / "vivado_reports"),
                clock_period_ns=design_config.get('clock_period_ns', 10.0)
            )
            
            # Analyze results
            analysis = self.analyze_results(vivado_result)
            
            print(f"\n[{iteration}] Results:")
            print(f"  WNS: {analysis['wns']:.3f} ns (target: >= {self.target_wns}) - {'✓' if analysis['timing_met'] else '✗'}")
            print(f"  LUT: {analysis['lut_percent']:.1f}% (target: <= {self.target_lut_pct}) - {'✓' if analysis['utilization_met'] else '✗'}")
            
            # Check if done
            if analysis['all_targets_met']:
                print(f"\n{'='*70}")
                print(f"SUCCESS! All targets met in iteration {iteration}")
                print(f"{'='*70}\n")
                
                iteration_log.append({
                    "iteration": iteration,
                    "vivado_result": vivado_result,
                    "analysis": analysis,
                    "status": "success",
                    "message": "All targets met"
                })
                break
            
            # Query RAG for help
            print(f"\n[{iteration}] Querying knowledge base...")
            rag_context = self.query_rag_for_fixes(analysis)
            
            # Get LLM suggestions
            print(f"[{iteration}] Generating fix suggestions...")
            try:
                suggestions = self.generate_fix_suggestions(vivado_result, analysis, rag_context, iteration)
                print(f"\n[{iteration}] Suggestions from AI:")
                print("-" * 70)
                print(suggestions)
                print("-" * 70)
            except Exception as e:
                suggestions = f"ERROR: {e}"
                print(f"\n[{iteration}] Failed to get suggestions: {e}")
            
            # Log iteration
            iteration_log.append({
                "iteration": iteration,
                "vivado_result": vivado_result,
                "analysis": analysis,
                "rag_context": rag_context[:500],  # Truncate for log
                "suggestions": suggestions,
                "status": "in_progress"
            })
            
            # Save iteration log
            with open(iter_dir / "iteration_log.json", 'w') as f:
                json.dump(iteration_log[-1], f, indent=2)
            
            # For automation, we'd apply patches here
            # For now, we stop and let the user review
            if iteration < self.max_iterations:
                print(f"\n[{iteration}] Iteration complete. Review suggestions and manually apply changes.")
                print(f"[{iteration}] Press Enter to continue to next iteration, or Ctrl+C to stop...")
                try:
                    input()
                except KeyboardInterrupt:
                    print("\n\nStopped by user.")
                    break
        
        # Final summary
        print(f"\n{'='*70}")
        print("CLOSED-LOOP RUN COMPLETE")
        print(f"{'='*70}")
        print(f"Total iterations: {len(iteration_log)}")
        print(f"Final status: {'SUCCESS' if analysis['all_targets_met'] else 'INCOMPLETE'}")
        print(f"Results saved to: {run_dir}")
        print(f"{'='*70}\n")
        
        # Save full log
        with open(run_dir / "full_log.json", 'w') as f:
            json.dump(iteration_log, f, indent=2)
        
        return iteration_log

def main():
    """CLI interface"""
    parser = argparse.ArgumentParser(description="Run closed-loop FPGA optimization")
    parser.add_argument("--config", required=True, help="Design config JSON file")
    parser.add_argument("--max-iter", type=int, help="Override max iterations")
    
    args = parser.parse_args()
    
    # Load design config
    with open(args.config) as f:
        design_config = json.load(f)
    
    # Create agent
    agent = ClosedLoopAgent()
    
    if args.max_iter:
        agent.max_iterations = args.max_iter
    
    # Run loop
    try:
        results = agent.run_loop(design_config)
        return 0
    except KeyboardInterrupt:
        print("\nInterrupted by user")
        return 1
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())






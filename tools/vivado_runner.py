#!/usr/bin/env python3
"""
Vivado Batch Flow Runner
Runs Vivado synthesis/implementation in headless mode and parses reports
"""

import argparse
import subprocess
import json
import re
from pathlib import Path
from datetime import datetime
import yaml

class VivadoRunner:
    """Manages Vivado batch flow execution and report parsing"""
    
    def __init__(self, config_path=None):
        """Initialize with configuration"""
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config" / "fpga_ai_config.yaml"
        
        with open(config_path) as f:
            config = yaml.safe_load(f)
        
        self.vivado_config = config.get('vivado', {})
        self.vivado_path = Path(self.vivado_config.get('install_path', '/tools/Xilinx/Vivado/2023.2'))
        self.part = self.vivado_config.get('part', 'xc7z020clg400-2')
        
    def run_flow(self, top_module, src_files, constraint_file, output_dir, clock_period_ns=10.0):
        """
        Run complete Vivado flow: synth -> place -> route -> report
        
        Args:
            top_module: Name of top module
            src_files: List of Verilog/VHDL source files
            constraint_file: XDC constraint file
            output_dir: Output directory for reports and logs
            clock_period_ns: Target clock period in nanoseconds
            
        Returns:
            dict: Summary with timing, utilization, and status
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create Tcl script
        tcl_script = self._generate_tcl_script(
            top_module, src_files, constraint_file, output_dir, clock_period_ns
        )
        
        tcl_file = output_dir / "run_flow.tcl"
        with open(tcl_file, 'w') as f:
            f.write(tcl_script)
        
        # Run Vivado
        vivado_exe = self.vivado_path / "bin" / "vivado"
        settings_file = self.vivado_path / "settings64.sh"
        
        log_file = output_dir / f"vivado_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        
        cmd = f"source {settings_file} && {vivado_exe} -mode batch -source {tcl_file} -notrace"
        
        print(f"Running Vivado flow...")
        print(f"  Top module: {top_module}")
        print(f"  Part: {self.part}")
        print(f"  Clock period: {clock_period_ns} ns")
        print(f"  Output: {output_dir}")
        print(f"  Log: {log_file}")
        
        try:
            result = subprocess.run(
                cmd,
                shell=True,
                executable="/bin/bash",
                capture_output=True,
                text=True,
                timeout=1800  # 30 minute timeout
            )
            
            # Save log
            with open(log_file, 'w') as f:
                f.write(result.stdout)
                f.write("\n--- STDERR ---\n")
                f.write(result.stderr)
            
            # Parse reports
            timing_report = output_dir / "timing_summary.rpt"
            util_report = output_dir / "utilization.rpt"
            
            summary = {
                "status": "success" if result.returncode == 0 else "failed",
                "exit_code": result.returncode,
                "top_module": top_module,
                "part": self.part,
                "clock_period_ns": clock_period_ns,
                "log_file": str(log_file),
                "timestamp": datetime.now().isoformat()
            }
            
            if timing_report.exists():
                summary["timing"] = self.parse_timing_report(timing_report)
            
            if util_report.exists():
                summary["utilization"] = self.parse_utilization_report(util_report)
            
            return summary
            
        except subprocess.TimeoutExpired:
            return {
                "status": "timeout",
                "message": "Vivado execution timed out after 30 minutes"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def _generate_tcl_script(self, top_module, src_files, constraint_file, output_dir, clock_period_ns):
        """Generate Tcl script for non-project flow"""
        
        # Convert file paths to absolute
        src_files = [str(Path(f).absolute()) for f in src_files]
        constraint_file = str(Path(constraint_file).absolute())
        
        tcl = f"""# Vivado Non-Project Batch Flow
# Generated: {datetime.now().isoformat()}

# Set part
set part_name "{self.part}"

# Read design sources
"""
        for src in src_files:
            if src.endswith('.vhd') or src.endswith('.vhdl'):
                tcl += f'read_vhdl "{src}"\n'
            else:
                tcl += f'read_verilog "{src}"\n'
        
        tcl += f"""
# Read constraints
read_xdc "{constraint_file}"

# Synthesize
synth_design -top {top_module} -part $part_name

# Write checkpoint
write_checkpoint -force {output_dir}/post_synth.dcp

# Optimize
opt_design

# Place
place_design

# Physical optimization
phys_opt_design

# Route
route_design

# Write checkpoint
write_checkpoint -force {output_dir}/post_route.dcp

# Generate reports
report_timing_summary -file {output_dir}/timing_summary.rpt
report_utilization -file {output_dir}/utilization.rpt
report_drc -file {output_dir}/drc.rpt

# Check timing
set wns [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]
puts "WNS: $wns"

if {{$wns >= 0}} {{
    puts "TIMING MET"
}} else {{
    puts "TIMING VIOLATED"
}}

puts "Flow complete"
"""
        return tcl
    
    def parse_timing_report(self, report_path):
        """Parse timing summary report"""
        with open(report_path) as f:
            content = f.read()
        
        timing = {
            "wns": None,
            "tns": None,
            "whs": None,
            "ths": None,
            "clocks": []
        }
        
        # Extract WNS (Worst Negative Slack)
        wns_match = re.search(r'WNS\(ns\)\s+([-\d.]+)', content)
        if wns_match:
            timing["wns"] = float(wns_match.group(1))
        
        # Extract TNS (Total Negative Slack)
        tns_match = re.search(r'TNS\(ns\)\s+([-\d.]+)', content)
        if tns_match:
            timing["tns"] = float(tns_match.group(1))
        
        # Extract WHS (Worst Hold Slack)
        whs_match = re.search(r'WHS\(ns\)\s+([-\d.]+)', content)
        if whs_match:
            timing["whs"] = float(whs_match.group(1))
        
        # Extract THS (Total Hold Slack)
        ths_match = re.search(r'THS\(ns\)\s+([-\d.]+)', content)
        if ths_match:
            timing["ths"] = float(ths_match.group(1))
        
        # Extract clock information
        clock_pattern = re.compile(r'(\w+)\s+([-\d.]+)\s+([-\d.]+)\s+')
        for match in clock_pattern.finditer(content):
            clock_name = match.group(1)
            if clock_name not in ['WNS', 'TNS', 'WHS', 'THS']:
                timing["clocks"].append({
                    "name": clock_name
                })
        
        return timing
    
    def parse_utilization_report(self, report_path):
        """Parse utilization report"""
        with open(report_path) as f:
            content = f.read()
        
        util = {
            "lut": {"used": 0, "available": 0, "percent": 0},
            "ff": {"used": 0, "available": 0, "percent": 0},
            "bram": {"used": 0, "available": 0, "percent": 0},
            "dsp": {"used": 0, "available": 0, "percent": 0}
        }
        
        # Parse LUT
        lut_match = re.search(r'Slice LUTs\s+\|\s+(\d+)\s+\|\s+\d+\s+\|\s+(\d+)\s+\|\s+([\d.]+)', content)
        if lut_match:
            util["lut"]["used"] = int(lut_match.group(1))
            util["lut"]["available"] = int(lut_match.group(2))
            util["lut"]["percent"] = float(lut_match.group(3))
        
        # Parse FF (Flip-Flops)
        ff_match = re.search(r'Slice Registers\s+\|\s+(\d+)\s+\|\s+\d+\s+\|\s+(\d+)\s+\|\s+([\d.]+)', content)
        if ff_match:
            util["ff"]["used"] = int(ff_match.group(1))
            util["ff"]["available"] = int(ff_match.group(2))
            util["ff"]["percent"] = float(ff_match.group(3))
        
        # Parse BRAM
        bram_match = re.search(r'Block RAM Tile\s+\|\s+([\d.]+)\s+\|\s+\d+\s+\|\s+(\d+)\s+\|\s+([\d.]+)', content)
        if bram_match:
            util["bram"]["used"] = float(bram_match.group(1))
            util["bram"]["available"] = int(bram_match.group(2))
            util["bram"]["percent"] = float(bram_match.group(3))
        
        # Parse DSP
        dsp_match = re.search(r'DSPs\s+\|\s+(\d+)\s+\|\s+\d+\s+\|\s+(\d+)\s+\|\s+([\d.]+)', content)
        if dsp_match:
            util["dsp"]["used"] = int(dsp_match.group(1))
            util["dsp"]["available"] = int(dsp_match.group(2))
            util["dsp"]["percent"] = float(dsp_match.group(3))
        
        return util

def main():
    """CLI interface"""
    parser = argparse.ArgumentParser(description="Run Vivado batch flow")
    parser.add_argument("--top", required=True, help="Top module name")
    parser.add_argument("--sources", required=True, nargs="+", help="Source files")
    parser.add_argument("--xdc", required=True, help="Constraint file")
    parser.add_argument("--output", default="vivado/reports", help="Output directory")
    parser.add_argument("--clock-period", type=float, default=10.0, help="Clock period in ns")
    parser.add_argument("--config", help="Config file path")
    
    args = parser.parse_args()
    
    runner = VivadoRunner(args.config)
    result = runner.run_flow(
        args.top,
        args.sources,
        args.xdc,
        args.output,
        args.clock_period
    )
    
    print("\n" + "="*60)
    print("Vivado Flow Summary")
    print("="*60)
    print(json.dumps(result, indent=2))
    
    return 0 if result.get("status") == "success" else 1

if __name__ == "__main__":
    import sys
    sys.exit(main())






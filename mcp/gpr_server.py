#!/usr/bin/env python3
"""
MCP Server for FPGA/GPR Closed-Loop Development
Exposes tools for Vivado, ANTSDR, and RAG to LLM agents
"""

import sys
import json
import asyncio
from pathlib import Path
from typing import Any

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from mcp.server import Server, NotificationOptions
from mcp.server.models import InitializationOptions
import mcp.server.stdio
import mcp.types as types

# Import our tools
from tools.vivado_runner import VivadoRunner
from tools.rag_query import RAGQuery

try:
    from tools.antsdr_mcp import capture_and_analyze
    ANTSDR_AVAILABLE = True
except:
    ANTSDR_AVAILABLE = False

# Initialize server
server = Server("gpr-fpga-tools")

# Global tool instances
vivado_runner = None
rag_query = None

def initialize_tools():
    """Initialize tool instances"""
    global vivado_runner, rag_query
    
    project_root = Path(__file__).parent.parent
    
    try:
        vivado_runner = VivadoRunner()
        print("Vivado runner initialized", file=sys.stderr)
    except Exception as e:
        print(f"Warning: Vivado runner not available: {e}", file=sys.stderr)
    
    index_dir = project_root / "rag_index"
    if index_dir.exists():
        try:
            rag_query = RAGQuery(index_dir)
            print("RAG query initialized", file=sys.stderr)
        except Exception as e:
            print(f"Warning: RAG query not available: {e}", file=sys.stderr)
    else:
        print(f"Warning: RAG index not found at {index_dir}", file=sys.stderr)

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """List available tools"""
    tools = [
        types.Tool(
            name="run_vivado_flow",
            description="Run Vivado synthesis/implementation flow and get timing/utilization reports",
            inputSchema={
                "type": "object",
                "properties": {
                    "top_module": {
                        "type": "string",
                        "description": "Name of the top-level module"
                    },
                    "source_files": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of HDL source file paths"
                    },
                    "constraint_file": {
                        "type": "string",
                        "description": "XDC constraint file path"
                    },
                    "clock_period_ns": {
                        "type": "number",
                        "description": "Target clock period in nanoseconds",
                        "default": 10.0
                    },
                    "output_dir": {
                        "type": "string",
                        "description": "Output directory for reports",
                        "default": "vivado/reports"
                    }
                },
                "required": ["top_module", "source_files", "constraint_file"]
            }
        ),
        types.Tool(
            name="get_timing_details",
            description="Get detailed timing analysis from a Vivado timing report",
            inputSchema={
                "type": "object",
                "properties": {
                    "report_path": {
                        "type": "string",
                        "description": "Path to timing report file"
                    },
                    "num_lines": {
                        "type": "integer",
                        "description": "Number of lines to return",
                        "default": 50
                    }
                },
                "required": ["report_path"]
            }
        ),
        types.Tool(
            name="search_gpr_rag",
            description="Search the FPGA/GPR knowledge base for relevant code, docs, and reports",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query"
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "Number of results to return",
                        "default": 5
                    },
                    "filter_type": {
                        "type": "string",
                        "enum": ["hdl", "report", "documentation"],
                        "description": "Filter results by type"
                    }
                },
                "required": ["query"]
            }
        )
    ]
    
    if ANTSDR_AVAILABLE:
        tools.append(
            types.Tool(
                name="capture_gpr_ascan",
                description="Capture IQ samples from ANTSDR E316 and return signal statistics",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "ip": {
                            "type": "string",
                            "description": "ANTSDR IP address",
                            "default": "192.168.1.10"
                        },
                        "freq_mhz": {
                            "type": "number",
                            "description": "Center frequency in MHz",
                            "default": 100.0
                        },
                        "sample_rate_msps": {
                            "type": "number",
                            "description": "Sample rate in Msps",
                            "default": 10.0
                        },
                        "num_samples": {
                            "type": "integer",
                            "description": "Number of samples to capture",
                            "default": 4096
                        }
                    }
                }
            )
        )
    
    return tools

@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    """Handle tool calls"""
    
    if arguments is None:
        arguments = {}
    
    try:
        if name == "run_vivado_flow":
            if vivado_runner is None:
                return [types.TextContent(
                    type="text",
                    text="ERROR: Vivado runner not initialized. Check Vivado installation."
                )]
            
            result = vivado_runner.run_flow(
                top_module=arguments["top_module"],
                src_files=arguments["source_files"],
                constraint_file=arguments["constraint_file"],
                output_dir=arguments.get("output_dir", "vivado/reports"),
                clock_period_ns=arguments.get("clock_period_ns", 10.0)
            )
            
            return [types.TextContent(
                type="text",
                text=json.dumps(result, indent=2)
            )]
        
        elif name == "get_timing_details":
            report_path = Path(arguments["report_path"])
            num_lines = arguments.get("num_lines", 50)
            
            if not report_path.exists():
                return [types.TextContent(
                    type="text",
                    text=f"ERROR: Report not found at {report_path}"
                )]
            
            with open(report_path) as f:
                lines = f.readlines()[:num_lines]
            
            return [types.TextContent(
                type="text",
                text=''.join(lines)
            )]
        
        elif name == "search_gpr_rag":
            if rag_query is None:
                return [types.TextContent(
                    type="text",
                    text="ERROR: RAG not initialized. Build index with: python tools/rag_indexer.py"
                )]
            
            results = rag_query.query(
                query_text=arguments["query"],
                top_k=arguments.get("top_k", 5),
                filter_type=arguments.get("filter_type")
            )
            
            formatted = rag_query.format_results(results, verbose=True)
            
            return [types.TextContent(
                type="text",
                text=formatted
            )]
        
        elif name == "capture_gpr_ascan":
            if not ANTSDR_AVAILABLE:
                return [types.TextContent(
                    type="text",
                    text="ERROR: ANTSDR tools not available. Install pylibiio."
                )]
            
            result = capture_and_analyze(
                ip=arguments.get("ip", "192.168.1.10"),
                freq_mhz=arguments.get("freq_mhz", 100.0),
                sample_rate_msps=arguments.get("sample_rate_msps", 10.0),
                num_samples=arguments.get("num_samples", 4096)
            )
            
            return [types.TextContent(
                type="text",
                text=json.dumps(result, indent=2)
            )]
        
        else:
            return [types.TextContent(
                type="text",
                text=f"ERROR: Unknown tool: {name}"
            )]
    
    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"ERROR: {str(e)}"
        )]

async def main():
    """Run MCP server"""
    # Initialize tools
    initialize_tools()
    
    # Run server
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="gpr-fpga-tools",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

if __name__ == "__main__":
    asyncio.run(main())






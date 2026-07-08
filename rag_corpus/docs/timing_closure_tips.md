# Timing Closure Tips for Xilinx Zynq-7020

## Overview
The Zynq-7020 is a mid-range FPGA with moderate resources. Achieving timing closure requires careful design practices.

## Common Issues and Solutions

### Negative Slack (WNS < 0)

#### Issue: Long combinational paths
**Solution**: Add pipeline stages
- Break long combinational logic chains
- Insert registers every 3-4 logic levels
- Target: Keep logic depth under 5-6 LUTs per path

Example:
```verilog
// Before: Long combinational path
assign result = (((a + b) * c) - d) >> 2;

// After: Pipelined
always @(posedge clk) begin
    stage1 <= a + b;
    stage2 <= stage1 * c;
    stage3 <= stage2 - d;
    result <= stage3 >> 2;
end
```

#### Issue: High fanout nets
**Solution**: Replicate registers
- Use DONT_TOUCH to prevent optimization
- Manually replicate high-fanout signals
- Use clock enable instead of gated clocks

#### Issue: Cross-clock domain paths
**Solution**: Proper CDC constraints
- Use set_false_path for asynchronous paths
- Use set_max_delay for synchronizers
- Always use 2-FF synchronizers

### High LUT Utilization (> 80%)

#### Issue: Complex arithmetic operations
**Solution**: Use DSP blocks
- Zynq-7020 has 220 DSP48E1 slices
- Each DSP can do 25x18 multiply-accumulate
- Use (* use_dsp = "yes" *) attribute

```verilog
(* use_dsp = "yes" *)
wire signed [47:0] product = a * b;
```

#### Issue: Large lookup tables
**Solution**: Use BRAM
- Zynq-7020 has 140 BRAMs (36Kb each)
- Convert LUT-based ROMs to BRAM
- Use distributed RAM for small tables

#### Issue: Inefficient FSMs
**Solution**: Optimize state encoding
- Use one-hot encoding for speed
- Use binary encoding for area
- Register all FSM outputs

## Target Specifications for Zynq-7020

### Resources
- LUTs: 53,200
- Flip-Flops: 106,400  
- BRAM: 140 (36Kb blocks)
- DSP: 220 slices
- Max I/O: 200

### Timing Targets
- Typical max frequency: 200-250 MHz for simple designs
- Conservative target: 100 MHz
- With pipelining: Up to 350 MHz possible

### Design Guidelines
- Keep LUT utilization < 80%
- Keep FF utilization < 70%
- Use BRAM and DSP whenever possible
- Pipeline for frequencies > 150 MHz
- Use proper timing constraints

## Vivado-Specific Tips

### Synthesis Directives
```tcl
# Aggressive retiming
set_property STEPS.SYNTH_DESIGN.ARGS.RETIMING true [get_runs synth_1]

# Force DSP usage
set_property STEPS.SYNTH_DESIGN.ARGS.DIRECTIVE AreaOptimized_high [get_runs synth_1]

# Keep hierarchy for debug
set_property STEPS.SYNTH_DESIGN.ARGS.FLATTEN_HIERARCHY none [get_runs synth_1]
```

### Implementation Strategies
- For timing: Performance_ExplorePostRoutePhysOpt
- For area: Area_Explore
- For power: Power_DefaultOpt

### Physical Optimization
```tcl
# Enable phys opt
set_property STEPS.PHYS_OPT_DESIGN.IS_ENABLED true [get_runs impl_1]

# Aggressive post-route optimization
set_property STEPS.POST_ROUTE_PHYS_OPT_DESIGN.IS_ENABLED true [get_runs impl_1]
```

## Debugging Negative Slack

1. Open timing report
2. Find critical path (worst slack)
3. Identify bottleneck:
   - Logic delay: Add pipeline stage
   - Net delay: Improve placement
   - Clock uncertainty: Check clock constraints

4. Iteratively fix worst paths first
5. Re-run implementation after each fix

## References
- UG949: Vivado Design Suite User Guide
- UG906: Vivado Design Analysis and Closure
- DS190: Zynq-7000 Data Sheet






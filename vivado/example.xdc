# Example XDC constraints for Zynq-7020 (ANTSDR E316)

# Clock constraint (100 MHz default)
create_clock -period 10.000 -name clk [get_ports clk]

# Input delay constraints
set_input_delay -clock clk -min 0.0 [get_ports rst_n]
set_input_delay -clock clk -max 2.0 [get_ports rst_n]

# Output delay constraints
set_output_delay -clock clk -min -0.5 [get_ports count[*]]
set_output_delay -clock clk -max 1.0 [get_ports count[*]]
set_output_delay -clock clk -min -0.5 [get_ports count_overflow]
set_output_delay -clock clk -max 1.0 [get_ports count_overflow]

# Don't optimize away the counter output
set_property DONT_TOUCH true [get_nets count*]
set_property DONT_TOUCH true [get_nets count_overflow]






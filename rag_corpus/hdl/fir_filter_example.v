// Example: Pipelined FIR Filter for Zynq-7020
// Demonstrates good HDL practices for timing closure

module fir_filter_8tap #(
    parameter DATA_WIDTH = 16,
    parameter COEF_WIDTH = 16
) (
    input wire clk,
    input wire rst_n,
    input wire signed [DATA_WIDTH-1:0] data_in,
    input wire data_valid,
    output reg signed [DATA_WIDTH+COEF_WIDTH-1:0] data_out,
    output reg data_out_valid
);

    // FIR coefficients (example low-pass filter)
    localparam signed [COEF_WIDTH-1:0] COEF_0 = 16'h0100;
    localparam signed [COEF_WIDTH-1:0] COEF_1 = 16'h0200;
    localparam signed [COEF_WIDTH-1:0] COEF_2 = 16'h0400;
    localparam signed [COEF_WIDTH-1:0] COEF_3 = 16'h0800;
    localparam signed [COEF_WIDTH-1:0] COEF_4 = 16'h0800;
    localparam signed [COEF_WIDTH-1:0] COEF_5 = 16'h0400;
    localparam signed [COEF_WIDTH-1:0] COEF_6 = 16'h0200;
    localparam signed [COEF_WIDTH-1:0] COEF_7 = 16'h0100;
    
    // Shift register for input samples
    reg signed [DATA_WIDTH-1:0] shift_reg [0:7];
    
    // Pipeline stage 1: Multiplication
    (* use_dsp = "yes" *)
    reg signed [DATA_WIDTH+COEF_WIDTH-1:0] mult_stage [0:7];
    reg mult_valid;
    
    // Pipeline stage 2: First level of additions
    reg signed [DATA_WIDTH+COEF_WIDTH:0] add1_stage [0:3];
    reg add1_valid;
    
    // Pipeline stage 3: Second level of additions
    reg signed [DATA_WIDTH+COEF_WIDTH+1:0] add2_stage [0:1];
    reg add2_valid;
    
    // Pipeline stage 4: Final addition
    reg signed [DATA_WIDTH+COEF_WIDTH+2:0] add3_stage;
    reg add3_valid;
    
    integer i;
    
    // Stage 0: Input shift register
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 8; i = i + 1)
                shift_reg[i] <= 0;
        end else if (data_valid) begin
            shift_reg[0] <= data_in;
            for (i = 1; i < 8; i = i + 1)
                shift_reg[i] <= shift_reg[i-1];
        end
    end
    
    // Stage 1: Parallel multiplication (uses DSP blocks)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            mult_stage[0] <= 0;
            mult_stage[1] <= 0;
            mult_stage[2] <= 0;
            mult_stage[3] <= 0;
            mult_stage[4] <= 0;
            mult_stage[5] <= 0;
            mult_stage[6] <= 0;
            mult_stage[7] <= 0;
            mult_valid <= 0;
        end else begin
            mult_stage[0] <= shift_reg[0] * COEF_0;
            mult_stage[1] <= shift_reg[1] * COEF_1;
            mult_stage[2] <= shift_reg[2] * COEF_2;
            mult_stage[3] <= shift_reg[3] * COEF_3;
            mult_stage[4] <= shift_reg[4] * COEF_4;
            mult_stage[5] <= shift_reg[5] * COEF_5;
            mult_stage[6] <= shift_reg[6] * COEF_6;
            mult_stage[7] <= shift_reg[7] * COEF_7;
            mult_valid <= data_valid;
        end
    end
    
    // Stage 2: First level of adder tree (4 adders)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            add1_stage[0] <= 0;
            add1_stage[1] <= 0;
            add1_stage[2] <= 0;
            add1_stage[3] <= 0;
            add1_valid <= 0;
        end else begin
            add1_stage[0] <= mult_stage[0] + mult_stage[1];
            add1_stage[1] <= mult_stage[2] + mult_stage[3];
            add1_stage[2] <= mult_stage[4] + mult_stage[5];
            add1_stage[3] <= mult_stage[6] + mult_stage[7];
            add1_valid <= mult_valid;
        end
    end
    
    // Stage 3: Second level of adder tree (2 adders)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            add2_stage[0] <= 0;
            add2_stage[1] <= 0;
            add2_valid <= 0;
        end else begin
            add2_stage[0] <= add1_stage[0] + add1_stage[1];
            add2_stage[1] <= add1_stage[2] + add1_stage[3];
            add2_valid <= add1_valid;
        end
    end
    
    // Stage 4: Final adder
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            add3_stage <= 0;
            add3_valid <= 0;
        end else begin
            add3_stage <= add2_stage[0] + add2_stage[1];
            add3_valid <= add2_valid;
        end
    end
    
    // Output (truncate/round as needed)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_out <= 0;
            data_out_valid <= 0;
        end else begin
            data_out <= add3_stage[DATA_WIDTH+COEF_WIDTH+2:3];  // Simple truncation
            data_out_valid <= add3_valid;
        end
    end

endmodule

// Design Notes:
// 1. Uses DSP blocks for multipliers (efficient resource usage)
// 2. Fully pipelined adder tree (5 stages total)
// 3. Can run at 200+ MHz on Zynq-7020
// 4. Resources: 8 DSPs, minimal LUTs
// 5. Latency: 5 clock cycles






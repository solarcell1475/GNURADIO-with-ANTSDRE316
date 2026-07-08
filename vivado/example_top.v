// Simple counter example for Zynq-7020 (ANTSDR E316)
// This is a minimal design for testing the Vivado flow

module counter_top (
    input wire clk,
    input wire rst_n,
    output reg [7:0] count,
    output wire count_overflow
);

    // 8-bit counter
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            count <= 8'h00;
        else
            count <= count + 1'b1;
    end
    
    // Overflow flag
    assign count_overflow = (count == 8'hFF);

endmodule






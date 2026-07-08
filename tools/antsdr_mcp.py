#!/usr/bin/env python3
"""
ANTSDR E316 MCP Tool
Captures IQ samples and provides basic signal analysis
"""

import argparse
import json
import numpy as np
from pathlib import Path
import yaml

try:
    import iio
    LIBIIO_AVAILABLE = True
except ImportError:
    LIBIIO_AVAILABLE = False
    print("Warning: pylibiio not available. Install with: pip install pylibiio")

class ANTSDRCapture:
    """ANTSDR E316 IQ capture and analysis"""
    
    def __init__(self, ip_address=None, config_path=None):
        """Initialize ANTSDR connection"""
        if not LIBIIO_AVAILABLE:
            raise ImportError("pylibiio is not installed")
        
        # Load config
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config" / "fpga_ai_config.yaml"
        
        if config_path.exists():
            with open(config_path) as f:
                config = yaml.safe_load(f)
                antsdr_config = config.get('antsdr', {})
        else:
            antsdr_config = {}
        
        self.ip = ip_address or antsdr_config.get('ip', '192.168.1.10')
        self.context = None
        self.phy = None
        self.rx = None
        
    def connect(self):
        """Connect to ANTSDR device"""
        try:
            self.context = iio.Context(f"ip:{self.ip}")
            self.phy = self.context.find_device("ad9361-phy")
            self.rx = self.context.find_device("cf-ad9361-lpc")
            
            if not self.phy or not self.rx:
                raise RuntimeError("Could not find AD9361 devices")
            
            return True
        except Exception as e:
            raise ConnectionError(f"Failed to connect to ANTSDR at {self.ip}: {e}")
    
    def configure(self, freq_hz, sample_rate, bandwidth, gain_db=30):
        """Configure RX chain"""
        if not self.phy:
            raise RuntimeError("Not connected. Call connect() first.")
        
        # Configure RX channels
        try:
            # RX LO frequency
            rx_lo = self.phy.find_channel("altvoltage0", True)
            rx_lo.attrs["frequency"].value = str(int(freq_hz))
            
            # Sample rate
            self.phy.find_channel("voltage0").attrs["sampling_frequency"].value = str(int(sample_rate))
            
            # Bandwidth
            self.phy.find_channel("voltage0").attrs["rf_bandwidth"].value = str(int(bandwidth))
            
            # Gain control
            self.phy.find_channel("voltage0").attrs["gain_control_mode"].value = "manual"
            self.phy.find_channel("voltage0").attrs["hardwaregain"].value = str(gain_db)
            
            print(f"Configured: Freq={freq_hz/1e6:.2f} MHz, SR={sample_rate/1e6:.2f} Msps, BW={bandwidth/1e6:.2f} MHz, Gain={gain_db} dB")
            
        except Exception as e:
            raise RuntimeError(f"Configuration failed: {e}")
    
    def capture(self, num_samples=4096):
        """Capture IQ samples"""
        if not self.rx:
            raise RuntimeError("Not connected. Call connect() first.")
        
        try:
            # Enable channels
            ch_i = self.rx.find_channel("voltage0")
            ch_q = self.rx.find_channel("voltage1")
            ch_i.enabled = True
            ch_q.enabled = True
            
            # Create buffer
            buffer = iio.Buffer(self.rx, num_samples, False)
            
            # Refill buffer
            buffer.refill()
            
            # Read data
            data_i = np.array(buffer.read(ch_i), dtype=np.int16)
            data_q = np.array(buffer.read(ch_q), dtype=np.int16)
            
            # Combine into complex samples
            iq_data = data_i.astype(np.float32) + 1j * data_q.astype(np.float32)
            
            return iq_data
            
        except Exception as e:
            raise RuntimeError(f"Capture failed: {e}")
    
    def analyze(self, iq_data):
        """Analyze IQ samples and return statistics"""
        
        # Magnitude
        magnitude = np.abs(iq_data)
        
        # Power (in dB)
        power_linear = np.mean(magnitude ** 2)
        power_db = 10 * np.log10(power_linear + 1e-12)
        
        # Peak
        peak = np.max(magnitude)
        peak_db = 20 * np.log10(peak + 1e-12)
        
        # Mean and std
        mean_mag = np.mean(magnitude)
        std_mag = np.std(magnitude)
        
        # Basic threshold detection
        threshold = mean_mag + 3 * std_mag
        signal_detected = peak > threshold
        
        stats = {
            "num_samples": len(iq_data),
            "power_db": float(power_db),
            "peak_magnitude": float(peak),
            "peak_db": float(peak_db),
            "mean_magnitude": float(mean_mag),
            "std_magnitude": float(std_mag),
            "signal_detected": bool(signal_detected),
            "threshold": float(threshold)
        }
        
        return stats
    
    def disconnect(self):
        """Clean up connection"""
        self.context = None
        self.phy = None
        self.rx = None

def capture_and_analyze(ip, freq_mhz, sample_rate_msps, num_samples):
    """Convenience function to capture and analyze in one call"""
    
    freq_hz = int(freq_mhz * 1e6)
    sample_rate = int(sample_rate_msps * 1e6)
    bandwidth = sample_rate  # Use sample rate as bandwidth
    
    try:
        sdr = ANTSDRCapture(ip_address=ip)
        sdr.connect()
        sdr.configure(freq_hz, sample_rate, bandwidth)
        iq_data = sdr.capture(num_samples)
        stats = sdr.analyze(iq_data)
        sdr.disconnect()
        
        stats["config"] = {
            "ip": ip,
            "freq_mhz": freq_mhz,
            "sample_rate_msps": sample_rate_msps,
            "num_samples": num_samples
        }
        
        return {"status": "success", "data": stats}
        
    except Exception as e:
        return {"status": "error", "message": str(e)}

def main():
    """CLI interface"""
    parser = argparse.ArgumentParser(description="ANTSDR E316 IQ Capture")
    parser.add_argument("--ip", default="192.168.1.10", help="ANTSDR IP address")
    parser.add_argument("--freq-mhz", type=float, default=100, help="Center frequency in MHz")
    parser.add_argument("--rate", type=float, default=10, help="Sample rate in Msps")
    parser.add_argument("--samples", type=int, default=4096, help="Number of samples")
    parser.add_argument("--output", help="Save IQ data to file (npy format)")
    
    args = parser.parse_args()
    
    if not LIBIIO_AVAILABLE:
        print("ERROR: pylibiio not installed. Run: pip install pylibiio")
        return 1
    
    print(f"Capturing from ANTSDR at {args.ip}...")
    result = capture_and_analyze(args.ip, args.freq_mhz, args.rate, args.samples)
    
    print("\n" + "="*60)
    print("ANTSDR Capture Summary")
    print("="*60)
    print(json.dumps(result, indent=2))
    
    if result["status"] == "success" and args.output:
        # Would save IQ data here if --output specified
        print(f"\nNote: IQ data saving to {args.output} not implemented yet")
    
    return 0 if result["status"] == "success" else 1

if __name__ == "__main__":
    import sys
    sys.exit(main())






# ANTSDR E316 Connection Troubleshooting

**Status**: Cannot reach ANTSDR at 192.168.1.10  
**Date**: December 5, 2025

---

## Current Network Configuration

- **Your PC Ethernet**: enxe04e7a1b6dd8 → 192.168.1.100/24 ✅
- **Your PC WiFi**: wlp5s0f0 → 192.168.1.137/24
- **ANTSDR Expected**: 192.168.1.10
- **Connection Status**: ❌ NOT REACHABLE

---

## Troubleshooting Steps

### 1️⃣ Check Physical Connection

**Verify:**
- [ ] Ethernet cable is fully plugged into ANTSDR
- [ ] Ethernet cable is fully plugged into your laptop (enxe04e7a1b6dd8)
- [ ] ANTSDR power LED is on (solid red/green)
- [ ] ANTSDR has been powered on for at least 60 seconds

**Try:**
```bash
# Check if link is detected
ip link show enxe04e7a1b6dd8

# Should show "state UP"
# If "state DOWN", cable is not connected properly
```

---

### 2️⃣ ANTSDR Boot Time

The ANTSDR E316 needs **30-60 seconds** to fully boot after power-on.

**Wait and retry:**
```bash
# Wait 60 seconds after power-on, then:
ping -c 5 192.168.1.10
```

---

### 3️⃣ Verify ANTSDR IP Configuration

The ANTSDR E316 has **two possible network modes**:

#### Mode A: Static IP (Default)
- ANTSDR IP: `192.168.1.10`
- Your PC needs: `192.168.1.x` (x ≠ 10)
- Already configured ✅

#### Mode B: DHCP Client
- ANTSDR requests IP from router
- Check your router's DHCP leases
- Look for device named "pluto" or MAC starting with "00:05:f7"

**To scan for ANTSDR:**
```bash
# Scan subnet for devices
for i in {1..254}; do 
    ping -c 1 -W 1 192.168.1.$i >/dev/null 2>&1 && \
    echo "192.168.1.$i is alive"
done

# Or use nmap if installed:
sudo apt install nmap
nmap -sn 192.168.1.0/24
```

---

### 4️⃣ Check Network Manager Conflicts

Network Manager might be interfering with the Ethernet interface.

**Option A: Disable Network Manager for this interface**
```bash
# Create config file
sudo nano /etc/NetworkManager/conf.d/99-antsdr.conf

# Add these lines:
[keyfile]
unmanaged-devices=interface-name:enxe04e7a1b6dd8

# Restart Network Manager
sudo systemctl restart NetworkManager

# Re-assign IP
sudo ip addr add 192.168.1.100/24 dev enxe04e7a1b6dd8
sudo ip link set enxe04e7a1b6dd8 up
```

**Option B: Configure via Network Manager**
```bash
# Set static IP through nmcli
sudo nmcli connection add type ethernet \
    ifname enxe04e7a1b6dd8 \
    con-name antsdr-connection \
    ip4 192.168.1.100/24

sudo nmcli connection up antsdr-connection
```

---

### 5️⃣ Try Different IP Addresses

The ANTSDR might be configured for a different IP.

**Common ANTSDR IPs:**
```bash
ping -c 2 192.168.1.10    # Default
ping -c 2 192.168.2.1     # Alternative config
ping -c 2 192.168.3.1     # Alternative config
ping -c 2 10.0.0.1        # Some versions
```

---

### 6️⃣ Use USB Connection Instead

The ANTSDR E316 can also connect via USB.

**Check USB connection:**
```bash
lsusb | grep -i "analog"
```

If you see a device, you can access via USB:
```bash
iio_info -u usb:

# Or in Python:
python3 << EOF
import iio
ctx = iio.Context("usb:")
print(ctx.name)
EOF
```

---

### 7️⃣ Check for Firewall Issues

```bash
# Temporarily disable firewall
sudo ufw status
sudo ufw disable  # Temporary test

# Re-test connection
ping 192.168.1.10

# Re-enable after test
sudo ufw enable
```

---

### 8️⃣ ANTSDR Factory Reset (Last Resort)

If nothing works, the ANTSDR might need a factory reset.

**Via serial console:**
1. Connect via UART (115200 baud)
2. Login (root/analog)
3. Run: `fw_setenv ipaddr 192.168.1.10`
4. Run: `reboot`

---

## Current Configuration Summary

```bash
# Your Ethernet interface
ip addr show enxe04e7a1b6dd8
# Should show: inet 192.168.1.100/24

# Test ping
ping -c 3 192.168.1.10

# Test with libiio
iio_info -u ip:192.168.1.10

# Scan for any IIO devices
iio_info -s
```

---

## Alternative: Direct Ethernet Connection

If your network is complex, try **direct connection**:

1. Disconnect ANTSDR from any network switch/router
2. Connect ANTSDR directly to your laptop via Ethernet
3. Configure laptop Ethernet to `192.168.1.100/24`
4. Power cycle ANTSDR
5. Wait 60 seconds
6. Try: `ping 192.168.1.10`

---

## Quick Test Script

Save and run this script:

```bash
#!/bin/bash
# antsdr_test.sh

echo "=== ANTSDR Connection Test ==="
echo ""

echo "1. Checking Ethernet interface..."
ip addr show enxe04e7a1b6dd8 | grep inet

echo ""
echo "2. Checking link status..."
ip link show enxe04e7a1b6dd8 | grep state

echo ""
echo "3. Testing common IPs..."
for ip in 192.168.1.10 192.168.2.1 192.168.3.1; do
    echo -n "  Trying $ip... "
    if ping -c 1 -W 2 $ip >/dev/null 2>&1; then
        echo "✓ FOUND!"
        echo ""
        echo "4. Testing libiio..."
        iio_info -u ip:$ip 2>&1 | head -10
        exit 0
    else
        echo "✗"
    fi
done

echo ""
echo "5. Checking USB connection..."
lsusb | grep -i "analog\|9361" || echo "  No USB device found"

echo ""
echo "6. Scanning for IIO devices..."
iio_info -s 2>&1 | head -10

echo ""
echo "❌ ANTSDR not found. Check:"
echo "  - Power cable"
echo "  - Ethernet cable"
echo "  - Wait 60+ seconds after power-on"
```

---

## Expected Successful Output

When working correctly, you should see:

```bash
$ ping -c 3 192.168.1.10
PING 192.168.1.10 (192.168.1.10) 56(84) bytes of data.
64 bytes from 192.168.1.10: icmp_seq=1 ttl=64 time=0.5 ms
64 bytes from 192.168.1.10: icmp_seq=2 ttl=64 time=0.4 ms
64 bytes from 192.168.1.10: icmp_seq=3 ttl=64 time=0.4 ms

$ iio_info -u ip:192.168.1.10
Library version: 0.23 (git tag: v0.23)
Compiled with backends: local xml ip usb
IIO context created with network backend.
Backend version: 0.21 (git tag: v0.21)
Backend description string: 192.168.1.10 Linux pluto 5.10.0...
IIO context has 8 attributes:
...
```

---

## Get Help

If still not working:

1. Check power LED on ANTSDR - should be solid
2. Try different Ethernet cable
3. Try USB connection instead
4. Check ANTSDR documentation for your specific model
5. Contact MicroPhase/ANTSDR support

---

## Quick Commands Reference

```bash
# Check interface
ip addr show enxe04e7a1b6dd8

# Set IP (if lost)
sudo ip addr add 192.168.1.100/24 dev enxe04e7a1b6dd8
sudo ip link set enxe04e7a1b6dd8 up

# Test connection
ping 192.168.1.10

# Test libiio
iio_info -u ip:192.168.1.10

# Scan for devices
iio_info -s

# Use with Python
source ~/fpga_ai_env/bin/activate
python3 tools/antsdr_mcp.py --ip 192.168.1.10
```

---

**Note**: Once connected, update `config/fpga_ai_config.yaml` with the correct IP address if different from 192.168.1.10.


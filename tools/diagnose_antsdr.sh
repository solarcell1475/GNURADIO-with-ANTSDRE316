#!/bin/bash
# ANTSDR E316 Connection Diagnostic Tool

echo "=========================================="
echo "ANTSDR E316 Connection Diagnostic"
echo "=========================================="
echo ""

# Check Ethernet interface
ETH_IF="enxe04e7a1b6dd8"
echo "[1] Checking Ethernet interface: $ETH_IF"
if ip link show $ETH_IF >/dev/null 2>&1; then
    LINK_STATE=$(ip link show $ETH_IF | grep -o "state [A-Z]*" | awk '{print $2}')
    echo "    Status: $LINK_STATE"
    
    if ip link show $ETH_IF | grep -q "LOWER_UP"; then
        echo "    ✅ Physical link detected"
    else
        echo "    ❌ No physical link - check cable!"
    fi
    
    IP=$(ip addr show $ETH_IF | grep "inet " | awk '{print $2}')
    if [ -n "$IP" ]; then
        echo "    IP Address: $IP"
    else
        echo "    ⚠️  No IP address assigned"
        echo "    Assigning 192.168.1.100..."
        sudo ip addr add 192.168.1.100/24 dev $ETH_IF 2>/dev/null
    fi
else
    echo "    ❌ Interface not found!"
fi

echo ""
echo "[2] Testing ANTSDR connectivity..."

# Try default IP
DEFAULT_IP="192.168.1.10"
echo "    Testing $DEFAULT_IP..."
if ping -c 2 -W 1 $DEFAULT_IP >/dev/null 2>&1; then
    echo "    ✅ $DEFAULT_IP is reachable!"
    
    # Try libiio connection
    echo ""
    echo "[3] Testing libiio connection..."
    if iio_info -u ip:$DEFAULT_IP >/dev/null 2>&1; then
        echo "    ✅ libiio connection successful!"
        echo ""
        echo "Device Information:"
        iio_info -u ip:$DEFAULT_IP | head -20
    else
        echo "    ⚠️  Ping works but libiio connection failed"
    fi
else
    echo "    ❌ Cannot reach $DEFAULT_IP"
    
    # Try alternative IPs
    echo ""
    echo "[3] Scanning for ANTSDR on common IPs..."
    for ip in 192.168.1.{1..20}; do
        if ping -c 1 -W 0.5 $ip >/dev/null 2>&1; then
            echo "    Found device at: $ip"
            # Try libiio
            if iio_info -u ip:$ip >/dev/null 2>&1; then
                echo "    ✅ ANTSDR found at $ip!"
                echo ""
                echo "Device Information:"
                iio_info -u ip:$ip | head -20
                exit 0
            fi
        fi
    done
    echo "    No ANTSDR found on scanned IPs"
fi

echo ""
echo "[4] Troubleshooting tips:"
echo "    1. Ensure ANTSDR is powered on (LEDs should be on)"
echo "    2. Wait 30-60 seconds after power-on for boot"
echo "    3. Check Ethernet cable is connected"
echo "    4. Verify ANTSDR IP (default: 192.168.1.10)"
echo "    5. Try: iio_info -u ip:192.168.1.10"
echo ""
echo "=========================================="





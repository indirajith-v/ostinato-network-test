# 5G Network Stress Testing with Ostinato

Traffic generation workspace for measuring 5G network performance using
[Ostinato](https://ostinato.org) and Raspberry Pi hardware.

The **Device Under Test is the 5G network itself** — Raspberry Pis running Ostinato's
`drone` agent inject traffic through Quectel 5G modems; a server (or additional Pi) on
the far side receives it. Throughput, packet loss, and latency of the 5G network are
what is being measured.

---

## Hardware

| Setup | Purpose | Devices |
|-------|---------|---------|
| **2-Pi loopback** | Verify scripts and drone work end-to-end | Controller Pi + Drone Pi |
| **6-Pi full test** | Stress-test the live 5G network | Controller Pi + 5× Drone Pi + Receiver |

Each drone Pi connects to a **Quectel 5G modem** via USB, which appears as interface `usb0`.
All Pis share a management Ethernet LAN (`192.168.10.0/24`) for Ostinato RPC control.
Test traffic travels exclusively over the 5G modems — never over the management LAN.

See `hardware-setup.md` for full topology diagrams, IP tables, and modem setup steps.

---

## Quick Start

### 1. Install `python-ostinato` (Controller Pi only)

`python-ostinato` is **proprietary** and not available on PyPI.
Install from the local source distribution included in this repository:

```bash
source nwo/bin/activate
pip install python-ostinato-solo-1.3.0.post1/python-ostinato-1.3.0.post1/
```

### 2. Fill in `network_config.py`

This is the **single source of truth** for all IP addresses and ports.
Edit it before running any test:

```python
# UE-side IPs — ssh to each drone Pi and run: ip addr show usb0
DRONE_UE_IPS = [
    0xC0A8640B,  # Drone Pi 1
    ...
]

# Receiver IP on the 5G data network
RECEIVER_IP = 0xC0A86401

# Ports (defaults are usually fine)
SRC_PORT_BASE  = 1024
SRC_PORT_COUNT = 1024
DST_PORT       = 5000
```

### 3. Start `drone` on each Drone Pi

```bash
# Configure drone to use the 5G modem interface only
cat > ~/.config/Ostinato/drone.ini << 'EOF'
[PortList]
Include=usb0
Exclude=eth0, lo, wlan0
EOF

sudo dhclient usb0   # get UE IP from 5G core → enter in network_config.py
drone &
```

### 4. Run the stress test (Controller Pi)

```bash
source nwo/bin/activate
# Edit DRONE_INDEX at the top of stress_test.py to target a specific drone (0–4)
python3 stress_test.py
```

The script connects to the selected drone, creates streams with varying source IPs
and ports, starts continuous transmit, and prints live stats every 5 seconds:

```
Stress test running:
  Drone        : 192.168.10.11  (index 0)
  Streams      : 10
  Rate/stream  : 50,000 pps
  Total target : 500,000 pps
  Source IPs   : 2,560  (256 per stream)
  Source ports : 1,024 per stream  (base 1024, dst 5000)
  Unique flows : 2,621,440

  Tx:       500,312 pkts |    36,022,464 bytes | Rate:    100,062 pps | Rx:       498,840 pkts
```

Press `Ctrl+C` to stop. Final stats are printed and streams are cleaned up automatically.

---

## How Traffic Diversity Works

Each stream varies two fields independently to maximise unique 5-tuples:

| Field | Mechanism | Config |
|-------|-----------|--------|
| Source IP | `Ip4` extension (`e_im_inc_host`) | `SRC_IP_BASE`, `SRC_IP_COUNT` in `stress_test.py` |
| Source port | `VariableField` (`kCounter16`, offset 34) | `SRC_PORT_BASE`, `SRC_PORT_COUNT` in `network_config.py` |
| Destination IP | Fixed | `RECEIVER_IP` in `network_config.py` |
| Destination port | Fixed | `DST_PORT` in `network_config.py` |

Port offset 34 = Ethernet (14 bytes) + IPv4 (20 bytes) = start of UDP/TCP header.
The same offset applies to both UDP and TCP — neither protocol has built-in
mode/count fields, so `VariableField` is required for both.

---

## Files

| File | Description |
|------|-------------|
| `network_config.py` | **Edit this first** — all IPs and ports in one place |
| `stress_test.py` | Main stress test script — set `DRONE_INDEX` and run |
| `hardware-setup.md` | Physical topology, IP tables, modem and drone setup |
| `QUICKSTART.md` | Step-by-step instructions for loopback and full 5G tests |
| `pcap-stress-testing-guide.md` | PCAP import, traffic scaling, multi-drone usage |
| `capture_20260218_134311.pcap` | Packet capture from a previous test session |
| `OstinatoApiGuide-1.3.0.pdf` | Ostinato Python API reference (v1.3.0) |
| `OstinatoUserGuide-1.3.0.pdf` | Ostinato GUI and CLI usage guide (v1.3.0) |
| `nwo/` | Python 3.12 virtualenv for this project |
| `python-ostinato-solo-1.3.0.post1/` | Local source distribution of `python-ostinato` |

---

## Scaling to All Drones

To drive all 5 drones simultaneously, loop over `DRONE_HOSTS` from `network_config.py`:

```python
from network_config import DRONE_HOSTS, DRONE_UE_IPS, RECEIVER_IP
from ostinato.core import DroneProxy

for idx, host in enumerate(DRONE_HOSTS):
    d = DroneProxy(host)
    d.connect()
    # configure streams with DRONE_UE_IPS[idx] as SRC_IP_BASE, RECEIVER_IP as DST_IP
    # start transmit
```

See `pcap-stress-testing-guide.md` — Step 3 for the full example.

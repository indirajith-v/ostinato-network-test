# Quick Start: Running the Stress Test

See `hardware-setup.md` for full physical and network topology before proceeding.

---

## Step 0 — Understand the Two Setups

| Setup | Purpose | Pis needed |
|-------|---------|------------|
| **Loopback (2 Pi)** | Verify scripts, venv, and drone work | Controller + 1 Drone Pi |
| **Full 5G test (6 Pi)** | Stress-test the 5G network end-to-end | Controller + 5 Drone Pis + Receiver |

Start with the loopback setup to confirm everything works before connecting real 5G modems.

---

## Prerequisites (on Controller Pi)

```bash
# Activate the project virtual environment
source nwo/bin/activate

# Install python-ostinato from the local source distribution
# (it is proprietary and not available on PyPI)
pip install python-ostinato-solo-1.3.0.post1/python-ostinato-1.3.0.post1/
# Dependencies (protobuf>=3.20.2, six>=1.11.0) are installed automatically
```

---

## Loopback Verification (2-Pi Setup)

**On the Drone Pi** (management IP `DRONE_HOSTS[0]` in `network_config.py`):

```bash
# Restrict drone to loopback only
mkdir -p ~/.config/Ostinato
cat > ~/.config/Ostinato/drone.ini << 'EOF'
[PortList]
Include=lo
EOF

drone &
```

**On the Controller Pi**, edit `network_config.py` to set the loopback destination:

```python
# network_config.py — loopback section already set:
LOOPBACK_DST_IP = 0x7F000001  # 127.0.0.1  (no change needed)
```

Then edit `stress_test.py` for the loopback run:

```python
# stress_test.py — top of config block
DRONE_INDEX     = 0       # targets DRONE_HOSTS[0]
TX_PORT_NUMBER  = <id of lo port>   # check port list printed at startup
DST_IP          = LOOPBACK_DST_IP   # import from network_config
NUM_STREAMS     = 2                 # keep low for loopback test
PACKETS_PER_SEC = 1000
```

Then run:

```bash
source nwo/bin/activate
python3 stress_test.py
```

Expected output: script connects, lists ports, starts transmit, prints stats with
rising `Tx` and `Rx` packet counts, plus a **Unique flows** line. Press `Ctrl+C` to stop.

---

## Full 5G Stress Test (6-Pi Setup)

### Step 1 — Fill in `network_config.py` (one-time setup)

All IPs and ports live here. Edit once; all scripts pick them up automatically.

```python
# 1. Drone UE-side IPs — ssh to each drone Pi and run: ip addr show usb0
DRONE_UE_IPS = [
    0xC0A8640B,  # Drone Pi 1 — example: 192.168.100.11
    0xC0A8640C,  # Drone Pi 2
    0xC0A8640D,  # Drone Pi 3
    0xC0A8640E,  # Drone Pi 4
    0xC0A8640F,  # Drone Pi 5
]

# 2. Receiver IP on the 5G data network
RECEIVER_IP = 0xC0A86401   # example: 192.168.100.1

# 3. Ports (defaults are usually fine)
SRC_PORT_BASE  = 1024
SRC_PORT_COUNT = 1024
DST_PORT       = 5000
```

### Step 2 — Configure each Drone Pi

```bash
# On each Drone Pi (192.168.10.11 – .15)
mkdir -p ~/.config/Ostinato
cat > ~/.config/Ostinato/drone.ini << 'EOF'
[PortList]
Include=usb0
Exclude=eth0, lo, wlan0
EOF

# Bring up the 5G modem interface
sudo dhclient usb0
ip addr show usb0          # note the UE-side IP — enter in network_config.py

drone &
```

### Step 3 — Run the stress test (one drone at a time)

```python
# stress_test.py — only change DRONE_INDEX per run
DRONE_INDEX    = 0    # 0 = Pi 1, 1 = Pi 2, … 4 = Pi 5
TX_PORT_NUMBER = 0    # usb0 is typically port 0
NUM_STREAMS    = 10
PACKETS_PER_SEC = 50000
SRC_IP_COUNT   = 256
```

```bash
source nwo/bin/activate
python3 stress_test.py
```

See `pcap-stress-testing-guide.md` for running all drones simultaneously.

---

## Configuration Reference

### `network_config.py` — single source of truth for all IPs and ports

| Variable | Description |
|----------|-------------|
| `CONTROLLER_IP` | Management IP of the controller Pi |
| `DRONE_HOSTS` | List of drone Pi management IPs (index matches `DRONE_INDEX`) |
| `DRONE_UE_IPS` | List of UE-side IPs on `usb0` per drone (hex) — fill in per run |
| `RECEIVER_IP` | Receiver IP on the 5G data network (hex) — fill in per run |
| `LOOPBACK_DST_IP` | Loopback destination for 2-Pi verification (`0x7F000001`) |
| `SRC_PORT_BASE` | Starting source port (default `1024`) |
| `SRC_PORT_COUNT` | Source ports to cycle per stream (default `1024`) |
| `DST_PORT` | Fixed destination port on the receiver (default `5000`) |
| `DRONE_RPC_PORT` | Ostinato RPC port on each drone (default `7878`) |

### `stress_test.py` — per-run test parameters

| Variable | Default | Description |
|----------|---------|-------------|
| `DRONE_INDEX` | `0` | Which drone to target (index into `DRONE_HOSTS` / `DRONE_UE_IPS`) |
| `TX_PORT_NUMBER` | `0` | Port index on drone (run script once to see full list) |
| `NUM_STREAMS` | `10` | Parallel streams per drone |
| `PACKETS_PER_SEC` | `50000` | Target rate per stream |
| `SRC_IP_COUNT` | `256` | Source IPs to cycle per stream |
| `STATS_INTERVAL` | `5` | Seconds between live stats printouts |

Unique flows per drone = `NUM_STREAMS × SRC_IP_COUNT × SRC_PORT_COUNT`

---

## Files in This Directory

| File | Description |
|------|-------------|
| `network_config.py` | **Single source of truth** for all IPs and ports — edit this first |
| `stress_test.py` | Main stress test script — set `DRONE_INDEX` and run |
| `hardware-setup.md` | Physical and network topology for all setups |
| `pcap-stress-testing-guide.md` | PCAP import, traffic scaling, multi-drone usage |
| `capture_20260218_134311.pcap` | Network packet capture from test session |
| `OstinatoApiGuide-1.3.0.pdf` | Ostinato Python API reference |
| `OstinatoUserGuide-1.3.0.pdf` | Ostinato GUI and CLI usage guide |
| `CLAUDE.md` | Context file for Claude Code sessions |

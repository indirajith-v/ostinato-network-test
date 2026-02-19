# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

claude config add hooks.PostToolUse '{"matcher": "Write|Edit|MultiEdit", "hooks": [{"type": "command", "command": "git add -A && git diff --cached --quiet || git commit -m \"claude: auto-commit changes\""}]}'

## Git Workflow
After completing any task that involves file changes:
1. Stage all changes: `git add -A`
2. Write a descriptive commit message summarizing what was changed and why
3. Commit: `git commit -m "your message"`

## Project Overview

This is a **workspace for Ostinato-based 5G network performance testing** as part of a 5G/ZIM project. It is not a source code repository — it contains reference documentation, test scripts, and artifacts for using Ostinato, a packet crafter, network traffic generator, and analyzer.

**The DUT is the 5G network itself**, not any individual device. Raspberry Pi machines
running `drone` inject traffic through Quectel 5G modems; a server or additional Pi on
the far side of the 5G network receives the traffic. See `hardware-setup.md` for full
topology.

## Directory Structure

```
nw-ostinato/
├── network_config.py                       # Single source of truth for all IPs and ports
├── stress_test.py                          # Main stress test script — set DRONE_INDEX and run
├── README.md                               # Project overview and quick-start
├── hardware-setup.md                       # Physical + network topology for all setups
├── pcap-stress-testing-guide.md            # Full guide on PCAP import and traffic scaling
├── QUICKSTART.md                           # Step-by-step run instructions
├── capture_20260218_134311.pcap            # Network packet capture from test session
├── OstinatoApiGuide-1.3.0.pdf             # Ostinato Python API reference
├── OstinatoUserGuide-1.3.0.pdf            # Ostinato GUI and CLI usage guide
├── nwo/                                    # Python 3.12 virtualenv for this project
├── python-ostinato-solo-1.3.0/            # Source dist of python-ostinato 1.3.0 (Oct 2023)
└── python-ostinato-solo-1.3.0.post1/      # Source dist of python-ostinato 1.3.0.post1 (Nov 2023)
```

## Virtual Environment

The `nwo/` directory is a Python 3.12.3 virtual environment:
```bash
# python-ostinato is proprietary and NOT on PyPI.
# Install from the local source distribution included in this directory:
source nwo/bin/activate
pip install python-ostinato-solo-1.3.0.post1/python-ostinato-1.3.0.post1/
# Installs: python-ostinato 1.3.0.post1 + protobuf>=3.20.2 + six>=1.11.0
```

## Configuration

All IPs and ports are defined in **`network_config.py`** — the single source of truth.
Edit it once; all scripts import from it automatically.

| `network_config.py` variable | Description |
|---|---|
| `CONTROLLER_IP` | Management IP of the controller Pi |
| `DRONE_HOSTS` | Drone Pi management IPs (index = drone slot) |
| `DRONE_UE_IPS` | UE-side IPs on `usb0` per drone (hex) — fill in after modem connects |
| `RECEIVER_IP` | Receiver IP on 5G data network (hex) — fill in before tests |
| `LOOPBACK_DST_IP` | `0x7F000001` — used in 2-Pi loopback verification only |
| `SRC_PORT_BASE` | Starting source port (default `1024`) |
| `SRC_PORT_COUNT` | Source ports cycled per stream via `VariableField` (default `1024`) |
| `DST_PORT` | Fixed destination port on the receiver (default `5000`) |
| `DRONE_RPC_PORT` | Ostinato RPC port (default `7878`) |

Per-run parameters in **`stress_test.py`**:

| Variable | Default | Description |
|---|---|---|
| `DRONE_INDEX` | `0` | Index into `DRONE_HOSTS` / `DRONE_UE_IPS` |
| `TX_PORT_NUMBER` | `0` | Port index on drone (printed at startup) |
| `NUM_STREAMS` | `10` | Parallel streams per drone |
| `PACKETS_PER_SEC` | `50000` | Target rate per stream |
| `SRC_IP_COUNT` | `256` | Source IPs to cycle per stream |

Unique flows per drone = `NUM_STREAMS × SRC_IP_COUNT × SRC_PORT_COUNT`

Port variation uses `VariableField` (`kCounter16`) at byte offset 34 from frame start
(Ethernet 14 + IPv4 20 = UDP/TCP src_port). Same offset applies to both UDP and TCP.

Run:
```bash
source nwo/bin/activate
drone &           # start drone agent first
python3 stress_test.py
```

## Ostinato Architecture

Ostinato uses a **controller-agent** model:
- **Controller**: The Ostinato GUI or a Python script using `python-ostinato`
- **Agent (Drone)**: The `drone` binary that performs actual packet generation and capture
- Both components are required. The controller sends RPC commands to drones over TCP 7878.
- One controller can connect to many remote drone agents simultaneously.

### Topology in This Project

```
[Controller Pi]  —— management LAN (192.168.10.0/24) ——  [Drone Pi 1..5]
                                                                  │
                                                           Quectel 5G modem (usb0)
                                                                  │
                                                          5G RAN → 5G Core → PDN
                                                          (DUT — network under test)
                                                                  │
                                                          [Receiver server / Pi]
```

- **Minimal setup (2 Pi)**: Controller + 1 Drone, loopback via `lo` — verifies scripts
- **Full setup (6 Pi)**: Controller + 5 Drone Pis each with a Quectel 5G modem + Receiver
- Management IPs: `CONTROLLER_IP` = `192.168.10.1`, `DRONE_HOSTS` = `192.168.10.11`–`.15` (in `network_config.py`)
- 5G UE IPs on `usb0`: assigned by 5G core — fill into `DRONE_UE_IPS` in `network_config.py`
- Receiver IP: fill into `RECEIVER_IP` in `network_config.py`

## Python API

Import pattern:
```python
from ostinato.core import ost_pb, DroneProxy
from ostinato.protocols.mac_pb2 import Mac
from ostinato.protocols.ip4_pb2 import Ip4
```

Key modules:
- `ostinato.core` — `DroneProxy` class for connection and all RPC calls
- `ostinato.protocols` — Protocol-specific protobuf builders
- `ostinato.ost_pb` — Re-exported from `ostinato.protocols.protocol_pb2`

Available protocol modules in `ostinato.protocols`:
`arp_pb2`, `dot2llc_pb2`, `dot2snap_pb2`, `dot3_pb2`, `eth2_pb2`, `gmp_pb2`, `gre_pb2`,
`hexdump_pb2`, `icmp_pb2`, `igmp_pb2`, `ip4_pb2`, `ip4over4_pb2`, `ip4over6_pb2`,
`ip6_pb2`, `ip6over4_pb2`, `ip6over6_pb2`, `llc_pb2`, `mac_pb2`, `mld_pb2`,
`payload_pb2`, `sign_pb2`, `snap_pb2`, `stp_pb2`, `svlan_pb2`, `tcp_pb2`,
`textproto_pb2`, `udp_pb2`, `userscript_pb2`, `vlan_pb2`, `vlanstack_pb2`

Key `DroneProxy` methods (auto-generated from protobuf service):
- `connect()` / `disconnect()`
- `getPortIdList()` / `getPortConfig(port_id_list)`
- `addStream(stream_id_list)` / `modifyStream(stream_cfg_list)` / `deleteStream(stream_id_list)`
- `build(build_cfg)` — pre-build packets before transmit
- `startTransmit(port_id_list)` / `stopTransmit(port_id_list)`
- `startCapture(port_id_list)` / `stopCapture(port_id_list)` / `getCaptureBuffer(port_id)`
- `clearStats(port_id_list)` / `getStats(port_id_list)`
- `getStreamStats(stream_guid_list)` / `getStreamStatsDict(stream_guid_list)` — convenience wrapper
- `saveCaptureBuffer(buffer, filename)` — write capture to PCAP file

## Drone (Agent) CLI

- Default RPC port: 7878 (override with `drone -p <port>`)
- Run: `drone` or `sudo drone` (may need root for raw packet capture)
- Config files (read once at startup, case-sensitive):
  - `$HOME/.config/Ostinato/drone.ini`
  - `/etc/xdg/Ostinato/drone.ini`
- Filter ports in config:
  ```ini
  [PortList]
  Include=eth*, lo*
  Exclude=eth0
  ```

## Typical Script Workflow

```python
drone = DroneProxy('127.0.0.1')
drone.connect()

# Get ports
port_id_list = drone.getPortIdList()
port_config_list = drone.getPortConfig(port_id_list)

# Set up tx port
tx_port = ost_pb.PortIdList()
tx_port.port_id.add().id = 0

# Add and configure streams
stream_id = ost_pb.StreamIdList()
stream_id.port_id.CopyFrom(tx_port.port_id[0])
stream_id.stream_id.add().id = 1
drone.addStream(stream_id)

stream_cfg = ost_pb.StreamConfigList()
# ... configure protocols, rate, etc.
drone.modifyStream(stream_cfg)

# Pre-build, transmit, capture
drone.build(ost_pb.BuildConfig())
drone.startTransmit(tx_port)
# ...
drone.stopTransmit(tx_port)
drone.disconnect()
```

## High-Performance: Turbo Drone

For 10Gbps+ line rate, use **Turbo Drone** (paid add-on, uses AF_XDP):
- Linux only (kernel 5.3+), Ubuntu 18.04/20.04/22.04 or CentOS 8
- Install: `sudo apt install ./ostinato-turbo-agent-<VERSION>.deb`
- Run: `sudo turbo-drone` (after `sudo turbo-tune config <eth-ports>`)
- Max packet size: ~3000–3500 bytes
- Set `packets/sec = 0` and `Next = Goto First` for top-speed looping

## Multiple Drones (Horizontal Scaling)

```python
from network_config import DRONE_HOSTS, DRONE_UE_IPS, RECEIVER_IP

for idx, host in enumerate(DRONE_HOSTS):
    d = DroneProxy(host)
    d.connect()
    # use DRONE_UE_IPS[idx] as SRC_IP_BASE for this drone
    # use RECEIVER_IP as DST_IP
    # configure and start independently
```

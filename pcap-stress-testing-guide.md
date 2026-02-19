# PCAP-Based Stress Testing with Ostinato

Guide for importing a PCAP capture into Ostinato and scaling traffic for stress testing.

## Step 1: Import the PCAP File

### Via GUI

1. Start Ostinato (which also spawns `drone` locally)
2. Select the port you want to transmit from in the Ports list
3. Go to `Streams | Open Streams` (or right-click context menu)
4. In the file dialog, change filter to `PCAP (*.pcap)` or `All files (*)`, then open `capture_20260218_134311.pcap`
5. A **PCAP import options** dialog appears with three checkboxes:
   - **Intelligent Import (via PDML)** — uses `tshark` to decode packets into editable Ostinato streams (recommended — lets you edit individual protocol fields later)
   - **Recalculate Checksums** — enable if you plan to modify fields before replay
   - **Do a diff after import** — verifies the import was correct
6. Click OK. Each packet in the PCAP is imported as a separate stream.

### Import Notes

- With Intelligent Import enabled, you get full protocol-level editing of each imported packet
- Without it, packets are imported as raw binary/hexdump — editable only at the hex level
- Ostinato can also import PDML files. PcapNg is supported from v1.1 onwards; for older versions convert PcapNg to PCAP using Wireshark first
- After import, unless you change stream rates, Ostinato will replay packets with similar timing as in the original PCAP file

## Step 2: Scale Up the Traffic for Stress Testing

After import, you have the captured traffic as streams. To turn this into a stress test, modify the **Stream Control** settings.

### A. Increase Packet Rate Per Stream

1. Double-click a stream to open **Edit Stream** dialog
2. Go to the **Stream Control** tab
3. Set:
   - **Mode**: `Continuous` (instead of Fixed)
   - **Rate**: Increase `Packets/Sec` to your desired rate (e.g. 10000, 100000)
   - Alternatively, set rate in `Bits/Sec` for bandwidth-targeted stress tests
4. Set **After this stream**: `Goto Next Stream` to cycle through all imported packets

### B. Multiply Streams Using "Goto First"

- On the **last** stream, set **After this stream** to `Goto First` — this loops all streams continuously, replaying the entire pcap capture in an infinite loop.

### C. Use Variable Fields for Traffic Diversity

1. In the **Variable Fields** tab, configure fields to vary per-packet:
   - Source/Destination IP (increment mode with count)
   - Source/Destination port (increment/decrement)
   - This simulates many different flows, not just replaying identical packets

The computation for varying fields is: `new = (old AND ~mask) OR ((value op n*step) AND mask)` where *op* is increment/decrement/random, *n* varies from 0 to (count-1), and *new* replaces *old*.

**In `stress_test.py` this is done in Python** for both IP (via `Ip4` extension fields) and
UDP/TCP source port (via `VariableField` at byte offset 34 from the frame start).
Port values (`SRC_PORT_BASE`, `SRC_PORT_COUNT`, `DST_PORT`) are defined in `network_config.py`.
Unique flows per drone = `NUM_STREAMS × SRC_IP_COUNT × SRC_PORT_COUNT`.

### D. Use IMIX Frame Lengths for Realistic Load

In **Protocol Selection > Frame Length**, choose `IMIX` mode to simulate realistic internet traffic mix (Simple IMIX):

| Frame size | # Packets | Pkt Distribution | Bytes | Byte Distribution |
|------------|-----------|-------------------|-------|-------------------|
| 64         | 7         | 58.33%            | 448   | 10.32%            |
| 594        | 4         | 33.33%            | 2376  | 54.72%            |
| 1518       | 1         | 8.33%             | 1518  | 34.96%            |

## Step 3: Scale Across Multiple Ports and Agents

### One Controller, Many Agents

For serious stress testing, run multiple `drone` agents on different machines, all controlled from one Python script.
Install `python-ostinato 1.3.0.post1` from the local source dist on the controller machine first (see Prerequisites above).

```python
from ostinato.core import ost_pb, DroneProxy
from network_config import DRONE_HOSTS

drones = []
for host in DRONE_HOSTS:
    d = DroneProxy(host)
    d.connect()
    drones.append(d)

for drone in drones:
    port_id_list = drone.getPortIdList()
    port_config_list = drone.getPortConfig(port_id_list)
    for port in port_config_list.port:
        print('%d: %s (%s)' % (port.port_id.id, port.name, port.description))
```

### Drone Configuration

Drone settings are in `.ini` files (read once at startup, case-sensitive):
- Linux: `$HOME/.config/Ostinato/drone.ini` or `/etc/xdg/Ostinato/drone.ini`
- Default RPC port: 7878 (override with `drone -p <port>`)

Use `[PortList]` Include/Exclude to filter which network interfaces drone manages:
```ini
[PortList]
Include=eth*, lo*
Exclude=eth0
```

## Step 4: Full Python Automation Script

See `stress_test.py` in this directory for a ready-to-run script that:
- Connects to a drone agent
- Creates multiple parallel streams with varying source IPs
- Runs continuous traffic at a configurable rate
- Prints live transmit statistics
- Cleans up on Ctrl+C

Usage:
```bash
# Activate the project venv (python-ostinato must already be installed)
source nwo/bin/activate

# Make sure drone is running first
drone &

# Run the stress test
python3 stress_test.py
```

All IPs and ports are imported from `network_config.py` — edit that file first.
Per-run parameters at the top of `stress_test.py`:
- `DRONE_INDEX` — which drone to use (index into `DRONE_HOSTS` / `DRONE_UE_IPS` in `network_config.py`)
- `TX_PORT_NUMBER` — port index to transmit on (default: 0)
- `NUM_STREAMS` — number of parallel streams (default: 10)
- `PACKETS_PER_SEC` — target rate per stream (default: 50000)
- `SRC_IP_COUNT` — source IPs to cycle per stream (default: 256)

Source/destination IPs (`SRC_IP_BASE`, `DST_IP`) and ports (`SRC_PORT_BASE`, `SRC_PORT_COUNT`,
`DST_PORT`) are all read from `network_config.py` automatically.

## Step 5: For Maximum Performance — Turbo Drone

For 10Gbps+ line rate, use **Turbo Drone** (paid add-on using AF_XDP):

### Install
```bash
sudo apt install ./ostinato-turbo-agent-<VERSION>.deb
```

### Configure `/etc/xdg/Ostinato/drone.ini`
```ini
[Turbo]
License/size=2
License/1/port=eth1
License/1/speed=10G
License/1/key=<license-key1>
License/2/port=eth2
License/2/speed=25G
License/2/key=<license-key2>
```

### Run
```bash
sudo turbo-drone
```

### System Requirements
- Linux only (kernel 5.3+), GUI controller can be on any platform
- Ubuntu 18.04/20.04/22.04 LTS or CentOS 8
- Intel i7/Xeon multi-core CPU
- CPU cores needed: 2*n+1 for n ports (actual cores, not hyper-threaded)
- 2GB+ memory
- XDP-supported NIC (Intel NICs recommended). Check driver with `ethtool -i <interface>`

### Performance Tips
- Disable hyper-threading in BIOS
- `sudo tuned-adm profile throughput-performance`
- `sudo turbo-tune config <space-separated-eth-ports>` before every `turbo-drone` run
- Create streams with `packets/sec` as 0 (top speed), `Next` as Goto First

### Limitations
- Line rates guaranteed only on bare-metal (VMs with SR-IOV may work)
- Max packet size: 3000-3500 bytes (AF_XDP limitation)
- Cannot capture Turbo Drone generated packets with Ostinato/Wireshark

## Scaling Levers Summary

| Lever | How | Impact |
|---|---|---|
| **Packet rate** | Increase `packets_per_sec` per stream | Direct throughput increase |
| **Continuous mode** | Set mode to Continuous | Non-stop traffic |
| **Multiple streams** | Add more streams per port | Multiply bandwidth per port |
| **Variable fields** | Increment src IP/port per packet | Simulate many clients |
| **Multiple ports** | Use multiple NIC ports on one drone | Linear scale with ports |
| **Multiple drones** | Run drone agents on multiple machines | Horizontal scaling |
| **Turbo Drone** | Use AF_XDP for 10/25/40Gbps line rate | Max hardware throughput |
| **Goto First loop** | Last stream loops back to first | Infinite replay of pcap pattern |

## Debugging

Enable debug logging in Python scripts:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
ostinato.__log__.setLevel(logging.DEBUG)
```

For Turbo Drone debug: `sudo turbo-drone -d` and provide output of `sudo turbo-tune info <eth-ports>`.

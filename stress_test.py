#!/usr/bin/env python3
"""
Ostinato 5G network stress test script.

Connects to a single drone agent, creates NUM_STREAMS parallel streams, and
runs continuous UDP traffic at a configurable rate. Each stream varies both
source IP (via Ip4 extension) and source port (via VariableField kCounter16
at byte offset 34) to maximise unique 5-tuples through the 5G network.

    Unique flows = NUM_STREAMS * SRC_IP_COUNT * SRC_PORT_COUNT

All IP addresses and port values are imported from network_config.py — that
file is the single source of truth and should be edited before running tests.
Per-run parameters (DRONE_INDEX, NUM_STREAMS, PACKETS_PER_SEC, etc.) are
set in the configuration block below.

Prerequisites:
    1. Edit network_config.py:
         - Fill in DRONE_UE_IPS[DRONE_INDEX] with the UE-side IP of the
           target drone (ssh to drone Pi, run: ip addr show usb0)
         - Fill in RECEIVER_IP with the receiver's IP on the 5G data network
         - Adjust SRC_PORT_BASE, SRC_PORT_COUNT, DST_PORT if needed

    2. Install python-ostinato (proprietary, not on PyPI):
         source nwo/bin/activate
         pip install python-ostinato-solo-1.3.0.post1/python-ostinato-1.3.0.post1/

    3. Start the drone agent on the target drone Pi:
         drone &

Usage:
    source nwo/bin/activate
    python3 stress_test.py

    To target a different drone, change DRONE_INDEX in the config block below.
    To run all drones simultaneously, see pcap-stress-testing-guide.md Step 3.
"""

import os
import sys
import time
import logging

from ostinato.core import ost_pb, DroneProxy
from ostinato.protocols.mac_pb2 import Mac
from ostinato.protocols.ip4_pb2 import Ip4
from ostinato.protocols.udp_pb2 import Udp

from network_config import (
    DRONE_HOSTS,
    DRONE_UE_IPS,
    RECEIVER_IP,
    SRC_PORT_BASE,
    SRC_PORT_COUNT,
    DST_PORT,
)

# ---------------------------------------------------------------------------
# Configuration — adjust these for your environment
# All IPs and ports are imported from network_config.py
# ---------------------------------------------------------------------------
DRONE_INDEX    = 0                          # index into DRONE_HOSTS / DRONE_UE_IPS
DRONE_HOST     = DRONE_HOSTS[DRONE_INDEX]
TX_PORT_NUMBER = 0                          # port index to transmit on (run once to see list)
NUM_STREAMS    = 10                         # number of parallel streams
PACKETS_PER_SEC = 50000                     # target packet rate per stream
SRC_IP_BASE    = DRONE_UE_IPS[DRONE_INDEX]  # UE-side IP of this drone
DST_IP         = RECEIVER_IP                # receiver on the 5G data network
SRC_IP_COUNT   = 256                        # source IPs to cycle per stream
STATS_INTERVAL = 5                          # seconds between stats printouts
# ---------------------------------------------------------------------------


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
    )


def connect_drone(host):
    """Connect to a drone agent and return the proxy."""
    log = logging.getLogger('drone')
    log.info('Connecting to drone at %s ...', host)
    drone = DroneProxy(host)
    drone.connect()
    log.info('Connected.')
    return drone


def list_ports(drone):
    """Print available ports on the drone."""
    port_id_list = drone.getPortIdList()
    port_config_list = drone.getPortConfig(port_id_list)
    print('\nAvailable ports:')
    print('-' * 50)
    for port in port_config_list.port:
        print('  %d: %s (%s)' % (port.port_id.id, port.name, port.description))
    print()


def create_streams(drone, tx_port):
    """Add NUM_STREAMS streams to the transmit port."""
    for i in range(NUM_STREAMS):
        stream_id = ost_pb.StreamIdList()
        stream_id.port_id.CopyFrom(tx_port.port_id[0])
        stream_id.stream_id.add().id = i
        drone.addStream(stream_id)


def configure_streams(drone, tx_port):
    """Configure all streams with protocol stack and rate settings."""
    stream_cfg = ost_pb.StreamConfigList()
    stream_cfg.port_id.CopyFrom(tx_port.port_id[0])

    for i in range(NUM_STREAMS):
        s = stream_cfg.stream.add()
        s.stream_id.id = i
        s.core.is_enabled = True
        s.core.ordinal = i

        # --- Stream control: continuous mode at target rate ---
        s.control.packets_per_sec = PACKETS_PER_SEC
        s.control.num_packets = 0  # 0 = continuous

        # --- Protocol stack: MAC > Eth II > IPv4 > UDP > Payload ---

        # MAC — resolve addresses via ARP
        p = s.protocol.add()
        p.protocol_id.id = ost_pb.Protocol.kMacFieldNumber
        p.Extensions[Mac].dst_mac_mode = Mac.e_mm_resolve
        p.Extensions[Mac].src_mac_mode = Mac.e_mm_resolve

        # Ethernet II
        p = s.protocol.add()
        p.protocol_id.id = ost_pb.Protocol.kEth2FieldNumber

        # IPv4 — vary source IPs to simulate many clients
        p = s.protocol.add()
        p.protocol_id.id = ost_pb.Protocol.kIp4FieldNumber
        ip = p.Extensions[Ip4]
        ip.src_ip = SRC_IP_BASE + (i * SRC_IP_COUNT)
        ip.dst_ip = DST_IP
        ip.dst_ip_mode = Ip4.e_im_fixed
        ip.src_ip_mode = Ip4.e_im_inc_host
        ip.src_ip_count = SRC_IP_COUNT

        # UDP — fixed dst port, cycling src port via VariableField to diversify flows
        p = s.protocol.add()
        p.protocol_id.id = ost_pb.Protocol.kUdpFieldNumber
        udp = p.Extensions[Udp]
        udp.is_override_src_port = True
        udp.is_override_dst_port = True
        udp.src_port = SRC_PORT_BASE
        udp.dst_port = DST_PORT

        # VariableField: increment src port across SRC_PORT_COUNT values
        # Offset 34 = Ethernet(14) + IPv4(20) — same offset for TCP src port too
        vf = p.variable_field.add()
        vf.type  = ost_pb.VariableField.kCounter16
        vf.offset = 34
        vf.mask  = 0xFFFF
        vf.value = SRC_PORT_BASE
        vf.mode  = ost_pb.VariableField.kIncrement
        vf.count = SRC_PORT_COUNT
        vf.step  = 1

        # Payload
        s.protocol.add().protocol_id.id = ost_pb.Protocol.kPayloadFieldNumber

    drone.modifyStream(stream_cfg)


def build_packets(drone, tx_port):
    """Pre-build packets before transmit (recommended by Ostinato docs)."""
    build_cfg = ost_pb.BuildConfig()
    build_cfg.port_id.CopyFrom(tx_port.port_id[0])
    ack = drone.build(build_cfg)
    if ack.status:
        logging.error('Packet prebuild error: %s', ack.notes)
        sys.exit(1)


def run_stress_test(drone, tx_port):
    """Start transmit and print live stats until interrupted."""
    drone.clearStats(tx_port)
    drone.startTransmit(tx_port)

    total_pps    = NUM_STREAMS * PACKETS_PER_SEC
    unique_flows = NUM_STREAMS * SRC_IP_COUNT * SRC_PORT_COUNT
    print(f'\nStress test running:')
    print(f'  Drone        : {DRONE_HOST}  (index {DRONE_INDEX})')
    print(f'  Streams      : {NUM_STREAMS}')
    print(f'  Rate/stream  : {PACKETS_PER_SEC:,} pps')
    print(f'  Total target : {total_pps:,} pps')
    print(f'  Source IPs   : {NUM_STREAMS * SRC_IP_COUNT:,}  ({SRC_IP_COUNT} per stream)')
    print(f'  Source ports : {SRC_PORT_COUNT:,} per stream  (base {SRC_PORT_BASE}, dst {DST_PORT})')
    print(f'  Unique flows : {unique_flows:,}')
    print(f'\nPress Ctrl+C to stop.\n')

    prev_tx_pkts = 0
    prev_time = time.time()

    try:
        while True:
            time.sleep(STATS_INTERVAL)
            stats = drone.getStats(tx_port)
            port_stats = stats.port_stats[0]

            now = time.time()
            elapsed = now - prev_time
            current_tx_pkts = port_stats.tx_pkts
            actual_pps = (current_tx_pkts - prev_tx_pkts) / elapsed if elapsed > 0 else 0

            print(
                f'  Tx: {current_tx_pkts:>12,} pkts | '
                f'{port_stats.tx_bytes:>14,} bytes | '
                f'Rate: {actual_pps:>10,.0f} pps | '
                f'Rx: {port_stats.rx_pkts:>12,} pkts'
            )

            prev_tx_pkts = current_tx_pkts
            prev_time = now

    except KeyboardInterrupt:
        print('\n\nStopping...')


def cleanup(drone, tx_port):
    """Stop transmit and delete all streams."""
    drone.stopTransmit(tx_port)

    for i in range(NUM_STREAMS):
        stream_id = ost_pb.StreamIdList()
        stream_id.port_id.CopyFrom(tx_port.port_id[0])
        stream_id.stream_id.add().id = i
        drone.deleteStream(stream_id)

    # Print final stats
    stats = drone.getStats(tx_port)
    port_stats = stats.port_stats[0]
    print(f'\nFinal stats:')
    print(f'  Total Tx: {port_stats.tx_pkts:,} pkts / {port_stats.tx_bytes:,} bytes')
    print(f'  Total Rx: {port_stats.rx_pkts:,} pkts / {port_stats.rx_bytes:,} bytes')

    drone.disconnect()
    print('Done.')


def main():
    setup_logging()

    drone = connect_drone(DRONE_HOST)
    list_ports(drone)

    # Set up transmit port
    tx_port = ost_pb.PortIdList()
    tx_port.port_id.add().id = TX_PORT_NUMBER

    try:
        create_streams(drone, tx_port)
        configure_streams(drone, tx_port)
        build_packets(drone, tx_port)
        run_stress_test(drone, tx_port)
    finally:
        cleanup(drone, tx_port)


if __name__ == '__main__':
    main()

"""
Network configuration for the 5G/ZIM Ostinato stress-test setup.

This is the single source of truth for all IP addresses and hostnames.
Edit this file when the network layout changes; all scripts import from here.

See hardware-setup.md for the full physical and network topology.
"""

# ---------------------------------------------------------------------------
# Management LAN (Ethernet — used for Ostinato RPC control only)
# ---------------------------------------------------------------------------
MGMT_SUBNET   = '192.168.10.0/24'
CONTROLLER_IP = '192.168.10.1'

# One entry per drone Pi, in slot order (index 0 = Drone Pi 1, etc.)
DRONE_HOSTS = [
    '192.168.10.11',  # Drone Pi 1
    '192.168.10.12',  # Drone Pi 2
    '192.168.10.13',  # Drone Pi 3
    '192.168.10.14',  # Drone Pi 4
    '192.168.10.15',  # Drone Pi 5
]

# ---------------------------------------------------------------------------
# 5G data network — UE-side IPs (assigned by 5G core after modem connects)
#
# How to find each value:
#   ssh pi@<DRONE_HOSTS[i]>
#   ip addr show usb0
# Then convert the assigned IP to hex and fill in below.
# ---------------------------------------------------------------------------
DRONE_UE_IPS = [
    0x00000000,  # Drone Pi 1 (192.168.10.11) — fill in after connecting modem
    0x00000000,  # Drone Pi 2 (192.168.10.12)
    0x00000000,  # Drone Pi 3 (192.168.10.13)
    0x00000000,  # Drone Pi 4 (192.168.10.14)
    0x00000000,  # Drone Pi 5 (192.168.10.15)
]

# ---------------------------------------------------------------------------
# Receiver — server or Pi on the far side of the 5G data network (PDN/N6)
#
# Convert the receiver's IP to hex and set below, e.g.:
#   10.45.0.1  →  0x0A2D0001
# ---------------------------------------------------------------------------
RECEIVER_IP = 0x00000000  # fill in before running tests

# ---------------------------------------------------------------------------
# Loopback verification (2-Pi setup only — not used in full 5G tests)
# ---------------------------------------------------------------------------
LOOPBACK_DST_IP = 0x7F000001  # 127.0.0.1

# ---------------------------------------------------------------------------
# Transport layer ports  (applies equally to UDP and TCP)
#
# Neither the UDP nor TCP protobuf has built-in mode/count fields for port
# variation.  Both protocols expose only src_port and dst_port as fixed values,
# plus is_override_src_port / is_override_dst_port flags.
# Port cycling therefore uses Ostinato's VariableField mechanism (kCounter16).
#
# Both UDP and TCP place src_port at bytes 0-1 of their header, so for a
# standard Ethernet(14) + IPv4(20) frame the VariableField offset is the
# same for both protocols:
#   src_port offset = 34   (Ethernet 14 + IPv4 20)
#   dst_port offset = 36
#
# Varying the source port alongside source IP massively multiplies the number
# of unique 5-tuples (src_ip, dst_ip, src_port, dst_port, proto) per drone,
# exercising the 5G network's per-flow handling more thoroughly.
#
# Unique flows per drone = NUM_STREAMS * SRC_IP_COUNT * SRC_PORT_COUNT
# (NUM_STREAMS and SRC_IP_COUNT are configured in stress_test.py)
# ---------------------------------------------------------------------------
SRC_PORT_BASE  = 1024   # starting source port (avoids well-known ports <1024)
SRC_PORT_COUNT = 1024   # number of source port values to cycle per stream
DST_PORT       = 5000   # fixed destination port on the receiver

# ---------------------------------------------------------------------------
# Ostinato defaults
# ---------------------------------------------------------------------------
DRONE_RPC_PORT = 7878

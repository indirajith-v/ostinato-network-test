# Copyright (C) 2014-2017 Srivats P.
# 
# This file is part of "Ostinato Python API"
#
# This is proprietary software distributed under the specific license
# that came alongwith this software
"""
This is the core module for the Ostinato Python API.
All drone configuration is done by creating an instance of the
`DroneProxy` class and calling its various methods subsequently.
"""

import os
from .rpc import OstinatoRpcChannel, OstinatoRpcController, RpcError
from .protocols import protocol_pb2 as ost_pb
from .protocols import emulproto_pb2 as emul
from .__init__ import __version__

class DroneProxy(object):
    """
    DroneProxy acts as a proxy to a Drone instance. A method invoked on this
    class will be trigerred on the actual Drone instance being proxied
    """

    def __init__(self, host_name, port_number=7878):
        """
        Create a DroneProxy object as a proxy to the Drone instance
        running at the specified host and port
        """
        self.host = host_name
        self.port = port_number
        self.channel = OstinatoRpcChannel()
        self.stub = ost_pb.OstService_Stub(self.channel)
        self.void = ost_pb.Void()

        for method in self.stub.GetDescriptor().methods:
            fn = lambda request=self.void, method_name=method.name: \
                self.callRpcMethod(method_name, request)
            self.__dict__[method.name] = fn
            self.__dict__[method.name].__doc__ = 'This is a protobuf API'

    def hostName(self):
        """
        Returns the hostname of the Drone which is being proxied by
        this DroneProxy object
        """
        return self.host

    def portNumber(self):
        """
        Returns the TCP port number of the Drone which is being proxied by
        this DroneProxy object
        """
        return self.port

    def connect(self):
        """
        Connect to the Drone instance
        """
        self.channel.connect(self.host, self.port)
        ver = ost_pb.VersionInfo()
        ver.client_name = 'python-ostinato'
        ver.version = __version__
        compat = self.checkVersion(ver)
        if compat.result == ost_pb.VersionCompatibility.kIncompatible:
            raise RpcError('incompatible version %s (%s)' % 
                    (ver.version, compat.notes))

    def disconnect(self):
        """
        Disconnect from the Drone instance
        """
        self.channel.disconnect()

    def callRpcMethod(self, method_name, request):
        controller = OstinatoRpcController()
        ost_pb.OstService_Stub.__dict__[method_name](
                    self.stub, controller, request, None)
        return controller.response

    def saveCaptureBuffer(self, buffer, file_name):
        """
        Save the capture buffer in a PCAP file
        """
        f= open(file_name, 'wb')
        f.write(buffer)
        f.flush()
        os.fsync(f.fileno())
        f.close()

    def getStreamStatsDict(self, stream_guid_list):
        """
        Convenience method for fetching stream stats. Returns an object
        containing port/sguid dictionaries for easier access e.g.

        stream_stats = drone.getStreamStatsDict(guid_list)

        stream_stats.sguid[101].port[1].tx_pkts
        stream_stats.port[1].sguid[101].rx_bytes

        In addition, you can also retrieve totals across ports, e.g.

        stream_stats.port[1].total.rx_pkts
        stream_stats.port[1].total.rx_bytes
        stream_stats.port[1].total.tx_pkts
        stream_stats.port[1].total.tx_bytes

        and totals across sguids -

        stream_stats.sguid[101].total.tx_pkts
        stream_stats.sguid[101].total.rx_pkts
        stream_stats.sguid[101].total.pkt_loss
        stream_stats.sguid[101].total.duration
        stream_stats.sguid[101].total.avg_tx_pkt_rate
        stream_stats.sguid[101].total.avg_rx_pkt_rate
        stream_stats.sguid[101].total.avg_tx_bit_rate
        stream_stats.sguid[101].total.avg_rx_bit_rate

        This method is a wrapper around the getStreamStats() RPC
        """
        class StreamStatsPortTotal:
            def __init__(self):
                self.tx_pkts = 0
                self.rx_pkts = 0
                self.tx_bytes = 0
                self.rx_bytes = 0
            def __repr__(self):
                s  = '  total: { \n'
                s += '    rx_pkts: ' + str(self.rx_pkts) + ' \n'
                s += '    rx_bytes: ' + str(self.rx_bytes) + ' \n'
                s += '    tx_pkts: ' + str(self.tx_pkts) + ' \n'
                s += '    tx_bytes: ' + str(self.tx_bytes) + ' \n'
                s += '  }\n'
                return s
        class StreamStatsDictPort:
            def __init__(self):
                self.sguid = dict()
                self.total = StreamStatsPortTotal()
            def __repr__(self):
                s = '  sguid: { \n'
                for k, v in self.sguid.items():
                    s += '    ' + str(k) + ': {\n      ' \
                            + str(v).replace('\n', '\n      ') + '}\n'
                s += '  }\n'
                s += str(self.total)
                return s
        class StreamStatsGuidTotal:
            def __init__(self):
                self.tx_pkts = 0
                self.rx_pkts = 0
                self.tx_bytes = 0
                self.rx_bytes = 0
                self.pkt_loss = 0
                self.duration = 0.0
                self.avg_tx_pkt_rate = 0.0
                self.avg_rx_pkt_rate = 0.0
                self.avg_tx_bit_rate = 0.0
                self.avg_rx_bit_rate = 0.0
            def __repr__(self):
                s  = '  total: { \n'
                s += '    tx_pkts: ' + str(self.tx_pkts) + ' \n'
                s += '    rx_pkts: ' + str(self.rx_pkts) + ' \n'
                s += '    pkt_loss: ' + str(self.pkt_loss) + ' \n'
                s += '    duration: ' + str(self.duration) + ' \n'
                s += '    avg_tx_pkt_rate: ' + str(self.avg_tx_pkt_rate) + ' \n'
                s += '    avg_rx_pkt_rate: ' + str(self.avg_rx_pkt_rate) + ' \n'
                s += '    avg_tx_bit_rate: ' + str(self.avg_tx_bit_rate) + ' \n'
                s += '    avg_rx_bit_rate: ' + str(self.avg_rx_bit_rate) + ' \n'
                s += '  }\n'
                return s
        class StreamStatsDictGuid:
            def __init__(self):
                self.port = dict()
                self.total = StreamStatsGuidTotal()
            def __repr__(self):
                s = '  port: { \n'
                for k, v in self.port.items():
                    s += '    ' + str(k) + ': {\n      ' \
                            + str(v).replace('\n', '\n      ') + '}\n'
                s += '  }\n'
                s += str(self.total)
                return s
        class StreamStatsDict:
            def __init__(self):
                self.port = dict()
                self.sguid = dict()
            def __repr__(self):
                s = 'port: {\n'
                for k, v in self.port.items():
                    s += str(k) + ': {\n' + str(v) + '}\n'
                s += '}\n'
                s += 'sguid: {\n'
                for k, v in self.sguid.items():
                    s += str(k) + ': {\n' + str(v) + '}\n'
                s += '}\n'
                return s
        ssl = self.getStreamStats(stream_guid_list)
        ssd = StreamStatsDict()
        for ss in ssl.stream_stats:
            if ss.port_id.id not in ssd.port:
                ssd.port[ss.port_id.id] = StreamStatsDictPort()
            assert ss.stream_guid.id not in ssd.port[ss.port_id.id].sguid
            ssd.port[ss.port_id.id].sguid[ss.stream_guid.id] = ss

            ssd.port[ss.port_id.id].total.tx_pkts += ss.tx_pkts
            ssd.port[ss.port_id.id].total.rx_pkts += ss.rx_pkts
            ssd.port[ss.port_id.id].total.tx_bytes += ss.tx_bytes
            ssd.port[ss.port_id.id].total.rx_bytes += ss.rx_bytes

            if ss.stream_guid.id not in ssd.sguid:
                ssd.sguid[ss.stream_guid.id] = StreamStatsDictGuid()
            assert ss.port_id.id not in ssd.sguid[ss.stream_guid.id].port
            ssd.sguid[ss.stream_guid.id].port[ss.port_id.id] = ss
            ssd.sguid[ss.stream_guid.id].total.tx_pkts += ss.tx_pkts
            ssd.sguid[ss.stream_guid.id].total.rx_pkts += ss.rx_pkts
            ssd.sguid[ss.stream_guid.id].total.tx_bytes += ss.tx_bytes
            ssd.sguid[ss.stream_guid.id].total.rx_bytes += ss.rx_bytes
            ssd.sguid[ss.stream_guid.id].total.pkt_loss += \
                    ss.tx_pkts - ss.rx_pkts
            if ss.tx_duration > ssd.sguid[ss.stream_guid.id].total.duration:
                ssd.sguid[ss.stream_guid.id].total.duration = ss.tx_duration

        for guid in ssd.sguid:
            sgt = ssd.sguid[guid].total
            if sgt.duration > 0:
                ssd.sguid[guid].total.avg_tx_pkt_rate = sgt.tx_pkts/sgt.duration
                ssd.sguid[guid].total.avg_rx_pkt_rate = sgt.rx_pkts/sgt.duration
                ssd.sguid[guid].total.avg_tx_bit_rate = \
                    (sgt.tx_bytes + 24*sgt.tx_pkts)*8/sgt.duration
                ssd.sguid[guid].total.avg_rx_bit_rate = \
                    (sgt.rx_bytes + 24*sgt.rx_pkts)*8/sgt.duration

        return ssd

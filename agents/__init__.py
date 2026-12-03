"""Agent package.

Windows Smart App Control can block the unsigned grpc DLL (cygrpc). ChromaDB
imports grpc only for an optional telemetry exporter this project never uses,
so when grpc cannot load we give ChromaDB an inert stand-in instead of letting
the whole app fail to start. When grpc loads normally nothing changes.
"""

import sys
import types

try:
    import grpc  # noqa: F401
except ImportError:
    _name = "opentelemetry.exporter.otlp.proto.grpc.trace_exporter"
    _stub = types.ModuleType(_name)

    class OTLPSpanExporter:  # noqa: D401 - stand-in, never exports anything
        def __init__(self, *args, **kwargs):
            raise RuntimeError("grpc is unavailable on this machine")

    _stub.OTLPSpanExporter = OTLPSpanExporter
    sys.modules[_name] = _stub
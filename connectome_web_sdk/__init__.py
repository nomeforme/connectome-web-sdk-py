"""connectome-web-sdk — Python port of @connectome/web-sdk (full feature parity).

Mirror surface of the JS SDK's ConnectomeWebClient. See README for the
JS-to-Python API mapping.
"""

from .client import ConnectomeClient, DEFAULT_CONNECTOME_WS
from .protocol import (
    EVENT_NAMES,
    AgentInfo,
    HistoryMessage,
    StreamListEntry,
)

__all__ = [
    "ConnectomeClient",
    "DEFAULT_CONNECTOME_WS",
    "EVENT_NAMES",
    "AgentInfo",
    "HistoryMessage",
    "StreamListEntry",
]

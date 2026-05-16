"""WebSocket protocol types — mirror of ../../xenopoem/.../@connectome/web-sdk/src/protocol.ts.

TypedDict-based so dicts coming off `json.loads` remain dicts; consumers
can still treat them as plain dicts or annotate variables for IDE
support.
"""

from __future__ import annotations

from typing import Any, List, Literal, Optional, TypedDict, Union


# ─── Shared ───────────────────────────────────────────────────────────


class AgentInfo(TypedDict, total=False):
    name: str
    agentName: Optional[str]
    online: bool


# ─── Client → Server ──────────────────────────────────────────────────


class ClientConnect(TypedDict, total=False):
    type: Literal["connect"]
    userId: str
    userName: str
    clientApp: Optional[str]


class ClientCreateStream(TypedDict, total=False):
    type: Literal["create_stream"]
    name: Optional[str]


class ClientJoinStream(TypedDict):
    type: Literal["join"]
    streamId: str


class ClientLeaveStream(TypedDict):
    type: Literal["leave"]
    streamId: str


class ClientMessage(TypedDict, total=False):
    type: Literal["message"]
    streamId: str
    content: str
    mentions: Optional[List[str]]


class ClientTyping(TypedDict):
    type: Literal["typing"]
    streamId: str


class ClientGetHistory(TypedDict, total=False):
    type: Literal["get_history"]
    streamId: str
    limit: Optional[int]


class ClientListStreams(TypedDict):
    type: Literal["list_streams"]


class ClientSetAmbient(TypedDict, total=False):
    type: Literal["set_ambient"]
    streamId: str
    content: str
    targetAgentId: Optional[str]


ClientPayload = Union[
    ClientConnect, ClientCreateStream, ClientJoinStream, ClientLeaveStream,
    ClientMessage, ClientTyping, ClientGetHistory, ClientListStreams,
    ClientSetAmbient,
]


# ─── Server → Client ──────────────────────────────────────────────────


class ServerWelcome(TypedDict):
    type: Literal["welcome"]
    sessionId: str
    agents: List[AgentInfo]


class ServerStreamCreated(TypedDict):
    type: Literal["stream_created"]
    streamId: str
    name: str


class ServerStreamJoined(TypedDict):
    type: Literal["stream_joined"]
    streamId: str


class ServerSpeech(TypedDict, total=False):
    type: Literal["speech"]
    streamId: str
    agentName: str
    content: str
    timestamp: int
    # True when the agent has more turns coming (still thinking)
    cyclePending: Optional[bool]


class ServerTyping(TypedDict):
    type: Literal["typing"]
    streamId: str
    agentName: str


class ServerTypingStop(TypedDict):
    type: Literal["typing_stop"]
    streamId: str
    agentName: str


class ServerAgents(TypedDict):
    type: Literal["agents"]
    agents: List[AgentInfo]


class ServerError(TypedDict, total=False):
    type: Literal["error"]
    message: str
    code: Optional[str]


class ServerUserMessage(TypedDict):
    type: Literal["user_message"]
    streamId: str
    userName: str
    content: str
    timestamp: int


class ServerMessageAck(TypedDict):
    type: Literal["message_ack"]
    streamId: str
    sequence: int


class HistoryMessage(TypedDict):
    author: str
    content: str
    timestamp: int
    isAgent: bool


class ServerHistory(TypedDict):
    type: Literal["history"]
    streamId: str
    messages: List[HistoryMessage]


class StreamListEntry(TypedDict):
    streamId: str
    name: str


class ServerStreamList(TypedDict):
    type: Literal["stream_list"]
    streams: List[StreamListEntry]


ServerPayload = Union[
    ServerWelcome, ServerStreamCreated, ServerStreamJoined, ServerSpeech,
    ServerUserMessage, ServerTyping, ServerTypingStop, ServerAgents,
    ServerError, ServerMessageAck, ServerHistory, ServerStreamList,
]


# Names of all events the client emits — mirror of WebSdkEventMap keys.
EVENT_NAMES = (
    "welcome",
    "stream_created",
    "stream_joined",
    "speech",
    "user_message",
    "typing",
    "typing_stop",
    "agents",
    "error",
    "message_ack",
    "history",
    "stream_list",
    "connected",
    "disconnected",
    "reconnecting",
)

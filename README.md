# connectome-web-sdk (Python)

Python port of [`@connectome/web-sdk`](https://github.com/nomeforme/connectome-web-sdk),
at full feature parity. Same protocol, same surface, same semantics.

## Install

From PyPI (once published):

```bash
pip install connectome-web-sdk
```

From source (editable, for SDK development):

```bash
git clone https://github.com/nomeforme/connectome-web-sdk-py.git
cd connectome-web-sdk-py
pip install -e .
```

As a dependency of another project, in `pyproject.toml`:

```toml
[project]
dependencies = ["connectome-web-sdk"]
```

Or directly from git:

```toml
[project]
dependencies = [
  "connectome-web-sdk @ git+https://github.com/nomeforme/connectome-web-sdk-py.git",
]
```

## Quick start

```python
import asyncio
from connectome_web_sdk import ConnectomeClient

async def main():
    client = ConnectomeClient(
        url="ws://localhost:8085",
        user_id="my-user",
        user_name="My Bot",
        client_app="my-app",
    )

    def on_speech(msg):
        print(f"[speech] {msg['agentName']}: {msg['content']!r}")

    client.on("welcome", lambda m: client.list_streams())
    client.on("stream_list", lambda m: [client.join_stream(s["streamId"]) for s in m["streams"]])
    client.on("speech", on_speech)

    await client.connect()
    await asyncio.sleep(60)  # listen for a minute
    await client.disconnect()

asyncio.run(main())
```

## API parity with `@connectome/web-sdk`

| JS                                      | Python                                |
|-----------------------------------------|---------------------------------------|
| `new ConnectomeWebClient(config)`       | `ConnectomeClient(**config)`          |
| `client.connect()`                      | `await client.connect()`              |
| `client.disconnect()`                   | `await client.disconnect()`           |
| `client.isConnected()`                  | `client.is_connected()`               |
| `client.getSessionId()`                 | `client.session_id`                   |
| `client.getAgents()`                    | `client.agents`                       |
| `client.createStream(name?)`            | `client.create_stream(name=None)`     |
| `client.joinStream(sid)`                | `client.join_stream(sid)`             |
| `client.leaveStream(sid)`               | `client.leave_stream(sid)`            |
| `client.sendMessage(sid, c, mentions?)` | `client.send_message(sid, c, mentions=None)` |
| `client.sendTyping(sid)`                | `client.send_typing(sid)`             |
| `client.getHistory(sid, limit?)`        | `client.get_history(sid, limit=None)` |
| `client.listStreams()`                  | `client.list_streams()`               |
| `client.setAmbient(sid, c, target?)`    | `client.set_ambient(sid, c, target_agent_id=None)` |
| `client.on(event, listener)`            | `client.on(event, listener)`          |
| `client.off(event, listener)`           | `client.off(event, listener)`         |

Events fire identically: `welcome`, `agents`, `stream_created`, `stream_joined`,
`speech`, `user_message`, `typing`, `typing_stop`, `error`, `message_ack`,
`history`, `stream_list`, `connected`, `disconnected`, `reconnecting`.

Listeners can be either sync `def` or async `async def`. Async listeners are
scheduled on the running event loop.

## Differences from the JS SDK

- `await client.connect()` returns a coroutine (Python needs to spawn the recv
  task). The JS version is fire-and-forget; in Python we await once to install
  the background task.
- Action methods (`join_stream`, `send_message`, …) are sync fire-and-forget
  like their JS counterparts — they internally schedule the send onto the
  running event loop. Call them from async code only.

## Protocol compatibility

| This SDK version | Connectome web-axon | JavaScript SDK |
|------------------|---------------------|----------------|
| 1.0.x            | any                 | `@connectome/web-sdk` 1.0.x |

Major version pinned in lockstep with `@connectome/web-sdk` — same major =
same wire protocol.

## License

MIT. See [LICENSE](./LICENSE).

# WebSocket Security

## Description
WebSocket security depends on handshake authentication, browser Origin handling and authorization of individual messages. A successful protocol upgrade does not prove access to protected data or actions. WebSockets do not use the normal fetch CORS response-sharing protocol.

## Common Attack Vectors
- Cross-site WebSocket hijacking with ambient cookies
- Missing handshake and per-message authentication
- Room, channel and subscription authorization
- Session expiry and logout on long-lived connections
- Subprotocol negotiation and message schema validation
- Replay, ordering and binary/text frame differences

## Testing Approach
Use a local echo/chat fixture, a separate browser origin and two controlled users. Start with the read-only whoami or ping operation, then test private-channel boundaries. Verify cookie inclusion in the browser before claiming cross-site hijacking. Browser JavaScript cannot set an arbitrary Cookie, Authorization or Origin header for a WebSocket connection; proxy header mutations are separate controls.

Send only the small messages provided. For lifecycle tests, leave the socket open while expiring or revoking the session, then inspect protected messages. For binary validation, send a small UTF-8 encoded message as a binary frame; do not send oversized or malformed transport frames outside a dedicated protocol lab.

## Payloads
See `websocket-security-payloads.txt` for handshake fragments, JSON messages, browser snippets and lifecycle sequences. Adapt message types to the application's schema.

## Local Message Schema Check

Before testing injection or authorization over a socket, confirm the baseline: the server validates each message against its schema and a rejected message does not change state. The script below runs a loopback WebSocket server and client on `127.0.0.1` with one supported message type, `chat.post`, which needs `room` and `text`. It sends a valid message and one without `text`, then compares the replies and the server's stored posts. It implements the RFC 6455 handshake and text frames with the Python standard library only.

```python
import base64
import hashlib
import json
import os
import socket
import struct
import threading

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"  # RFC 6455 handshake constant
SCHEMA = {"chat.post": {"room": str, "text": str}}  # the one supported message type
posts = []  # server state


def send_frame(sock, text, mask):
    data = text.encode()
    head = bytes([0x81])  # FIN + text frame; payloads here stay under 126 bytes
    key = os.urandom(4) if mask else b""
    head += bytes([(0x80 if mask else 0) | len(data)]) + key
    if mask:
        data = bytes(b ^ key[i % 4] for i, b in enumerate(data))
    sock.sendall(head + data)


def recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("connection closed")
        buf += chunk
    return buf


def recv_frame(sock):
    b1, b2 = recv_exact(sock, 2)
    length, masked = b2 & 0x7F, b2 & 0x80
    key = recv_exact(sock, 4) if masked else b""
    data = recv_exact(sock, length)
    return bytes(b ^ key[i % 4] for i, b in enumerate(data)).decode() if masked else data.decode()


def validate(msg):
    fields = SCHEMA.get(msg.get("type"))
    if fields is None:
        return "unsupported type"
    for name, kind in fields.items():
        if not isinstance(msg.get(name), kind) or not msg[name]:
            return f"missing or invalid field: {name}"
    return None


def serve(listener):
    conn, _ = listener.accept()
    request = conn.recv(4096).decode()
    key = next(line.split(":", 1)[1].strip() for line in request.split("\r\n")
               if line.lower().startswith("sec-websocket-key:"))
    accept = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
    conn.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  f"Sec-WebSocket-Accept: {accept}\r\n\r\n").encode())
    while True:
        msg = json.loads(recv_frame(conn))
        if msg.get("type") == "bye":
            break
        error = validate(msg)
        if error:
            send_frame(conn, json.dumps({"type": "error", "code": "validation_error", "detail": error}), False)
        else:
            posts.append((msg["room"], msg["text"]))
            send_frame(conn, json.dumps({"type": "chat.ack", "id": len(posts)}), False)
    conn.close()


listener = socket.create_server(("127.0.0.1", 0))
threading.Thread(target=serve, args=(listener,), daemon=True).start()

client = socket.create_connection(listener.getsockname())
key = base64.b64encode(os.urandom(16)).decode()
client.sendall(("GET /chat HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
assert client.recv(4096).startswith(b"HTTP/1.1 101"), "handshake failed"


def ask(msg):
    send_frame(client, json.dumps(msg), True)
    return json.loads(recv_frame(client))


ok = ask({"type": "chat.post", "room": "lab-room", "text": "synthetic hello"})
assert ok == {"type": "chat.ack", "id": 1} and posts == [("lab-room", "synthetic hello")], ok

bad = ask({"type": "chat.post", "room": "lab-room"})
assert bad == {"type": "error", "code": "validation_error", "detail": "missing or invalid field: text"}, bad
assert posts == [("lab-room", "synthetic hello")], "a rejected message must not change server state"

send_frame(client, json.dumps({"type": "bye"}), True)
client.close()
print("valid chat.post:", ok)
print("missing text:", bad)
print("server state after both:", posts)
```

A passing run prints the following and exits with status 0:

```text
valid chat.post: {'type': 'chat.ack', 'id': 1}
missing text: {'type': 'error', 'code': 'validation_error', 'detail': 'missing or invalid field: text'}
server state after both: [('lab-room', 'synthetic hello')]
```

Any other result raises an `AssertionError`, for example if the invalid message is acknowledged or is stored before validation. To check your own server, send the same two messages over an authenticated test connection and compare the replies and the stored state.

## References
- [OWASP WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
- [WebSocket Protocol, RFC 6455](https://www.rfc-editor.org/rfc/rfc6455)

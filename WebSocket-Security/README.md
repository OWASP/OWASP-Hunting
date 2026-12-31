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

## Remediation

### 1. **Use WSS and a Modern Protocol Configuration**
- Use `wss://` only, never unencrypted `ws://` in production
- Support only RFC 6455 and drop legacy WebSocket protocol versions
- Disable `permessage-deflate` compression unless it is needed, because compression combined with secret data can leak information
- Configure proxies, load balancers and CDNs to pass WebSocket upgrades correctly and to use suitable timeouts for long-lived connections

### 2. **Validate the Origin on Every Handshake**
- Check the `Origin` header on each handshake against an explicit allowlist of trusted origins. Browsers set this header and page scripts cannot override it
- Use an allowlist, not a denylist. Avoid wildcards and substring matching, which are error-prone
- Do not let an `Origin` check function simply return `true`

### 3. **Defend Against Cross-Site WebSocket Hijacking**
- Browsers send cookies in the handshake, so a malicious site can open a WebSocket as the logged-in user unless the server checks the origin
- Use `SameSite` cookies (`Lax` or `Strict`) to strengthen the defense
- Where the application already uses CSRF protection, include CSRF tokens in the handshake

### 4. **Authenticate the Connection**
- WebSockets have no built-in authentication, so authenticate the handshake or the first message explicitly
- For browser clients using tokens, prefer sending the token in the first message over WSS. Avoid putting tokens in URL query strings, where they can leak into access logs
- Until authentication succeeds, accept only the authentication message and send no protected data. Close the connection on failure or timeout, and limit unauthenticated connections
- Rotate tokens on long-lived connections

### 5. **Authorize Every Message and Subscription**
- An open connection does not mean unlimited access. Check authorization for each action and for each room, channel or subscription, on the server

### 6. **End Connections When Sessions End**
- Validate sessions on the server for long-running connections, and close the WebSocket when the session expires
- Close all of a user's WebSocket connections immediately on logout. Keep a mapping of sessions to open connections so this is possible

### 7. **Validate Message Structure and Content**
- Validate every message against a schema with allowlists, and set message size limits
- Use `JSON.parse()` instead of `eval()` for JSON, and use safe deserialization for formats such as protobuf or MessagePack
- Verify binary file types by their signature rather than the declared content type
- Include timestamps or nonces and reject duplicates to prevent replay of old messages
- Apply the usual injection controls (output encoding, parameterized queries) to data that came through the socket

### 8. **Protect Against Resource Exhaustion**
- Limit total connections and connections per user, or per IP address where users cannot be identified
- Set maximum message sizes (typically 64 KB or less), apply message rate limits, and close idle or dead connections with idle timeouts and heartbeat pings
- Use backpressure so that fast senders cannot exhaust server memory

### 9. **Log and Monitor, and Keep Libraries Updated**
- HTTP access logs only show the upgrade request, so log connection, authentication, authorization and validation events, rate-limit triggers and abnormal disconnects, with the user, IP address and origin
- Do not log complete message contents, tokens, session IDs or personal data
- Keep WebSocket libraries and frameworks updated, and review whether your WAF inspects traffic after the handshake

### 10. **Avoid Tunneling Sensitive Services**
- Avoid tunneling TCP services such as SSH through WebSockets. If it is necessary, add separate authentication and access controls

**Related OWASP cheat sheets:** [WebSocket Security](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html), [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [Transport Layer Security](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) and [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html). See also [CWE-1385: Missing Origin Validation in WebSockets](https://cwe.mitre.org/data/definitions/1385.html).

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
- [OWASP WSTG-CLNT-10: Testing WebSockets](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/11-Client-side_Testing/10-Testing_WebSockets/)
- [OWASP WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
- [WebSocket Protocol, RFC 6455](https://www.rfc-editor.org/rfc/rfc6455)

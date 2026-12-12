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

## References
- [OWASP WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
- [WebSocket Protocol, RFC 6455](https://www.rfc-editor.org/rfc/rfc6455)

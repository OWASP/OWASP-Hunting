# Session Management

## Description
Session management binds browser state and tokens to an authenticated identity over time. Testing must cover rotation, expiry, logout, recovery, privilege changes and refresh-token reuse rather than only token shape.

## Common Attack Vectors
- Session fixation across authentication and step-up
- Logout and global revocation
- Idle versus absolute expiry
- Refresh-token rotation and reuse
- Concurrent sessions and device removal
- Cookie scope, duplicate names and transport precedence
- Recovery, password change and privilege transitions

## Testing Approach
Use two browser profiles and locally issued test sessions. Capture token identifiers privately and compare rotation without committing real values. The payload file contains placeholders, endpoint templates and sequences; it is not a password list. Use the fixture clock to test expiry instead of waiting or generating traffic.

Verify authorization through a fresh server request after every lifecycle event. Browser back navigation and cached content do not prove a revoked server session still works. Immediate access-token invalidation is deployment-dependent: document the promised revocation policy and distinguish short-lived stateless access tokens from server sessions and refresh tokens. Treat cookie flags as controls whose actual consequences need browser validation.

## Payloads
See `session-management-payloads.txt` for lifecycle sequences, token-placement controls and harmless preference requests. Use OAuth-OIDC for flow binding and JWT-Vulnerabilities for signed claim validation.

## Local Cookie Attribute Check

Before testing fixation, expiry or revocation, confirm the baseline: the login cookie carries the configured attributes and logout ends the session on the server. The script below starts a demo login on `127.0.0.1` with a synthetic `demo` account, logs in, and checks that the issued cookie has `Secure`, `HttpOnly`, `SameSite=Lax` and `Path=/`. It then logs out and sends the old session id again. It uses only the Python standard library and keeps sessions in memory.

```python
import http.client
import http.cookies
import http.server
import secrets
import threading

COOKIE = "session_lab"
DEMO_USER, DEMO_PASSWORD = "demo", "demo-only-password"  # synthetic test account
EXPECTED = {"secure": True, "httponly": True, "samesite": "Lax", "path": "/"}
sessions = {}  # session id -> user, held only in this process


class Lab(http.server.BaseHTTPRequestHandler):
    def session(self):
        jar = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
        return jar[COOKIE].value if COOKIE in jar else None

    def reply(self, status, body, cookie=None):
        self.send_response(status)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        if self.path == "/login":
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            if body != f"{DEMO_USER}:{DEMO_PASSWORD}":
                return self.reply(401, "bad login")
            sid = secrets.token_urlsafe(16)
            sessions[sid] = DEMO_USER
            return self.reply(200, "ok", f"{COOKIE}={sid}; Path=/; Secure; HttpOnly; SameSite=Lax")
        if self.path == "/logout":
            sessions.pop(self.session(), None)
            return self.reply(200, "bye", f"{COOKIE}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax")
        self.reply(404, "")

    def do_GET(self):
        user = sessions.get(self.session())
        self.reply(200, user) if user else self.reply(401, "no session")

    def log_message(self, *args):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Lab)
threading.Thread(target=server.serve_forever, daemon=True).start()


def call(method, path, body=None, sid=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
    headers = {"Cookie": f"{COOKIE}={sid}"} if sid else {}
    conn.request(method, path, body=body, headers=headers)
    resp = conn.getresponse()
    return resp.status, resp.getheader("Set-Cookie"), resp.read().decode()


status, set_cookie, _ = call("POST", "/login", f"{DEMO_USER}:{DEMO_PASSWORD}")
assert status == 200, status
morsel = http.cookies.SimpleCookie(set_cookie)[COOKIE]
attrs = {key: morsel[key] for key in EXPECTED}
assert attrs == EXPECTED, f"cookie attributes {attrs} != {EXPECTED}"
sid = morsel.value

assert call("GET", "/whoami", sid=sid)[0] == 200, "session should work before logout"
status, cleared, _ = call("POST", "/logout", sid=sid)
assert status == 200 and "Max-Age=0" in cleared, cleared
assert call("GET", "/whoami", sid=sid)[0] == 401, "old session id must be rejected after logout"

server.shutdown()
print("Set-Cookie:", set_cookie.replace(sid, "<session id>"))
print("attributes OK:", attrs)
print("logout OK: the old session id now gets 401")
```

A passing run prints the cookie with the session id masked and exits with status 0:

```text
Set-Cookie: session_lab=<session id>; Path=/; Secure; HttpOnly; SameSite=Lax
attributes OK: {'secure': True, 'httponly': True, 'samesite': 'Lax', 'path': '/'}
logout OK: the old session id now gets 401
```

Any other result raises an `AssertionError` naming the check that failed, for example a cookie issued with `SameSite=None`, or a logout that clears the browser cookie but leaves the session valid on the server. To check your own configuration, change `EXPECTED` and the `Set-Cookie` line to match it. The demo server speaks plain HTTP, so `Secure` is checked as a header attribute here; confirm in a browser that the real application only sends the cookie over HTTPS.

## References
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)

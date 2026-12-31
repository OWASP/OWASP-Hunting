# Cross-Site Request Forgery (CSRF)

## Description
CSRF occurs when a browser sends ambient credentials with a cross-site request and the application accepts an unauthorized state change. CORS response readability is not required for a CSRF attack.

## Common Attack Vectors
- HTML forms and state-changing GET endpoints
- Missing, reused or incorrectly session-bound CSRF tokens
- Login CSRF and account-linking flows
- Simple content types accepted by JSON endpoints
- Origin/Referer validation and SameSite cookie behavior
- Method overrides and double-submit cookie implementations

## Testing Approach
Use two controlled accounts and a separate test origin. Start with a harmless profile-preference change and verify persisted state in a fresh authenticated read. Run browser fixtures from the separate origin; a proxy replay does not establish that a browser will send the same cookies or headers. Check SameSite and third-party cookie behavior in the browser under test. Origin and Referer header fragments are proxy controls; JavaScript cannot freely set these forbidden headers.

Capture a valid request first, then omit or mutate its CSRF defenses individually. A missing token is a finding only when an unauthorized browser-triggered action succeeds. For double-submit cookies, separately assess whether an attacker can set the cookie used in the comparison. Never change recovery addresses, passwords or real payment details.

## Remediation

### 1. **Use the Framework's CSRF Protection**
- Turn on the built-in CSRF protection of your framework for every state-changing route, and check that it covers APIs and non-form handlers too
- Keep `GET`, `HEAD` and `OPTIONS` free of state changes

### 2. **Use Synchronizer Tokens Bound to the Session**
- Issue an unpredictable token per session (or per request), store it on the server, send it in a hidden form field or request header, and compare it on every state-changing request
- Reject requests with a missing or wrong token, and compare tokens in constant time
- Never put CSRF tokens in URLs, where they leak through logs and the `Referer` header

### 3. **Sign Double-Submit Cookies if You Use Them**
- If the application cannot keep server-side state, use the signed double-submit pattern: bind the token to the session with an HMAC, rather than comparing a plain cookie with a plain parameter
- Use the `__Host-` cookie prefix so a subdomain cannot set or overwrite the token cookie

### 4. **Check the Request Source**
- Use Fetch Metadata headers (`Sec-Fetch-Site`) to reject cross-site state-changing requests, and fall back to strict `Origin` or `Referer` checks against your own origins when they are missing
- For JSON APIs, require a custom request header or `Content-Type: application/json` and reject simple content types (`text/plain`, `application/x-www-form-urlencoded`, `multipart/form-data`), so a cross-site form cannot send the request without a preflight

### 5. **Set SameSite on Session Cookies**
- Set `SameSite=Lax` or `Strict` on session cookies as defense in depth, not as the only protection
- Remember that same-site subdomains and top-level `GET` navigations are not blocked by `Lax`

### 6. **Cover Login, Logout and Sensitive Actions**
- Protect the login form and account-linking flows against login CSRF with a pre-session token
- Disable method overrides (such as `_method` or `X-HTTP-Method-Override`) unless they are also protected
- Ask for re-authentication or a one-time code before high-risk changes such as email, password or payment details

**Related OWASP cheat sheets:** [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) and [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). See also [MDN: Fetch metadata request headers](https://developer.mozilla.org/en-US/docs/Glossary/Fetch_metadata_request_header).

## Payloads
See `csrf-payloads.txt` for browser HTML fixtures, token mutations, content-type variants and request sequences. Adapt endpoint names and test account values; these are independent cases, not one HTML document or a universal wordlist.

## Local Form Token Check

Before testing bypasses, confirm the baseline: a state-changing form only works with the token issued to that session. The script below starts a demo application on `127.0.0.1` with two synthetic sessions. Each session gets its own CSRF token in a hidden form field, and a harmless preference (`theme`) can be changed with a POST. It uses only the Python standard library and keeps sessions in memory.

```python
import hmac
import http.client
import http.server
import secrets
import threading
import urllib.parse

sessions = {}  # session id -> {"csrf": token, "theme": preference}


class Lab(http.server.BaseHTTPRequestHandler):
    def session(self):
        cookie = self.headers.get("Cookie", "")
        return sessions.get(cookie.removeprefix("sid="))

    def reply(self, status, body, cookie=None):
        self.send_response(status)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        if self.path == "/login":  # demo login: new session with its own token
            sid = secrets.token_urlsafe(16)
            sessions[sid] = {"csrf": secrets.token_urlsafe(32), "theme": "light"}
            return self.reply(200, "ok", f"sid={sid}; Path=/; HttpOnly; SameSite=Lax")
        s = self.session()
        if not s:
            return self.reply(401, "no session")
        if self.path == "/preferences":  # the form carries the session's token
            return self.reply(200, f'<input type="hidden" name="csrf" value="{s["csrf"]}">')
        if self.path == "/theme":
            return self.reply(200, s["theme"])
        self.reply(404, "")

    def do_POST(self):
        s = self.session()
        form = urllib.parse.parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        sent = form.get("csrf", [""])[0]
        if not s or not hmac.compare_digest(sent, s["csrf"]):
            return self.reply(403, "invalid or missing CSRF token")
        s["theme"] = form["theme"][0]
        self.reply(200, "saved")

    def log_message(self, *args):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Lab)
threading.Thread(target=server.serve_forever, daemon=True).start()


def call(method, path, sid=None, form=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
    body = urllib.parse.urlencode(form) if form is not None else None
    headers = {"Cookie": f"sid={sid}"} if sid else {}
    if body is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    conn.request(method, path, body=body, headers=headers)
    resp = conn.getresponse()
    return resp.status, resp.getheader("Set-Cookie"), resp.read().decode()


def login():
    return call("GET", "/login")[1].split(";")[0].removeprefix("sid=")


def token(sid):
    return call("GET", "/preferences", sid)[2].split('value="')[1].split('"')[0]


sid_a, sid_b = login(), login()

assert call("POST", "/preferences", sid_a, {"theme": "dark"})[0] == 403, "missing token must be rejected"
assert call("GET", "/theme", sid_a)[2] == "light", "preference must be unchanged"

assert call("POST", "/preferences", sid_a, {"theme": "dark", "csrf": token(sid_b)})[0] == 403, \
    "a token from another session must be rejected"
assert call("GET", "/theme", sid_a)[2] == "light", "preference must be unchanged"

assert call("POST", "/preferences", sid_a, {"theme": "dark", "csrf": token(sid_a)})[0] == 200
assert call("GET", "/theme", sid_a)[2] == "dark", "issued token allows the update"

server.shutdown()
print("missing token: 403, theme still light")
print("token from another session: 403, theme still light")
print("issued token: 200, theme now dark")
```

A passing run prints the following and exits with status 0:

```text
missing token: 403, theme still light
token from another session: 403, theme still light
issued token: 200, theme now dark
```

Any other result raises an `AssertionError`, for example if a POST without a token, or with the token from another session, changes the theme. The token is compared with `hmac.compare_digest`. To check your own application, send the same three requests to its form endpoint and compare the stored preference after each one.

## References
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
- [OWASP Top 10:2021 A01 Broken Access Control](https://owasp.org/Top10/2021/A01_2021-Broken_Access_Control/)
- [CWE-352: Cross-Site Request Forgery (CSRF)](https://cwe.mitre.org/data/definitions/352.html)

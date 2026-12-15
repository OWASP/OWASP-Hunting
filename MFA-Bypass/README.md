# Multi-Factor Authentication (2FA/MFA) Bypass

## Description
Multi-factor authentication fails when the second factor is not enforced consistently, can be guessed or reused, or can be skipped by changing state, endpoints or client-side values. Most real bypasses are logic flaws around the verification step (the code check itself is usually sound): the session is already usable before the code is checked, the verification endpoint is not rate limited, or a recovery or alternate login path skips the factor entirely.

## Common Attack Vectors
- Direct navigation to post-login pages or API endpoints with a half-authenticated (password-only) session
- Response manipulation: the client trusts a `success`, `mfa_required` or status value
- Missing or weak rate limiting on the code verification and resend endpoints
- Predictable, reusable, long-lived or non-session-bound codes; the code is returned in the response
- Alternate paths that skip the factor: OAuth/SSO login, API keys, legacy or mobile endpoints, password reset, account recovery and "remember this device"
- Race conditions on verification and on enrolment
- Backup and recovery codes without limits; factor enrolment or removal without re-authentication
- Downgrade between factors (WebAuthn to SMS, TOTP to email)

## Testing Approach
Use two accounts you own. Log in with the password only and record which endpoints already work before the second factor is accepted. Then test the verification endpoint: wrong, empty, repeated, previously used and expired codes; array and object values; and whether failures are counted per account, per session and per IP. Compare the web, mobile and API entry points, and any SSO or reset flow, for the same account. Do not brute-force codes against accounts you do not own, and stop as soon as a bypass is proven.

## Remediation

### 1. **Enforce MFA on Every Path to an Authenticated Session**
- Treat a user as authenticated only after the server has verified every required factor. Do not give a password-only session access to protected pages or APIs
- Require MFA on all the ways to authenticate, including separate login APIs, mobile applications and legacy endpoints. A common gap is an API or mobile login that skips the second factor
- Disable legacy authentication protocols and endpoints that cannot enforce MFA consistently
- Also require MFA, or an equivalent re-verification, for sensitive actions such as changing the password or email address, disabling MFA and elevating to an administrative session

### 2. **Handle One-Time Passwords Like Authentication Secrets**
- Give OTPs a short time-to-live, make them single-use, invalidate them on successful verification, and apply strict attempt limits
- Generate OTPs with a cryptographically secure random number generator, consider 8 digits or more where usability allows, and on "resend" create a new OTP that replaces the old one
- Do not log OTP values and do not store them in long-term plaintext. Hash OTPs the server generates and sends
- Store TOTP seeds encrypted with a key held in an HSM or key management service, never return the seed to the client after enrollment, and have the user enroll a new seed if one may have been exposed

### 3. **Limit Attempts on Verification and Resend**
- Apply strict limits to code verification attempts, and cap resend and push requests, so codes cannot be guessed and users cannot be flooded with prompts
- Monitor for anomalous activity such as many prompts in a short period or sudden changes of MFA method

### 4. **Secure Recovery and Reset**
- Make recovery no weaker than normal authentication. A reset path must not give an attacker a way to bypass MFA
- Use methods such as single-use recovery codes issued at setup, several enrolled factors, a one-use code sent to the registered address, or a rigorous identity check by support
- Do not use security questions as an authentication factor

### 5. **Protect Enrollment and Changes to Factors**
- Require reauthentication with an existing enrolled factor before any change to MFA factors, and do not rely only on the active session, which may have been hijacked
- Notify the user through an out-of-band channel, such as email, whenever an MFA factor is changed
- Consider delays or step-up verification for high-value accounts

### 6. **Prevent Downgrade and Fallback**
- Do not allow fallback from a phishing-resistant authenticator to a lower-assurance method unless a documented policy requires it
- Avoid SMS and voice codes for applications that hold personal data or carry financial risk. Where SMS is the only option, document the risk acceptance and apply per-account rate limits and monitoring
- Follow OAuth 2.0 Security Best Current Practice (RFC 9700) so OAuth flows cannot be used to skip or downgrade the factor. See the OAuth-OIDC category

### 7. **Prefer Phishing-Resistant Factors**
- Prefer FIDO2/WebAuthn and passkeys, which bind authentication to the legitimate origin and resist phishing, push-notification fatigue and reverse-proxy phishing
- When using passkeys as MFA, require user verification and validate the user-verification flag on the server
- For push authentication, use number matching so users cannot approve a request blindly
- Prefer hardware-backed, non-exportable keys for device binding

### 8. **Alert the User and Detect Abuse**
- When a second factor fails after a correct password, offer another factor or a reset, notify the user with the time, browser and location of the attempt, and encourage a password change if it was not them
- Monitor for impossible travel, new networks and unexpected phone number or device changes

**Related OWASP cheat sheets:** [Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Passkey Security](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html), [Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) and [OAuth 2.0 Protocol](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html). See also [CWE-308](https://cwe.mitre.org/data/definitions/308.html).

## Payloads
See `mfa-bypass-payloads.txt` for parameter variants, response edits, state and endpoint tests, race fixtures and recovery-flow checks. Replace endpoint names and parameter names with the target's.

## Local MFA Enrollment State Check

Before testing bypasses, confirm the baseline: a session counts as verified only after the second factor is checked, enrolling a factor does not verify the session, and sign-out clears the verified state. The script below starts a demo login on `127.0.0.1` with a synthetic `demo` account and a mocked second-factor provider (an in-memory enrollment set and one fixed placeholder code). It logs in, enrolls, verifies, signs out and logs in again, and checks `/account` after each step. It uses only the Python standard library and keeps sessions in memory.

```python
import http.client
import http.cookies
import http.server
import secrets
import threading

COOKIE = "session_lab"
DEMO_USER, DEMO_PASSWORD = "demo", "demo-only-password"  # synthetic test account
sessions = {}  # session id -> {"user": ..., "mfa_verified": bool}, held only in this process


MOCK_CODE = "000000"  # placeholder accepted by the mocked provider, not a real one-time code
enrolled = set()  # mocked second-factor provider: users with an enrolled factor


class Lab(http.server.BaseHTTPRequestHandler):
    def state(self):
        jar = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
        sid = jar[COOKIE].value if COOKIE in jar else None
        return sid, sessions.get(sid)

    def reply(self, status, body, cookie=None):
        self.send_response(status)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        sid, state = self.state()
        if self.path == "/login":
            if body != f"{DEMO_USER}:{DEMO_PASSWORD}":
                return self.reply(401, "bad login")
            sid = secrets.token_urlsafe(16)
            sessions[sid] = {"user": DEMO_USER, "mfa_verified": False}
            return self.reply(200, "password ok", f"{COOKIE}={sid}; Path=/; HttpOnly; SameSite=Lax")
        if state is None:
            return self.reply(401, "no session")
        if self.path == "/mfa/enroll":
            enrolled.add(state["user"])  # enrollment only: the session stays unverified
            return self.reply(200, "enrolled")
        if self.path == "/mfa/verify":
            if state["user"] not in enrolled or body != MOCK_CODE:
                return self.reply(401, "wrong code")
            state["mfa_verified"] = True
            return self.reply(200, "verified")
        if self.path == "/logout":
            sessions.pop(sid, None)  # drops the session and its verified state on the server
            return self.reply(200, "bye", f"{COOKIE}=; Path=/; Max-Age=0")
        self.reply(404, "")

    def do_GET(self):  # /account needs a session that passed the second factor
        _, state = self.state()
        if state is None:
            return self.reply(401, "no session")
        self.reply(200, state["user"]) if state["mfa_verified"] else self.reply(403, "mfa required")

    def log_message(self, *args):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Lab)
threading.Thread(target=server.serve_forever, daemon=True).start()


def call(method, path, body="", sid=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
    conn.request(method, path, body=body, headers={"Cookie": f"{COOKIE}={sid}"} if sid else {})
    resp = conn.getresponse()
    return resp.status, resp.getheader("Set-Cookie"), resp.read().decode()


def login():
    status, set_cookie, _ = call("POST", "/login", f"{DEMO_USER}:{DEMO_PASSWORD}")
    assert status == 200, status
    return http.cookies.SimpleCookie(set_cookie)[COOKIE].value


def account(sid, expected, step):
    status = call("GET", "/account", sid=sid)[0]
    assert status == expected, f"{step}: /account returned {status}, expected {expected}"
    print(f"{step:<28} /account -> {status}")


sid = login()
account(sid, 403, "password only")
call("POST", "/mfa/enroll", sid=sid)
account(sid, 403, "after enrollment")
assert call("POST", "/mfa/verify", MOCK_CODE, sid=sid)[0] == 200
account(sid, 200, "after verification")
call("POST", "/logout", sid=sid)
account(sid, 401, "old session after sign-out")
account(login(), 403, "new login")
server.shutdown()
```

A passing run prints the following and exits with status 0:

```text
password only                /account -> 403
after enrollment             /account -> 403
after verification           /account -> 200
old session after sign-out   /account -> 401
new login                    /account -> 403
```

Any other result raises an `AssertionError` naming the step, for example if `/mfa/enroll` sets `mfa_verified`, or if `/logout` only clears the browser cookie and the old session id still reaches `/account`. To check your own application, run the same sequence with a test account and a test factor: request a protected page after each step and compare the status codes with the run above.

## References
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP WSTG: Testing Multi-Factor Authentication](https://owasp.org/www-project-web-security-testing-guide/)
- [CWE-308: Use of Single-factor Authentication](https://cwe.mitre.org/data/definitions/308.html)
- [OWASP Top 10:2021 A07 Identification and Authentication Failures](https://owasp.org/Top10/2021/A07_2021-Identification_and_Authentication_Failures/)

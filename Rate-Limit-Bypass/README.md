# Rate-Limit, Brute-Force and CAPTCHA Bypass

## Description
Rate limiting, account lockout and CAPTCHA protect login, reset, verification, search and expensive API endpoints from brute force, enumeration and abuse. They are weak when the limit key is attacker-controlled (client IP headers, account identifier spelling), when the same action is reachable through several routes, or when the counter resets unexpectedly. This category lists the variations used to test whether the limit really holds.

## Common Attack Vectors
- Client-IP headers trusted for the limit key (`X-Forwarded-For` and similar)
- Endpoint aliases: path case, trailing characters, encodings and API versions that map to the same handler but a different counter
- Parameter noise and account-identifier variants: email case, plus-addressing, whitespace and Unicode forms
- Counter resets by a successful login, a password change or a new session
- Batching inside one request: GraphQL aliases, JSON arrays, multi-part bodies
- Concurrent requests that all pass the check before the counter increments
- CAPTCHA parameters that can be omitted, reused, replayed or set to a fixed value; a CAPTCHA enforced on the web form but not on the API
- Limits applied per node and not globally

## Testing Approach
Establish the baseline: how many failed attempts are accepted, what the block response looks like, and how long it lasts. Then change one variable at a time (header, path, case, method, content type) and see whether the counter restarts. Use test accounts and a small cap; the goal is to show that the limit can be evaded, not to attack real accounts or exhaust a service. For CAPTCHA, test removal, reuse, empty and stale tokens, and whether an alternative client or endpoint skips it.

## Remediation

### 1. **Use the Right Limit Keys**
- Apply rate limits at several keys, not only the client IP: per IP as a coarse floor, per endpoint, and per account or identity. The login endpoint deserves a tighter limit than the home page
- For login, use two independent buckets that must both be under their thresholds: one per username, which protects a targeted account from a distributed attack, and one per IP (or IP and network), which limits sweeps that try one password per account
- Do not key one bucket on the combination of IP and username, because that creates a separate bucket per pair and lets one IP try the threshold against unlimited usernames before any limit fires
- Use a token-bucket or sliding-window algorithm, and avoid fixed-window counters because they allow bursts at the window boundary
- Associate failed-login counters with the account itself, not only with the source IP address, so spreading attempts over many addresses does not avoid the limit

### 2. **Do Not Trust Client-Supplied IP Headers**
- Client-chosen headers such as `Forwarded` and `X-Forwarded-*` must not decide the limit key. Use them only when they come from your own proxies, and have the proxy at the edge remove any that arrive from clients

### 3. **Count Operations, Not Just Requests**
- A limit that counts raw HTTP requests can be bypassed when many operations travel in one request. GraphQL batching is the known example: it allows brute force of passwords, one-time codes and session tokens, and enumeration of objects, in very few network requests
- Enforce limits in application code on the number of objects or operations requested, prevent batching for sensitive objects such as usernames, emails, passwords, OTPs and session tokens, and limit how many operations can run in one request

### 4. **Treat Account Identifiers Consistently**
- Decide how identifiers are canonicalized and compared, for example email case and Unicode forms, and apply the same policy in registration, login, reset and recovery, so variants of one identifier share one counter

### 5. **Apply the Same Protection on Every Entry Point**
- Enforce the same limits and challenges on the web form, the API and the mobile application. A common gap is a separate API or mobile login that skips a control that the web form has
- Layer the defense: edge controls such as a CDN or WAF, plus session-aware and identity-bound limits in the application. Do not rely on a single edge product

### 6. **Design Lockout and Responses Carefully**
- Choose the lockout threshold, observation window and duration deliberately. Consider exponentially increasing lockout durations, and design lockout so it cannot be abused to deny service to other users
- When a limit is hit, return a generic `429 Too Many Requests`. Avoid `Retry-After` values precise enough to schedule retries against, and do not reveal which limit fired or how many attempts remain
- Prefer a graduated response to hard-blocking on the first signal, which gives attackers a clean signal to iterate against

### 7. **Use CAPTCHA and Challenges Correctly**
- Treat visible CAPTCHAs as a last-resort step-up, not a primary defense. They can be solved by machine learning and by human solving services, and showing one on every login attempt harms usability
- Validate every challenge token on the server, require a success result, and check the expected host name and action. Reject unknown, expired and already-used tokens and prevent concurrent reuse
- Keep challenge parameters, difficulty and expiry under server control, and do not accept a CAPTCHA parameter that the client can omit or set to a fixed value
- Consider stronger signals, such as breached-password checks, multi-factor authentication on suspicious patterns, and WebAuthn for high-value flows

### 8. **Log and Monitor Limit Decisions**
- Log decisions together with the signals behind them, and build dashboards that show anomalies. Rules you cannot see are rules you cannot tune

**Related OWASP cheat sheets:** [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Bot Management and Anti-Automation](https://cheatsheetseries.owasp.org/cheatsheets/Bot_Management_and_Anti-Automation_Cheat_Sheet.html), [Credential Stuffing Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html), [Denial of Service](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html), [GraphQL](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html), [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [Email Validation and Verification](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html) and [Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html). See also [CWE-307: Improper Restriction of Excessive Authentication Attempts](https://cwe.mitre.org/data/definitions/307.html).

## Payloads
See `rate-limit-bypass-payloads.txt` for header, path, identifier, batching and CAPTCHA tests. Replace example hosts and parameter names with the target's.

## Local Limiter Window Check

Before testing bypasses, confirm the baseline: the limiter allows the configured quota, rejects the next request, and frees the quota exactly at the documented reset time. The script below runs a fixed-window limiter (3 requests per 60 seconds) against a fake clock, so the check is instant and sends no traffic. It also checks that another client has its own quota and that `Retry-After` counts down to the reset. It uses only the Python standard library.

```python
QUOTA, WINDOW = 3, 60  # 3 requests per 60-second fixed window


class FakeClock:
    def __init__(self, now=1_000.0):
        self.now = now

    def advance(self, seconds):
        self.now += seconds


class FixedWindowLimiter:
    def __init__(self, clock):
        self.clock = clock
        self.windows = {}  # client id -> (window start, count)

    def check(self, client):
        now = self.clock.now
        start, count = self.windows.get(client, (now, 0))
        if now >= start + WINDOW:
            start, count = now, 0
        if count >= QUOTA:
            return 429, int(start + WINDOW - now)  # status, Retry-After seconds
        self.windows[client] = (start, count + 1)
        return 200, None


clock = FakeClock()
limiter = FixedWindowLimiter(clock)

results = [limiter.check("client-a")[0] for _ in range(QUOTA)]
assert results == [200] * QUOTA, results
status, retry_after = limiter.check("client-a")
assert (status, retry_after) == (429, WINDOW), (status, retry_after)
assert limiter.check("client-b")[0] == 200, "another client has its own quota"

clock.advance(WINDOW - 1)
status, retry_after = limiter.check("client-a")
assert (status, retry_after) == (429, 1), "still limited one second before the reset"

clock.advance(1)
assert limiter.check("client-a")[0] == 200, "quota is available again at the reset time"

print(f"within quota: {results}")
print(f"request {QUOTA + 1}: 429, Retry-After {WINDOW}")
print("1 s before reset: 429, Retry-After 1")
print("at reset: 200")
```

A passing run prints the following and exits with status 0:

```text
within quota: [200, 200, 200]
request 4: 429, Retry-After 60
1 s before reset: 429, Retry-After 1
at reset: 200
```

Any other result raises an `AssertionError`, for example if a fourth request is allowed, or if the quota is still exhausted at the reset time. To check your own limiter, inject or mock its clock in the same way and replace `QUOTA` and `WINDOW` with its configured values.

## References
- [OWASP API Security Top 10: Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/)
- [OWASP Blocking Brute Force Attacks](https://owasp.org/www-community/controls/Blocking_Brute_Force_Attacks)
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)

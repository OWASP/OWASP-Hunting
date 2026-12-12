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

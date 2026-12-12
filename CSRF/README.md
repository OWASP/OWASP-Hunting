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

## References
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)

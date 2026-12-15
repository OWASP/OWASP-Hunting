# Cross-Site Leaks (XS-Leaks)

## Description
XS-Leaks infer otherwise unreadable cross-origin state through observable browser behavior such as load events, timing, framing and window relationships. The leak must distinguish a protected state, not merely identify that a URL exists.

## Common Attack Vectors
- Resource load/error differences
- Cache and response timing differences
- Frame counts and window references
- Cross-origin framing and navigation behavior
- Redirect-dependent state differences
- Origin isolation and resource embedding policy gaps

## Testing Approach
Build a controlled target with two known states containing synthetic data and a separate probe origin. Use the same browser/version, network conditions and cookie policy for both controls. Repeat small, bounded samples, randomize state order and compare distributions before attributing a timing difference to secret state. Most snippets below are independent fixtures, not universally working leaks.

Browser restrictions may suppress events, timing details, cookies or frame access. That is a valid negative result. Resource Timing fields require the relevant Timing-Allow-Origin permissions; missing detail is not evidence of secret data. Do not use CORS access to read a response and call that an XS-Leak. Demonstrate the protected inference without reading the response body.

## Payloads
See `xs-leaks-payloads.txt` for browser snippets and test sequences. Replace the local fixture routes and select one probe at a time. Window creation may require a user gesture. Console output uses synthetic markers only.

## Remediation

No single browser header blocks every XS-Leak vector. Apply the isolation policies below together on authenticated and state-dependent routes so cross-origin observers cannot distinguish protected application states.

### 1. **Reject Unexpected Cross-Site Requests with Fetch Metadata**
- Inspect the `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` headers on sensitive endpoints and reject `cross-site` subresource, frame, and script requests unless explicitly intended for public sharing
- Allow `same-origin` and `same-site` (only when sibling subdomains are equally trusted) requests, and restrict top-level navigations (`Sec-Fetch-Mode: navigate`) to safe routes without secret side effects

### 2. **Restrict Cross-Origin Resource Embedding (`Cross-Origin-Resource-Policy`)**
- Set `Cross-Origin-Resource-Policy: same-origin` on authenticated endpoints, user-specific assets, and JSON/HTML responses so browsers block cross-origin `<img>`, `<script>`, `<link rel="stylesheet">`, and `no-cors` fetches before load or error events can fire
- Use `same-site` only when trusted sibling subdomains must embed the resource

### 3. **Prevent Cross-Origin Framing (`frame-ancestors`)**
- Send `Content-Security-Policy: frame-ancestors 'none'` (or restrict to an explicit list of trusted origins) alongside `X-Frame-Options: DENY` on pages that depend on user state
- Blocking framing prevents observers from inferring page state through `iframe` `onload` events, `window.length` frame counts, or scrolling and layout side channels

### 4. **Isolate Browsing Contexts (`Cross-Origin-Opener-Policy`)**
- Send `Cross-Origin-Opener-Policy: same-origin` on authenticated pages to sever opener relationships with cross-origin tabs created via `window.open()`
- Combining `COOP: same-origin` with `frame-ancestors 'none'` prevents cross-origin observers from inspecting `window.closed`, frame counts, or navigation timing on popup windows

### 5. **Scope Session Cookies with `SameSite`**
- Configure authentication and session cookies with `SameSite=Lax` (or `SameSite=Strict` where cross-site top-level link login preservation is not needed), plus `Secure` and `HttpOnly`
- Ensure sensitive state changes and state-dependent queries are never performed over `GET` navigations that still carry `SameSite=Lax` cookies

### 6. **Disable MIME Sniffing and Sensitive Caching**
- Always send an accurate `Content-Type` paired with `X-Content-Type-Options: nosniff` so error or JSON responses cannot be parsed differently by `<script>` or `<link>` elements depending on user state
- Send `Cache-Control: private, no-store` on authenticated or user-specific responses to prevent cross-site cache-probing and cache-hit vs. cache-miss timing leaks

### 7. **Normalize Observable Responses and Suppress Cross-Origin Timing Detail**
- Return uniform HTTP status codes, redirect targets, and response sizes across sensitive branches where practical so error handlers and redirect counters cannot distinguish protected states
- Omit `Timing-Allow-Origin` on sensitive endpoints (and avoid branching on secret data before responding) so Resource Timing entries do not expose cross-origin network or processing differences

### 8. **Enable Full Cross-Origin Isolation Where Appropriate**
- Pair `Cross-Origin-Opener-Policy: same-origin` with `Cross-Origin-Embedder-Policy: require-corp` on high-sensitivity applications so every embedded cross-origin resource must explicitly opt in via CORP or CORS headers

**Related OWASP cheat sheets:** [XS Leaks](https://cheatsheetseries.owasp.org/cheatsheets/XS_Leaks_Cheat_Sheet.html), [HTTP Headers](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html), [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) and [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html). See also [CWE-203: Observable Discrepancy](https://cwe.mitre.org/data/definitions/203.html).

## References
- [XS-Leaks Wiki](https://xsleaks.dev/)
- [OWASP XS Leaks Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XS_Leaks_Cheat_Sheet.html)
- [OWASP WSTG-CLNT-16: Cross-Site Leaks](https://wstg.owasp.org/latest/15-Client-side/16-Cross_Site_Leaks/)

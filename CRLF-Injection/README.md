# CRLF Injection and HTTP Header Injection

## Description
CRLF injection happens when untrusted input containing carriage-return and line-feed characters (`\r\n`, `%0d%0a`) is written into an HTTP response header, a redirect `Location`, a log line, an email header or a raw protocol stream. The attacker can add headers, set cookies, split a response, or inject a body. Many frameworks now reject bare CR/LF in header values, but custom proxies, older stacks, URL parsers and non-HTTP protocols still fail.

## Common Attack Vectors
- Reflected parameters in `Location`, `Set-Cookie`, `Content-Disposition` and custom response headers
- Redirect and language/locale parameters (`?lang=`, `?next=`, `?return=`)
- Header-to-header propagation through proxies and `X-Forwarded-*` handling
- Request splitting against HTTP/1.1 clients in SSRF paths (URL host, path or user-info containing CRLF)
- Unicode characters that normalise or truncate to CR/LF (`%E5%98%8A%E5%98%8D`)
- Email, SMTP, IMAP, Redis and Memcached text protocols reached through SSRF or injection (see `Email-Injection/` and `SSRF/`)
- Log forging (see `Log-Injection/`)

## Testing Approach
Inject a harmless marker header (`X-Injected: crlf-marker`) and check whether it appears in the response headers or on a downstream hop, not just reflected in the body. Test every encoding the stack might decode once: raw, single URL-encoded, double URL-encoded, and Unicode forms. Inspect the raw response in a proxy; browsers hide split headers. Confirm that a cookie set through injection actually reaches the browser jar before reporting session fixation. For response splitting, verify against a fixture because modern servers normally block it.

## Remediation

### 1. **Use Framework APIs That Reject CR and LF**
- Set headers, cookies and redirects through the framework's APIs, and keep the framework current so it rejects CR, LF and NUL in header names and values
- Do not write raw header lines or raw protocol text yourself

### 2. **Validate Values Before They Reach a Header**
- Reject, rather than strip, any value containing CR (`%0d`), LF (`%0a`) or other control characters before using it in a header, cookie, `Location` or `Content-Disposition`
- Validate after decoding, and decode only once, so double-encoded or Unicode forms that normalize to CR or LF are caught
- Prefer allowlists for values such as language codes or redirect targets, instead of passing through free text

### 3. **Encode Values for Their Context**
- Percent-encode values placed in URLs for redirects, and use the RFC 6266 `filename*` form for non-ASCII file names in `Content-Disposition`
- Do not pass user input into header names at all

### 4. **Harden Proxies and Outbound Clients**
- Make reverse proxies and gateways reject requests and responses with bare CR or LF, obsolete line folding or invalid header characters
- In SSRF-reachable code, validate URLs (host, path and user-info) before an HTTP client sends them, and use clients that reject CR and LF in request lines

### 5. **Protect Other Line-Based Protocols and Logs**
- Apply the same rule to SMTP, Redis, Memcached and other text protocols: use client libraries with structured arguments instead of building commands from strings
- Encode or escape CR and LF before writing user input to logs (see the Log-Injection category)

**Related references:** [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [OWASP HTTP Response Splitting](https://owasp.org/www-community/attacks/HTTP_Response_Splitting), [CWE-113](https://cwe.mitre.org/data/definitions/113.html), [RFC 9110 field values](https://www.rfc-editor.org/rfc/rfc9110#section-5.5) and [RFC 6266](https://www.rfc-editor.org/rfc/rfc6266).

## Payloads
See `crlf-injection-payloads.txt`. Each line is an independent value to place in a parameter, path segment or header. Replace `app.example.test` with a controlled host.

## References
- [OWASP: CRLF Injection](https://owasp.org/www-community/vulnerabilities/CRLF_Injection)
- [CWE-93: Improper Neutralization of CRLF Sequences](https://cwe.mitre.org/data/definitions/93.html)
- [CWE-113: HTTP Response Splitting](https://cwe.mitre.org/data/definitions/113.html)

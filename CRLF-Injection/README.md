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

## Local Header Setter Check

Before testing injection through a header, confirm the baseline: the application's header setter keeps ordinary values intact and refuses control characters before anything is written to the response. The script below models a response object with a validating `set_header`. It sets a plain ASCII value and a value with inner spaces and reads both back, then tries values containing CR LF, LF and NUL (written symbolically as `CR`, `LF` and `NUL`) and two invalid header names. It uses only the Python standard library.

```python
import re

# RFC 9110 field-value: visible ASCII, space and tab; obs-text (0x80-0xFF) is left out here.
FIELD_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
FIELD_VALUE = re.compile(r"[\x21-\x7e]([\x20-\x7e\t]*[\x21-\x7e])?|")


class Response:
    def __init__(self):
        self.headers = []
        self.sent = False

    def set_header(self, name, value):
        if self.sent:
            raise RuntimeError("headers already sent")
        if not FIELD_NAME.fullmatch(name):
            raise ValueError(f"invalid header name {name!r}")
        if not FIELD_VALUE.fullmatch(value):
            raise ValueError(f"invalid header value {value!r}")
        self.headers.append((name, value))

    def get_header(self, name):
        return next(v for n, v in self.headers if n.lower() == name.lower())

    def emit(self):
        self.sent = True
        return "HTTP/1.1 200 OK\r\n" + "".join(f"{n}: {v}\r\n" for n, v in self.headers) + "\r\n"


CR, LF, NUL = "\r", "\n", "\x00"  # control characters, written symbolically
valid = {"X-Plain": "lab-value-123", "X-Spaces": "value with inner spaces"}
invalid = [("X-Split", f"lab{CR}{LF}Set-Cookie: injected=1"), ("X-Lf", f"lab{LF}X-Other: 1"),
           ("X-Nul", f"lab{NUL}"), ("X-Space-Name ", "ok"), ("X-Name:Colon", "ok")]

resp = Response()
for name, value in valid.items():
    resp.set_header(name, value)
    assert resp.get_header(name) == value, "valid values read back unchanged"

rejected = 0
for name, value in invalid:
    try:
        resp.set_header(name, value)
    except ValueError:
        rejected += 1
assert rejected == len(invalid), "every invalid name or value is rejected"

raw = resp.emit()
assert "injected" not in raw and raw.count("\r\n") == len(valid) + 2, "nothing invalid reached the response"

print("read back:", {n: resp.get_header(n) for n in valid})
print(f"rejected before emit: {rejected}/{len(invalid)} (CR LF, LF, NUL, space in name, colon in name)")
print("emitted response has only the valid headers")
```

A passing run prints the following and exits with status 0:

```text
read back: {'X-Plain': 'lab-value-123', 'X-Spaces': 'value with inner spaces'}
rejected before emit: 5/5 (CR LF, LF, NUL, space in name, colon in name)
emitted response has only the valid headers
```

Any other result raises an `AssertionError`, for example if the setter accepts a value with CR LF, or if an invalid header reaches the emitted response. The accepted character set follows the RFC 9110 `field-value` grammar without `obs-text`. To check a real framework, call its own header API with the same values and confirm it raises or refuses them before the response is sent.

## References
- [OWASP Top 10:2021 A03:2021 Injection](https://owasp.org/Top10/A03_2021-Injection/)
- [OWASP: CRLF Injection](https://owasp.org/www-community/vulnerabilities/CRLF_Injection)
- [CWE-93: Improper Neutralization of CRLF Sequences](https://cwe.mitre.org/data/definitions/93.html)
- [CWE-113: HTTP Response Splitting](https://cwe.mitre.org/data/definitions/113.html)

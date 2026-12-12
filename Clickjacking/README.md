# Clickjacking (UI Redressing)

## Description
Clickjacking tricks a user into clicking a control in a framed, transparent or disguised page. The user believes they are interacting with the attacker's page, while the click lands on a state-changing action in an authenticated application. Variants include cursor, drag-and-drop, keystroke and likejacking techniques. Defences are `X-Frame-Options`, the CSP `frame-ancestors` directive, and SameSite cookies.

## Common Attack Vectors
- Missing or weak `X-Frame-Options` and `frame-ancestors`
- State-changing pages (delete account, change settings, approve, transfer) that can be framed
- Pages whose framing protection applies only to some routes or only to GET
- Frame-busting JavaScript that can be defeated with `sandbox`, `204` responses or double framing
- Drag-and-drop and text-injection (prefilled forms and URL-fragment prefilling)
- OAuth consent and authorisation screens
- Mobile, browser extension and desktop-embedded web views

## Testing Approach
First check the response headers on the framed page for both `X-Frame-Options` and `Content-Security-Policy: frame-ancestors`. A page is only a finding if it is both frameable and contains a harmful single-click action for an authenticated user. Build a local fixture that frames the target with reduced opacity, click a harmless action using a test account, and confirm the state change. Test authenticated and unauthenticated pages separately and check cookies for `SameSite`, because modern browsers default to `Lax`, which stops credentialed cross-site framing in many cases.

## Payloads
See `clickjacking-payloads.txt` for header checks, HTML fixtures, frame-busting bypasses and prefill patterns. Replace `app.example.test` with the controlled target.

## Local Frame Policy Check

Before testing framing attacks, confirm the baseline frame policy. The script below serves three local pages. `/account` must never be framed (`frame-ancestors 'none'` and `X-Frame-Options: DENY`). `/widget` may be framed only by the same origin (`frame-ancestors 'self'` and `X-Frame-Options: SAMEORIGIN`). `/demo` frames both. The script checks that `/account` and `/widget` send the expected headers. It uses only the Python standard library (3.9 or later).

```python
import http.client
import http.server
import sys
import threading

PAGES = {  # path -> (frame policy headers, HTML body)
    "/account": ({"Content-Security-Policy": "frame-ancestors 'none'", "X-Frame-Options": "DENY"},
                 "<h1>Account settings</h1><button>Delete account</button>"),
    "/widget": ({"Content-Security-Policy": "frame-ancestors 'self'", "X-Frame-Options": "SAMEORIGIN"},
                "<p id='widget'>Same-origin widget</p>"),
    "/demo": ({}, "<h1>Frame demo</h1>"
                  "<iframe src='/widget' title='widget'></iframe>"
                  "<iframe src='/account' title='account'></iframe>"),
}


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in PAGES:
            return self.send_error(404)
        headers, html = PAGES[self.path]
        body = f"<!doctype html><title>{self.path}</title>{html}".encode()
        self.send_response(200)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if "--serve" in sys.argv:  # open http://127.0.0.1:8000/demo in a browser
    http.server.ThreadingHTTPServer(("127.0.0.1", 8000), Site).serve_forever()

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=server.serve_forever, daemon=True).start()


def frame_headers(path):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
    conn.request("GET", path)
    resp = conn.getresponse()
    resp.read()
    conn.close()
    return resp.status, resp.getheader("Content-Security-Policy"), resp.getheader("X-Frame-Options")


EXPECTED = {
    "/account": ("frame-ancestors 'none'", "DENY"),  # never framed
    "/widget": ("frame-ancestors 'self'", "SAMEORIGIN"),  # framed only by this origin
}
for path, (csp, xfo) in EXPECTED.items():
    got = frame_headers(path)
    assert got == (200, csp, xfo), (path, got)
    print(f"{path:<9} CSP: {csp:<24} X-Frame-Options: {xfo}")
server.shutdown()
```

A passing run prints the following and exits with status 0:

```text
/account  CSP: frame-ancestors 'none'   X-Frame-Options: DENY
/widget   CSP: frame-ancestors 'self'   X-Frame-Options: SAMEORIGIN
```

To see the policy in a browser, run the script with `--serve` and open `http://127.0.0.1:8000/demo`. The same-origin frame shows "Same-origin widget", and the `/account` frame stays empty because the browser blocks it. A page on any other origin that frames `http://127.0.0.1:8000/widget` is blocked as well. Current browsers apply `frame-ancestors` and ignore `X-Frame-Options` when both are sent; the second header covers older browsers.

Any other result raises an `AssertionError`, for example if `/account` is sent without frame headers. To check your own site, request the pages that must not be framed and compare their headers, then load your own same-origin framing page in a browser.

## References
- [OWASP Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html)
- [MDN: X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Frame-Options)
- [MDN: CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy/frame-ancestors)

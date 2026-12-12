# Information Disclosure

## Description
Information disclosure is the unintended exposure of source code, credentials, internal paths, configuration, version data, personal data or debugging output. By itself it is often low severity, but exposed secrets, source maps, VCS metadata and backups frequently lead directly to account or infrastructure compromise. This category collects the paths, headers and errors worth probing. For default paths and credentials also see `Security-Misconfiguration/`.

## Common Attack Vectors
- Exposed version-control metadata: `.git`, `.svn`, `.hg`
- Backup, temporary and editor files; archived source (`.zip`, `.tar.gz`, `.bak`, `~`, `.swp`)
- Environment and configuration files: `.env`, `config.php.bak`, `appsettings.json`, `web.config`
- JavaScript source maps and bundled secrets
- Debug endpoints, framework actuators, profilers and status pages
- API documentation, GraphQL introspection and schema files
- Verbose errors and stack traces; directory listing; user enumeration through messages and timing
- Response headers and HTML comments revealing versions and internal hosts
- Cloud storage and CI artifacts left public

## Testing Approach
Probe from a small, polite wordlist and read the status, size and content type of every hit. A real finding contains sensitive data, not just a 200 for a path that returns the home page (soft-404). Verify by checking that the content is what the path suggests: a `.git/HEAD` containing `ref:`, a `.env` with `KEY=value` lines. Report credentials as exposed without using them. Rate-limit your requests and stay within scope.

## Payloads
See `information-disclosure-payloads.txt`. Paths are relative to the application root and common sub-paths.

## Local Error Response Check

Before looking for leaks, confirm the baseline: callers get only the documented error fields, and diagnostics go to the application log. The script below starts a demo endpoint on `127.0.0.1` with a handled validation error (`/items?limit=abc`) and a simulated internal error (`/report`) whose exception text contains a synthetic database host. It checks the public JSON fields of both responses and that the traceback and synthetic detail appear only in the in-memory application log, linked by `request_id`. It uses only the Python standard library.

```python
import http.client
import http.server
import io
import json
import logging
import threading
import traceback
import uuid

app_log = io.StringIO()  # stands in for the local application log
log = logging.getLogger("demo-app")
log.addHandler(logging.StreamHandler(app_log))
log.setLevel(logging.INFO)

SYNTHETIC_DETAIL = "db=demo-db.internal:5432 user=svc_demo"  # synthetic diagnostic text


class Lab(http.server.BaseHTTPRequestHandler):
    def reply(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        request_id = uuid.uuid4().hex[:12]
        try:
            if self.path == "/items?limit=abc":
                return self.reply(400, {"error": "invalid_parameter", "field": "limit",
                                        "message": "limit must be an integer", "request_id": request_id})
            if self.path == "/report":
                raise RuntimeError(f"query failed: {SYNTHETIC_DETAIL}")
            self.reply(200, {"items": []})
        except Exception:
            log.error("request_id=%s\n%s", request_id, traceback.format_exc())
            self.reply(500, {"error": "internal_error", "request_id": request_id})

    def log_message(self, *args):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Lab)
threading.Thread(target=server.serve_forever, daemon=True).start()


def get(path):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
    conn.request("GET", path)
    resp = conn.getresponse()
    return resp.status, resp.read().decode()


status, body = get("/items?limit=abc")
validation = json.loads(body)
assert status == 400, status
assert set(validation) == {"error", "field", "message", "request_id"}, body

status, body = get("/report")
public = json.loads(body)
assert status == 500, status
assert set(public) == {"error", "request_id"}, f"only documented public fields: {public}"
for leak in (SYNTHETIC_DETAIL, "Traceback", "RuntimeError", ".py"):
    assert leak not in body, f"{leak!r} leaked to the caller"

logged = app_log.getvalue()
assert public["request_id"] in logged and SYNTHETIC_DETAIL in logged and "Traceback" in logged, \
    "diagnostics must stay in the application log, linked by request_id"

server.shutdown()
print("validation error: 400", sorted(validation))
print("internal error: 500", public)
print("application log has the traceback and synthetic detail for request_id", public["request_id"])
```

A passing run prints the following and exits with status 0:

```text
validation error: 400 ['error', 'field', 'message', 'request_id']
internal error: 500 {'error': 'internal_error', 'request_id': '<request id>'}
application log has the traceback and synthetic detail for request_id <request id>
```

Any other result raises an `AssertionError` naming what leaked, for example a traceback, exception class or file path in the 500 response, or an extra field in either error body. To check your own API, list its documented error fields, trigger the same two kinds of error, and compare the response bodies against that list.

## References
- [OWASP WSTG: Information Gathering](https://owasp.org/www-project-web-security-testing-guide/)
- [OWASP A05:2021 Security Misconfiguration](https://owasp.org/Top10/A05_2021-Security_Misconfiguration/)
- [CWE-200: Exposure of Sensitive Information](https://cwe.mitre.org/data/definitions/200.html)

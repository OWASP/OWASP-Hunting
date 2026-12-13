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

## Remediation

### 1. **Return Generic Errors and Keep Details in Logs**
- Install a global error handler so every unexpected error produces a generic response with a suitable status code, and no stack trace, exception text, SQL error, file path or technology version
- Record the full detail in server-side logs only
- Keep debug and verbose-error settings off in production, for example Django `DEBUG`, Laravel `APP_DEBUG` and PHP `display_errors`

### 2. **Remove Version and Technology Information from Responses**
- Remove the `X-Powered-By` header and version headers such as `X-AspNet-Version`, and remove the `Server` header or give it a non-informative value
- Treat this as a reduction of reconnaissance value, not a substitute for patching, because attackers have other ways to fingerprint a stack

### 3. **Keep Secrets, Source and Internal Data Out of Reach**
- Do not put credentials, tokens or keys in source code, configuration committed to repositories, build artifacts, client bundles or container images. See the Secrets-Exposure category
- Keep logs free of secrets, session identifiers, connection strings and sensitive personal data, and restrict who can read them

### 4. **Prevent User Enumeration**
- Respond to login, password reset, password recovery and registration with the same generic message and the same HTTP response whether or not the account exists, is locked or has a wrong password
- Make the processing path and response time similar for existing and non-existing accounts, so timing does not reveal which exist
- Add protection against automated attacks, such as rate limiting, so enumeration cannot be performed at scale

### 5. **Disable Introspection and Documentation Features in Production**
- Turn off GraphQL introspection and interactive consoles such as GraphiQL on production and public environments, and do not suggest field names in errors

### 6. **Keep Cloud Storage Private**
- Treat anything placed in public object storage as public. Use public storage only for resources meant for everyone

### 7. **Control Caching of Sensitive Responses**
- Send `Cache-Control: no-store` on responses that contain sensitive data, and do not rely on default caching behavior for protected content

### 8. **Test for Disclosure Regularly**
- Review error pages, response headers, client bundles and public storage as part of release checks
- Include disclosure checks in your testing, for example with the OWASP Web Security Testing Guide's error handling tests

**Related OWASP cheat sheets:** [Error Handling](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html), [HTTP Security Response Headers](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [GraphQL](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html), [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) and [Secure Cloud Architecture](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Cloud_Architecture_Cheat_Sheet.html). See also the [OWASP Web Security Testing Guide: Testing for Improper Error Handling](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/08-Testing_for_Error_Handling/01-Testing_For_Improper_Error_Handling/) and [CWE-200](https://cwe.mitre.org/data/definitions/200.html).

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

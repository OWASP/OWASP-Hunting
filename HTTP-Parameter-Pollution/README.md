# HTTP Parameter Pollution (HPP)

## Description
HTTP Parameter Pollution sends the same parameter more than once, or in several locations, and exploits disagreement about which value wins. A WAF, a front-end validation layer and a back-end framework often pick different values (first, last, array, concatenated). The mismatch can bypass validation, change authorisation decisions, override signed values, alter downstream requests, or poison server-side API calls.

## Common Attack Vectors
- Query string, form body and JSON key duplication
- Parameters supplied in both the URL and the body
- Array-style notation (`a[]=1&a[]=2`) and framework coercion
- Delimiter differences (`&`, `;`, `,`) and encoded separators
- Server-side parameter pollution: user input embedded into an internal API call or query string
- Signature or HMAC validation bypass through parameter order
- Mass assignment and parameter-name case differences
- OAuth `redirect_uri`, `scope` and `state` duplication

## Testing Approach
Find the framework and its duplicate-parameter rule (PHP takes the last, ASP.NET joins with commas, JSP/Servlet takes the first, Node/Express may produce arrays). Add a second copy of an accepted parameter and observe which value is used. Then probe the WAF-versus-application difference: put the benign value first and the test value last, and the reverse. For server-side pollution, inject encoded `&`, `#`, `=` and `../` characters into a value that is passed to an internal request and watch for behavioural changes. Use harmless markers and a test account.

## Remediation

### 1. **Reject Duplicate Parameters Where Only One Is Expected**
- For each endpoint, define which parameters may appear once and which may repeat, and return `400 Bad Request` when a single-value parameter appears more than once
- Do not silently pick the first or last value

### 2. **Read Each Parameter From One Place**
- Decide whether a value comes from the path, query string, body or headers, and read it only from there
- Do not merge query and body parameters into one collection when the two can disagree

### 3. **Make Every Layer Agree**
- Configure the WAF, gateway and application to parse duplicates, arrays, delimiters and encodings the same way, or have the front layer reject ambiguous requests
- Validate the value the application will actually use, after the framework has parsed it

### 4. **Build Internal Requests With Encoding**
- When user input becomes part of an internal API call, add it with a URL builder that encodes each value, so `&`, `#`, `=` and `;` cannot add parameters
- Prefer sending structured data, such as a JSON body, to internal services instead of string-built query strings

### 5. **Sign and Compare Canonical Forms**
- For signed requests or HMAC checks, define one canonical form (sorted keys, single values, fixed encoding) and verify the signature over exactly the parameters the application uses
- Reject requests that contain unsigned or duplicate parameters

### 6. **Bind Only Expected Fields**
- Bind parameters to an explicit input model and reject unknown names, including case variants, to avoid mass assignment through extra parameters
- In OAuth flows, reject duplicate `redirect_uri`, `scope`, `state` and `client_id` parameters

**Related references:** [OWASP WSTG: Testing for HTTP Parameter Pollution](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/04-Testing_for_HTTP_Parameter_Pollution), [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html) and [PortSwigger: Server-side parameter pollution](https://portswigger.net/web-security/api-testing/server-side-parameter-pollution).

## Payloads
See `http-parameter-pollution-payloads.txt`. Lines are query, body or URL fragments; apply them to a parameter that your target accepts.

## Local Parameter Cardinality Check

Before testing which value wins in a parser chain, confirm the baseline: each parameter has a documented cardinality and the handler enforces it. The script below starts a demo `/search` handler on `127.0.0.1`. `page` is single-valued: exactly one positive integer, and a repeated `page` is rejected as ambiguous instead of picking the first or last value. `tag` is documented as multi-valued and keeps every value in request order. It uses only the Python standard library.

```python
import http.client
import http.server
import json
import threading
from urllib.parse import parse_qs, urlsplit

SINGLE, MULTI = {"page"}, {"tag"}  # documented cardinality of /search parameters


class Search(http.server.BaseHTTPRequestHandler):
    def reply(self, status, payload):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())

    def do_GET(self):
        url = urlsplit(self.path)
        params = parse_qs(url.query, keep_blank_values=True)  # every value, in order
        if url.path != "/search" or set(params) - SINGLE - MULTI:
            return self.reply(400, {"error": "unknown path or parameter"})
        pages = params.get("page", [])
        if len(pages) != 1:
            return self.reply(400, {"error": f"page must be sent exactly once, got {len(pages)}"})
        if not pages[0].isdigit() or int(pages[0]) < 1:
            return self.reply(400, {"error": "page must be a positive integer"})
        self.reply(200, {"page": int(pages[0]), "tags": params.get("tag", [])})

    def log_message(self, *args):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Search)
threading.Thread(target=server.serve_forever, daemon=True).start()


def get(query):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
    conn.request("GET", "/search?" + query)
    resp = conn.getresponse()
    return resp.status, json.loads(resp.read())


CASES = [  # query -> expected (status, body)
    ("page=2", (200, {"page": 2, "tags": []})),
    ("page=1&tag=red&tag=blue&tag=green", (200, {"page": 1, "tags": ["red", "blue", "green"]})),
    ("tag=blue&page=1&tag=red", (200, {"page": 1, "tags": ["blue", "red"]})),
    ("page=1&page=2", (400, {"error": "page must be sent exactly once, got 2"})),
]
for query, expected in CASES:
    got = get(query)
    assert got == expected, (query, got)
    print(f"{query:<36} {got[0]} {json.dumps(got[1])}")
server.shutdown()
```

A passing run prints the following and exits with status 0:

```text
page=2                               200 {"page": 2, "tags": []}
page=1&tag=red&tag=blue&tag=green    200 {"page": 1, "tags": ["red", "blue", "green"]}
tag=blue&page=1&tag=red              200 {"page": 1, "tags": ["blue", "red"]}
page=1&page=2                        400 {"error": "page must be sent exactly once, got 2"}
```

Any other result raises an `AssertionError`, for example if `page=1&page=2` returns 200 because the handler takes the last value. To check your own endpoint, send the same four queries and compare each layer that parses them (proxy or WAF, framework and handler): every layer should agree on the accepted value of `page` and the order of `tag`, or reject the request.

## References
- [OWASP WSTG: Testing for HTTP Parameter Pollution](https://owasp.org/www-project-web-security-testing-guide/)
- [PortSwigger: Server-side parameter pollution](https://portswigger.net/web-security/api-testing/server-side-parameter-pollution)
- [CWE-235: Improper Handling of Extra Parameters](https://cwe.mitre.org/data/definitions/235.html)
- [OWASP WSTG-INPV-04: Testing for HTTP Parameter Pollution](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/07-Input_Validation_Testing/04-Testing_for_HTTP_Parameter_Pollution/)

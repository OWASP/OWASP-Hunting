# API Authorization

## Description
API authorization must protect objects, individual properties and privileged functions. An authenticated client must not be able to assign protected fields, obtain another tenant's data, or invoke functions outside its role. This category complements IDOR with property-level and function-level cases.

## Common Attack Vectors
- Mass assignment and nested input binding
- Broken object property level authorization (BOPLA)
- Broken function level authorization (BFLA)
- Tenant context derived from client input
- Bulk operations with mixed ownership
- Inconsistent methods, versions and alternate routes
- Excessive protected-field exposure

## Testing Approach
Create users A and B in separate test tenants plus a separate administrator control. Establish allowed reads and reversible writes for A, then replay with B's fixture identifiers. Follow each mutation with an authenticated read to distinguish ignored fields from persisted changes. Compare response serializers for protected properties as well as writes. Field visibility must be judged against application policy, not field names alone.

Route examples require matching lab endpoints; a 404 or 200 does not establish authorization behavior. Use two-item bulk requests to check that every item is authorized and that rejection does not leave partial unauthorized effects. Use lab-only role or tenant changes and restore the fixtures after testing.

## Remediation

### 1. **Bind Only Allowlisted Fields on Writes**
- Map each request to an explicit input model (DTO) that lists the fields the caller may set, and never bind the request body directly onto a stored object
- Keep protected fields such as `role`, `tenantId`, `ownerId`, `balance` or `isVerified` out of client input models, including nested objects and arrays
- Reject unknown fields rather than silently ignoring them, so tests and clients notice the mismatch

### 2. **Authorize Each Property, Not Just the Object**
- Decide per field and per role which properties a caller may read and write, and enforce it in the serializer or response model
- Return a purpose-built response object instead of serializing the whole stored record, so new internal fields are not exposed by default
- Apply the same property rules to every representation of the object, including list, search, export and nested responses

### 3. **Enforce Function-Level Authorization on the Server**
- Check the caller's role or permission on every privileged operation, in a shared policy layer rather than in each handler
- Deny by default: routes without an explicit policy should be rejected
- Apply the same checks to every HTTP method, API version, alternate route and internal endpoint that reaches the same function

### 4. **Derive Tenant and Ownership Context From the Session**
- Take the tenant and user identity from the authenticated session or token, not from a header, query parameter or body field the client controls
- Scope every query by that tenant on the server, and check object ownership after loading it

### 5. **Authorize Every Item in Bulk Operations**
- Check authorization for each item in a batch, not only the first one or the request as a whole
- Make bulk changes atomic where possible, or return per-item results, so a rejected item never leaves partial unauthorized changes behind

### 6. **Test Authorization Rules Automatically**
- Keep a matrix of roles, tenants and operations, and run automated tests that check both allowed and denied cases for each
- Re-run those tests whenever routes, serializers or the permission model change

**Related OWASP references:** [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html), [API3:2023 Broken Object Property Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/) and [API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/).

## Payloads
See `api-authorization-payloads.txt` for JSON bodies, request lines and query/header fragments. Preserve the original request's other headers and authenticated test session.

## Local Permission Matrix Check

Before testing for broken object level authorization, confirm the expected permission matrix with synthetic accounts. The script below runs a small API on `127.0.0.1` with three synthetic users and two dummy records. `olivia` owns `rec-1`, `theo` is on the same team, and `uma` is on another team and owns `rec-2`. It checks each role's read and update status for `rec-1`, and checks that a denied update leaves the record unchanged. It uses only the Python standard library (3.9 or later).

Expected results for `rec-1`:

- Owner: read 200, update 200
- Teammate: read 200, update 403
- Outsider: read 404, update 404

The outsider gets 404 rather than 403, so the API does not confirm that another team's record exists.

```python
import http.client
import http.server
import json
import threading

TOKENS = {  # synthetic bearer token -> (user, team)
    "tok-owner": ("olivia", "red"),
    "tok-teammate": ("theo", "red"),
    "tok-outsider": ("uma", "blue"),
}
RECORDS = {
    "rec-1": {"owner": "olivia", "team": "red", "title": "Red team plan"},
    "rec-2": {"owner": "uma", "team": "blue", "title": "Blue team plan"},
}


def allowed(user, team, record, action):
    if record["owner"] == user:
        return True  # owner: read and update
    if record["team"] == team:
        return action == "read"  # teammate: read only
    return False  # outsider: nothing


class Api(http.server.BaseHTTPRequestHandler):
    def reply(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorize(self, action):
        caller = TOKENS.get(self.headers.get("Authorization", "").removeprefix("Bearer "))
        if caller is None:
            return self.reply(401, {"error": "unauthenticated"})
        record = RECORDS.get(self.path.removeprefix("/records/"))
        if record is None or not allowed(*caller, record, "read"):
            return self.reply(404, {"error": "not_found"})  # don't reveal records the caller can't see
        if not allowed(*caller, record, action):
            return self.reply(403, {"error": "forbidden"})
        return record

    def do_GET(self):
        record = self.authorize("read")
        if record:
            self.reply(200, {"title": record["title"]})

    def do_PATCH(self):
        change = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        record = self.authorize("update")
        if record:
            record["title"] = change["title"]
            self.reply(200, {"title": record["title"]})

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api)
threading.Thread(target=server.serve_forever, daemon=True).start()


def call(method, token, record, change=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
    body = json.dumps(change) if change else None
    conn.request(method, f"/records/{record}", body=body,
                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    resp = conn.getresponse()
    payload = json.loads(resp.read())
    conn.close()
    return resp.status, payload


def title():
    return call("GET", "tok-owner", "rec-1")[1]["title"]


MATRIX = {  # role -> (token, expected read status, expected update status) for rec-1
    "teammate": ("tok-teammate", 200, 403),
    "outsider": ("tok-outsider", 404, 404),
    "owner": ("tok-owner", 200, 200),  # last, so denied updates are checked against the original title
}

for role, (token, want_read, want_update) in MATRIX.items():
    before = title()
    got_read = call("GET", token, "rec-1")[0]
    got_update = call("PATCH", token, "rec-1", {"title": f"edited by {role}"})[0]
    assert (got_read, got_update) == (want_read, want_update), (role, got_read, got_update)
    if got_update != 200:
        assert title() == before, f"denied update by {role} changed the record to {title()!r}"
    print(f"{role:<9} read {got_read}  update {got_update}")

assert title() == "edited by owner", title()
assert call("GET", "tok-owner", "rec-2")[0] == 404, "another team's record must stay hidden"
assert call("GET", "no-such-token", "rec-1")[0] == 401
server.shutdown()

print("denied updates left rec-1 unchanged; the owner's update was applied")
print("rec-2 (other team) for the owner of rec-1: 404; unknown token: 401")
```

A passing run prints the following and exits with status 0:

```text
teammate  read 200  update 403
outsider  read 404  update 404
owner     read 200  update 200
denied updates left rec-1 unchanged; the owner's update was applied
rec-2 (other team) for the owner of rec-1: 404; unknown token: 401
```

Any other result raises an `AssertionError`, for example if the teammate's update is accepted, or if the record is changed before the permission check rejects the update. To check your own API, use synthetic test accounts and records in a local environment, and set the expected statuses to your documented matrix.

## References
- [CWE-285: Improper Authorization](https://cwe.mitre.org/data/definitions/285.html)
- [CWE-863: Incorrect Authorization](https://cwe.mitre.org/data/definitions/863.html)
- [CWE-639: Authorization Bypass Through User-Controlled Key](https://cwe.mitre.org/data/definitions/639.html)
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

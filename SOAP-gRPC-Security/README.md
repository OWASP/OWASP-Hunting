# SOAP, WSDL and gRPC Security

## Description
SOAP/WS-* services and gRPC are RPC-style APIs with their own attack surface. SOAP exposes a machine-readable contract (WSDL) and XML processing (see `XXE/`, `XML-Injection/`), and gRPC exposes strongly typed protobuf services that are often reachable without a browser, with reflection enabled and authorisation left to each method. Typical issues are exposed contracts, injection into backend operations, authorisation gaps per operation, XML wrapping attacks and unauthenticated reflection.

## Common Attack Vectors
- Public WSDL or gRPC reflection revealing every operation and message
- Injection (SQL, command, XPath, LDAP) in operation parameters
- Missing per-operation authorisation (BOLA/BFLA) and role checks
- XML signature wrapping, SOAPAction spoofing and XML external entities
- WS-Security misconfiguration: replay, missing timestamps, weak tokens
- gRPC-Web proxies, HTTP/2 downgrade and metadata (header) spoofing
- Unbounded message size and recursion leading to denial of service
- Legacy SOAP 1.1 endpoints beside a modern API

## Testing Approach
Retrieve the contract first (`?wsdl`, reflection), then enumerate operations and test each with a low-privilege and an unauthenticated identity. For SOAP, send the same body with a changed SOAPAction and operation and check which one the server routes on. For gRPC, use `grpcurl` for reflection and invoke methods with a test token, then change object identifiers to test authorisation. Prove impact with benign reads on test data only.

## Remediation

### 1. **Restrict WSDL Exposure and Disable gRPC Reflection in Production**
- Require authentication or internal network access for `?wsdl` and schema endpoints rather than exposing service contracts publicly
- Disable gRPC Server Reflection in production builds so attackers cannot enumerate services, methods, and message schemas automatically

### 2. **Enforce Per-Method Authentication and Authorization**
- Enforce authentication and role/object-level authorization (preventing BOLA/BFLA) inside every SOAP operation and gRPC method rather than relying solely on gateway or UI checks
- Decommission or isolate legacy SOAP 1.1 endpoints so they cannot bypass modern API authentication and rate-limiting controls

### 3. **Validate Inputs Against Strict Schemas and Parameterize Backend Calls**
- Validate incoming SOAP payloads against strict XSD schemas and enforce length, range, and format checks on protobuf fields before passing values to business logic
- Use parameterized queries and safe APIs rather than concatenating RPC parameters into SQL, OS commands, XPath, or LDAP queries

### 4. **Harden XML Parsing, SOAPAction Routing, and WS-Security**
- Disable DTDs and external entities in every SOAP XML parser to prevent XXE
- Route requests based on the validated XML body rather than trusting an unverified `SOAPAction` header, and ensure WS-Security XML Signatures verify the exact signed node referenced by the application to prevent XML signature wrapping
- Require WS-Security timestamps, nonces, and short message lifetimes to block replay attacks, and use strong, standard token formats

### 5. **Secure gRPC Transport, Proxies, and Metadata**
- Require TLS (and mTLS for service-to-service calls) on gRPC endpoints, and avoid insecure HTTP/2-to-HTTP/1.1 downgrades between proxies and backends
- Strip or overwrite untrusted client-supplied gRPC metadata headers (such as identity or forwarding headers) at the edge proxy

### 6. **Enforce Message Size, Depth, and Rate Limits**
- Set strict limits on maximum message size (`max_receive_message_length` in gRPC, body size limits in SOAP) and XML nesting depth to prevent denial of service
- Apply per-method rate limiting and timeouts on expensive RPC operations

**Related references:** [OWASP Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html), [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html), [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [gRPC Authentication Guide](https://grpc.io/docs/guides/auth/) and [CWE-284](https://cwe.mitre.org/data/definitions/284.html).

## Payloads
See `soap-grpc-payloads.txt`. Replace hosts and message fields with those of your authorised target.

## Local gRPC Request Validation Check

Before testing type confusion or missing authorization, confirm the baseline: the service checks each request against its documented rules before the handler runs, and a request without its identifier fails with `INVALID_ARGUMENT`. `grpcio` is not part of the standard library, so the script below models an in-process unary service: a validation step with the documented rules, then the handler, returning gRPC status codes. Fields are decoded with proto3 defaults, so a missing string field arrives as `""`, as it does in real gRPC. It uses only the Python standard library and opens no sockets.

```python
import enum
import re


class StatusCode(enum.Enum):  # values match grpc.StatusCode
    OK = 0
    INVALID_ARGUMENT = 3


# Documented rules for GetReservation(GetReservationRequest{string request_id; int32 seats})
RULES = {"request_id": r"req-[0-9a-f]{8}", "seats": range(1, 11)}
handled = []  # requests that reached the handler


def decode(fields):  # proto3: an absent scalar field reads as its default value
    return {"request_id": fields.get("request_id", ""), "seats": fields.get("seats", 0)}


def get_reservation(request):  # the handler, reached only by valid requests
    handled.append(request["request_id"])
    return {"request_id": request["request_id"], "status": "held"}


def call(fields):
    request = decode(fields)
    if not request["request_id"]:
        return StatusCode.INVALID_ARGUMENT, "request_id is required", None
    if not re.fullmatch(RULES["request_id"], request["request_id"]):
        return StatusCode.INVALID_ARGUMENT, "request_id must match req-<8 hex digits>", None
    if request["seats"] not in RULES["seats"]:
        return StatusCode.INVALID_ARGUMENT, "seats must be between 1 and 10", None
    return StatusCode.OK, "", get_reservation(request)


CASES = [  # (label, request fields, expected status, expected details)
    ("valid request", {"request_id": "req-0000abcd", "seats": 2}, StatusCode.OK, ""),
    ("missing request_id", {"seats": 2}, StatusCode.INVALID_ARGUMENT, "request_id is required"),
    ("malformed request_id", {"request_id": "0000abcd", "seats": 2}, StatusCode.INVALID_ARGUMENT,
     "request_id must match req-<8 hex digits>"),
]
for label, fields, want_code, want_details in CASES:
    code, details, response = call(fields)
    assert (code, details) == (want_code, want_details), (label, code, details)
    print(f"{label:<21} {code.name:<17} {details or response}")
assert handled == ["req-0000abcd"], f"handler ran for {handled}"
print("handler ran once, for the valid request only")
```

A passing run prints the following and exits with status 0:

```text
valid request         OK                {'request_id': 'req-0000abcd', 'status': 'held'}
missing request_id    INVALID_ARGUMENT  request_id is required
malformed request_id  INVALID_ARGUMENT  request_id must match req-<8 hex digits>
handler ran once, for the valid request only
```

Any other result raises an `AssertionError`, for example if a request without `request_id` reaches the handler. In a real `grpcio` service the validation step sits at the top of the servicer method (or in a server interceptor) and calls `context.abort(grpc.StatusCode.INVALID_ARGUMENT, details)`. To check your own service, send the same three requests with `grpcurl` or a generated test client against a local instance and compare the status codes and details.

## References
- [OWASP WSTG: Testing Web Services](https://owasp.org/www-project-web-security-testing-guide/)
- [OWASP Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html)
- [gRPC Authentication Guide](https://grpc.io/docs/guides/auth/)
- [OWASP Top 10:2021 A01 Broken Access Control](https://owasp.org/Top10/2021/A01_2021-Broken_Access_Control/)

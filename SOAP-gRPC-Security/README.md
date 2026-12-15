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

## References
- [OWASP WSTG: Testing Web Services](https://owasp.org/www-project-web-security-testing-guide/)
- [OWASP Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html)
- [gRPC Authentication Guide](https://grpc.io/docs/guides/auth/)

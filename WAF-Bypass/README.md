# WAF and Filter Bypass

## Description
Web application firewalls and input filters inspect requests with rules and parsers that often differ from the application's own parsing. Bypasses exploit the mismatch: a different view of encoding, body structure, HTTP framing or path normalisation, or a body too large to inspect. This category collects cross-cutting evasion techniques and fingerprinting. For class-specific bypass strings also see the SQL-Injection, XSS, Command-Injection and Path-Traversal categories.

## Common Attack Vectors
- Encoding differences: double URL encoding, Unicode, overlong UTF-8, HTML entities, mixed case
- Body and framing differences: chunked transfer encoding, multipart boundaries, content-type and charset tricks, oversized bodies
- Parameter handling: duplicate parameters, JSON/XML switching, parameter splitting (see `HTTP-Parameter-Pollution/`)
- Path normalisation: dot segments, semicolons, double slashes and encoded separators
- Origin access that skips the WAF (direct IP, alternative hostnames, internal services)
- Rule gaps: missing methods, headers, cookies and JSON keys that are not inspected
- HTTP/2 and HTTP/3 handling and protocol-level desynchronisation (see `HTTP-Request-Smuggling/`)

## Testing Approach
Fingerprint the product first (response headers, block pages, cookies, timing). Then send a minimal blocked probe and change one property at a time to find which element the rule depends on: encoding, position (parameter, header, cookie, JSON key), body size and content type. Test only systems you are authorised to test, and report the rule gap and its fix (virtual patch and application-level validation) instead of relying on the WAF as the control. Bypassing a WAF is not a vulnerability by itself; show the underlying flaw it was hiding.

## Remediation

### 1. **Fix the Underlying Flaw in Application Code**
- Treat a WAF as defense-in-depth rather than a primary security control; fix the root vulnerability in the application using parameterized queries, context-aware output encoding, strict allowlists, and canonical path validation
- Use virtual patching only as a temporary mitigation while deploying permanent code fixes

### 2. **Align Normalization and Reject Ambiguous Inputs**
- Ensure the WAF and backend normalize paths, encodings, and parameters consistently, and reject requests with double URL encoding, overlong UTF-8, dot-segment obfuscation, or duplicate parameters
- Enforce strict `Content-Type` and `charset` allowlists on each endpoint so attackers cannot switch between JSON, XML, multipart, or form parsers to evade inspection

### 3. **Inspect All Request Surfaces and Cap Body Sizes**
- Configure WAF rules to inspect all HTTP methods, headers, cookies, multipart boundaries, and JSON/XML keys rather than only query and form parameters
- Set the origin server's maximum accepted request body size to be less than or equal to the WAF's inspection limit so oversized payloads cannot bypass scanning uninspected

### 4. **Block Direct-to-Origin Access**
- Configure origin firewalls, security groups, or private networking so the origin accepts traffic only from the WAF or CDN (using authenticated origin pulls/mTLS or verified proxy IP allowlists)
- Remove or restrict unproxied hostnames, staging CNAMEs, and direct IP listeners that expose the application behind the WAF

### 5. **Standardize HTTP Protocol and Framing Handling**
- Reject malformed chunked transfer encodings, ambiguous `Content-Length` headers, and non-standard line endings at the edge
- Keep HTTP/2 and HTTP/3 to backend connections consistent and disable unsafe protocol downgrades that introduce desynchronization

### 6. **Tune Rules and Validate Virtual Patches**
- Keep managed rule sets (such as the OWASP ModSecurity Core Rule Set) updated and monitor WAF logs for repeated evasion patterns and false negatives
- Test every new virtual patch against encoding, content-type, and parameter-position variations before relying on it

**Related references:** [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [OWASP Virtual Patching Best Practices](https://owasp.org/www-community/Virtual_Patching_Best_Practices), [OWASP ModSecurity Core Rule Set](https://coreruleset.org/) and [CWE-436: Interpretation Conflict](https://cwe.mitre.org/data/definitions/436.html).

## Payloads
See `waf-bypass-payloads.txt` for fingerprints, transformation fragments and per-class examples. Replace `example.test` hosts and parameters with the target's.

## References
- [OWASP ASVS (Application Security Verification Standard)](https://asvs.owasp.org/)
- [OWASP Top 10:2021 A03:2021 Injection](https://top10.owasp.org/A03_2021-Injection/)
- [OWASP: Web Application Firewall](https://owasp.org/www-community/Web_Application_Firewall)
- [OWASP ModSecurity Core Rule Set](https://coreruleset.org/)
- [OWASP Virtual Patching Best Practices](https://owasp.org/www-community/Virtual_Patching_Best_Practices)

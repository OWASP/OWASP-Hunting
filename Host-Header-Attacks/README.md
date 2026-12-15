# Host Header Attacks

## Description
Applications and intermediaries often trust the `Host` header, or related headers such as `X-Forwarded-Host`, to build absolute URLs, route requests, select virtual hosts and make cache keys. When the value is attacker-controlled, the result can be password-reset poisoning, web cache poisoning, routing to internal virtual hosts, SSRF through reverse proxies, and authentication or access-control bypass.

## Common Attack Vectors
- Password reset and email-verification links built from the request host
- Absolute URLs in redirects, canonical tags, `<base>` elements and generated scripts
- Duplicate or overridden host headers (`Host`, `X-Forwarded-Host`, `X-Host`, `Forwarded`)
- Absolute-form request lines that disagree with the `Host` header
- Virtual-host routing to admin, staging or internal applications
- Reverse proxies that forward the request line to an upstream chosen from the host
- Host-based cache keys and CORS or CSRF origin checks

## Testing Approach
Use a host you control (an OAST domain) so any outbound link or DNS/HTTP interaction is attributable. Change one header at a time and diff the response and any email sent to a test account. For reset poisoning, trigger the reset for your own account and inspect the link in the delivered email, not just the HTTP response. Test duplicate headers, absolute-URL request lines and port or path suffixes on the host. For routing issues, enumerate virtual hosts with candidates from certificates and DNS. Keep cache tests on a unique cache key or a fixture you own.

## Remediation

### 1. **Build Absolute URLs From Configuration**
- Generate password-reset links, email-verification links, redirects, canonical tags and asset URLs from a configured canonical origin, never from the `Host` or `X-Forwarded-Host` header
- Configure the framework's trusted host or base URL setting so it cannot fall back to the request host

### 2. **Validate the Host Header**
- Accept only an allowlist of expected host names (and ports), and reject other values with `400 Bad Request` or a default virtual host that serves nothing sensitive
- Reject requests with duplicate `Host` headers, and requests whose absolute-form request line disagrees with the `Host` header

### 3. **Trust Forwarded Headers Only From Your Proxies**
- Accept `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Host` and `Forwarded` only when your own proxy set them, and strip or overwrite them at the edge
- Configure the framework's list of trusted proxies explicitly instead of trusting every hop

### 4. **Separate Virtual Hosts and Internal Applications**
- Do not serve admin, staging or internal applications from the same front end as public sites, where changing `Host` can reach them
- Configure a catch-all default virtual host that returns an error for unknown host names

### 5. **Make Proxies Route by Configuration**
- Route upstream requests from a fixed mapping, not from a host taken from the request, so the proxy cannot be used to reach arbitrary internal hosts
- Include the validated host in cache keys, and do not use the raw header in CORS or CSRF origin checks

**Related references:** [OWASP WSTG: Testing for Host Header Injection](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/17-Testing_for_Host_Header_Injection), [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [PortSwigger: HTTP Host header attacks](https://portswigger.net/web-security/host-header) and [RFC 9110 section 7.2 (Host)](https://www.rfc-editor.org/rfc/rfc9110#section-7.2).

## Payloads
See `host-header-payloads.txt`. Lines are header fragments or raw request-line fragments for a proxy, not complete requests. Replace `app.example.test` and `oast.example.test` with controlled hosts.

## References
- [OWASP WSTG WSTG-INPV-17: Testing for Host Header Injection](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/07-Input_Validation_Testing/17-Testing_for_Host_Header_Injection/)
- [CWE-20: Improper Input Validation](https://cwe.mitre.org/data/definitions/20.html)
- [CWE-644: Improper Neutralization of HTTP Headers for Scripting Syntax](https://cwe.mitre.org/data/definitions/644.html)
- [PortSwigger: HTTP Host header attacks](https://portswigger.net/web-security/host-header)
- [OWASP WSTG: Testing for Host Header Injection](https://owasp.org/www-project-web-security-testing-guide/)
- [RFC 9110: HTTP Semantics, Host and :authority](https://www.rfc-editor.org/rfc/rfc9110.html)

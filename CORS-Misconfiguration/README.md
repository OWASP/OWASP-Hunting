# CORS Misconfiguration

## Description
Cross-Origin Resource Sharing (CORS) misconfiguration occurs when a web application incorrectly configures the CORS headers, allowing unauthorized domains to access sensitive resources. This can lead to data theft, account compromise, and bypassing of the Same-Origin Policy.

## Common Misconfigurations
- **Wildcard Origin with Credentials** - `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`
- **Null Origin Allowed** - Accepting `Origin: null`
- **Reflected Origin** - Reflecting any origin without validation
- **Subdomain Trust** - Trusting all subdomains including attacker-controlled ones
- **Pre-domain/Post-domain Trust** - Weak regex matching for origins

## Impact
- Steal sensitive user data
- Perform actions on behalf of users
- Access private API endpoints
- Read authentication tokens
- Bypass CSRF protections

## Common Attack Vectors
- API endpoints with sensitive data
- Authentication endpoints
- Profile information endpoints
- Admin panels
- Internal APIs exposed via CORS

## Testing Approach
1. Send requests with various `Origin` headers
2. Check if `Access-Control-Allow-Origin` reflects the attacker's origin
3. Verify if `Access-Control-Allow-Credentials: true` is set
4. Test with null origin, subdomains, and similar domains
5. Check for weak regex patterns in origin validation

## Remediation

### 1. **Allow Origins From an Exact Allowlist**
- Compare the `Origin` header against a fixed list of full origins (scheme, host and port), with an exact string match
- Do not build the allowlist with `startsWith`, `endsWith`, `contains` or unanchored regular expressions, which accept origins such as `https://example.com.attacker.test` or `https://attackerexample.com`
- Do not trust every subdomain by default; a single subdomain with XSS or a takeover then gets full cross-origin access

### 2. **Never Reflect the Origin Without Checking It**
- Send `Access-Control-Allow-Origin` only with an allowlisted origin, and omit the header entirely for any other origin
- Do not echo the incoming `Origin` header back as a way to allow everything

### 3. **Do Not Allow the `null` Origin**
- Reject `Origin: null`, which sandboxed iframes, local files and some redirects send and which an attacker can produce

### 4. **Restrict Credentialed Requests**
- Send `Access-Control-Allow-Credentials: true` only to allowlisted origins that genuinely need cookies or HTTP authentication
- Browsers already refuse `*` together with credentials, so do not work around that by reflecting the origin

### 5. **Keep the Rest of the Policy Narrow**
- Return `Vary: Origin` whenever the response depends on the `Origin` header, so caches do not serve one origin's CORS headers to another
- List only the methods and headers clients need in `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers`, and expose only needed response headers
- Do not use CORS on internal or administrative APIs that should never be read cross-origin

### 6. **Do Not Treat CORS as Access Control**
- CORS only decides which browser origins may read a response; it does not stop requests from scripts, servers or tools
- Keep server-side authentication, authorization and CSRF protection on every endpoint regardless of the CORS policy

**Related references:** [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html), [OWASP WSTG: Testing Cross Origin Resource Sharing](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side_Testing/07-Testing_Cross_Origin_Resource_Sharing), [PortSwigger: CORS](https://portswigger.net/web-security/cors) and [MDN: Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

## Payloads
See `cors-misconfiguration-payloads.txt` for a comprehensive list of CORS misconfiguration test payloads.

## References

- OWASP Top 10 [A05:2021 – Security Misconfiguration](https://owasp.org/Top10/A05_2021-Security_Misconfiguration/)
- [CWE-942: Permissive Cross-domain Security Policy with Untrusted Domains](https://cwe.mitre.org/data/definitions/942.html)



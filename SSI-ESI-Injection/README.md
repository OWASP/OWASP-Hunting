# Server-Side Includes (SSI) and Edge Side Includes (ESI) Injection

## Description
SSI directives are evaluated by web servers such as Apache and nginx (with SSI enabled) when a response contains `<!--#...-->` tags. ESI tags (`<esi:...>`) are evaluated by caches and CDNs such as Varnish, Akamai, Fastly and Squid. If user input reaches a response that is later processed by one of these engines, the attacker may read files, run commands (SSI `exec`), make server-side requests (ESI `include`), steal HttpOnly cookies or bypass XSS filters.

## Common Attack Vectors
- Reflected or stored input in `.shtml`, `.stm` and `.shtm` pages, or SSI-enabled directories
- Input reflected into cached responses processed by an ESI-capable proxy or CDN
- Error pages and 404 pages that echo the path
- File upload that allows `.shtml` extensions
- Hybrid chains: XSS that is blocked by the browser filter but accepted as ESI, and SSRF through `esi:include`

## Testing Approach
Inject a harmless directive such as `<!--#echo var="DATE_LOCAL" -->` and `<esi:include src="http://oast.example.test/esi" />`. Evidence of SSI is an expanded date or variable; evidence of ESI is an out-of-band request from the cache or CDN, or an error mentioning ESI. Identify the ESI implementation (response headers like `Surrogate-Control` and `Surrogate-Capability`) before testing function sets. Do not use `exec` on systems you do not own.

## Remediation

### 1. **Disable SSI and ESI Where Not Strictly Required**
- Turn off SSI modules and directives (such as Apache `mod_include` / `Options +Includes` and nginx `ssi on`) on all directories and virtual hosts that do not require them
- Disable ESI tag processing on reverse proxies, caches, and CDNs (Varnish, Akamai, Fastly, Squid) for routes that do not explicitly use ESI fragments

### 2. **Use `IncludesNOEXEC` and Restrict ESI Include Targets**
- Where SSI is unavoidable, configure `IncludesNOEXEC` to disable `#exec` directives and limit parsed extensions to static, developer-controlled templates
- On ESI-capable proxies and CDNs, restrict `<esi:include>` to an explicit allowlist of trusted internal origins and block arbitrary external or cloud-metadata URLs to prevent SSRF

### 3. **Encode or Strip Directive Syntax in Untrusted Input**
- Contextually HTML-encode `<`, `>`, `"`, `'`, and `#` (or strip `<!--#...-->` and `<esi:...>` constructs) before any user-controlled data is written into a server-parsed or proxy-cached response
- Never rely on browser-side XSS filters to stop ESI injection, as proxies and CDNs evaluate `<esi:...>` tags before the response reaches the browser

### 4. **Keep Untrusted Input Out of Error Pages and Surrogate-Enabled Responses**
- Avoid echoing raw request paths, query parameters, or headers in 404 and error pages
- Do not emit `Surrogate-Control: content="ESI/1.0"` on responses that contain unescaped user input

### 5. **Restrict File Upload Extensions and Serving Contexts**
- Reject `.shtml`, `.stm`, `.shtm`, and other server-parsed extensions on file upload endpoints using a strict extension allowlist
- Store uploaded files outside the web root or serve them from an isolated, non-SSI domain with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`

**Related references:** [OWASP: Server-Side Includes (SSI) Injection](https://owasp.org/www-community/attacks/Server-Side_Includes_(SSI)_Injection), [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [OWASP Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) and [CWE-97: Improper Neutralization of Server-Side Includes (SSI) Within a Web Page](https://cwe.mitre.org/data/definitions/97.html).

## Payloads
See `ssi-esi-payloads.txt`. Replace `oast.example.test` with a controlled host.

## References
- [OWASP Top 10:2021 A03:2021 Injection](https://owasp.org/Top10/A03_2021-Injection/)
- [OWASP: Server-Side Includes (SSI) Injection](https://owasp.org/www-community/attacks/Server-Side_Includes_(SSI)_Injection)
- [Apache mod_include](https://httpd.apache.org/docs/current/mod/mod_include.html)
- [W3C ESI Language Specification 1.0](https://www.w3.org/TR/esi-lang/)

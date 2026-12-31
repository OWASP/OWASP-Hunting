# Discovery Wordlists: Parameters, Paths and Headers

## Description
Discovery is finding the inputs and endpoints that are not linked from the interface: hidden query parameters, API routes, admin and internal paths, debug headers and alternate file extensions. These lists are short, curated starting points for tools such as ffuf, Burp Intruder and Param Miner. They are different from the payload files in the other categories: the entries are names to probe, not attack strings.

## Common Attack Vectors
- Hidden or debug parameters that change behaviour (`debug`, `admin`, `test`)
- Undocumented API versions, internal routes and framework endpoints
- Parameters that carry URLs, file names, identifiers and redirect targets (SSRF, LFI, IDOR, open redirect candidates)
- Unlinked admin, backup and staging paths
- Request headers that influence routing, authentication and caching
- Alternate extensions and backup suffixes of known files

## Testing Approach
Establish a baseline response for a known-missing name, then fuzz with a list and filter by status, size, words or lines to remove the noise. Add a unique value to each request so you can recognise reflection. Start small and rate-limit; large wordlists and high thread counts can degrade a service and breach program rules. For parameters, compare the response with and without each name and look for reflection, error changes and timing. Stay inside the program scope and honour its rate limits.

## Remediation

### 1. **Enforce Authentication and Authorization on Every Route**
- Never rely on unlinked or hard-to-guess URLs for security; enforce authentication and server-side authorization checks on every admin, internal, staging, and API endpoint
- Deny access by default so newly added or overlooked routes are protected automatically

### 2. **Remove Debug Flags, Backup Files, and Metadata from Production**
- Disable debug parameters (`debug`, `test`, verbose trace modes) and remove development or diagnostic endpoints before deploying to production
- Exclude backup files (`.bak`, `.old`, `.swp`), `.git` directories, `.env` files, and unrequested source maps from the public web root

### 3. **Allowlist Accepted Request Parameters**
- Explicitly define and bind only expected query, body, and header parameters for each endpoint, ignoring or rejecting unknown parameters
- Avoid passing raw request parameter maps directly into application logic, database queries, or template contexts

### 4. **Sanitize and Restrict Routing and Override Headers**
- Do not trust client-supplied headers such as `X-Original-URL`, `X-Rewrite-URL`, `X-Forwarded-Host`, or `X-Custom-IP-Authorization` for routing or access decisions
- Strip or overwrite untrusted forwarding and override headers at the reverse proxy or edge gateway

### 5. **Disable Directory Listing and Normalize Error Responses**
- Turn off web server directory indexing and return uniform error responses that do not disclose internal paths, framework versions, or parameter names
- Avoid exposing sensitive or internal paths in `robots.txt` or public sitemaps

### 6. **Maintain an Endpoint Inventory and Rate-Limit Enumeration**
- Track active routes, API versions, and supported parameters in an API specification (such as OpenAPI), and retire deprecated or unused endpoints promptly
- Apply rate limiting and anomaly detection to slow down automated path and parameter brute-forcing

**Related references:** [OWASP Attack Surface Analysis Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Attack_Surface_Analysis_Cheat_Sheet.html), [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) and [CWE-284](https://cwe.mitre.org/data/definitions/284.html).

## Payloads
See `discovery-wordlists.txt`. Parameters are written as `?name=1` fragments and paths as absolute paths, so the file can be used as a list for ffuf-style tools after removing the leading `?` where the tool adds its own separator.

## References
- [OWASP WSTG-INFO-04: Enumerate Applications on Webserver](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/01-Information_Gathering/04-Enumerate_Applications_on_Webserver)
- [OWASP WSTG: Enumerate Applications on Webserver](https://owasp.org/www-project-web-security-testing-guide/)
- [ffuf](https://github.com/ffuf/ffuf)
- [PortSwigger Param Miner](https://portswigger.net/bappstore/17d2949a985c4b7ca092728dba871943)

# Server-Side Request Forgery (SSRF)

## Description
Server-Side Request Forgery (SSRF) is a web security vulnerability that allows an attacker to induce the server-side application to make HTTP requests to an arbitrary domain of the attacker's choosing. This can lead to unauthorized access to internal systems, cloud metadata endpoints, or other sensitive resources.

## Common Attack Vectors
- URL parameters
- File upload (via URL)
- Webhook endpoints
- PDF generators
- Image processing services
- API integrations

## Testing Approach
Submit URLs pointing to internal resources, cloud metadata endpoints, or localhost to test if the application makes requests to those resources.

## Remediation

### 1. **Allowlist Destinations Where the Targets Are Known**
- If the application only needs to call identified, trusted services (an internal API, a fixed set of partner hosts), keep an explicit allowlist of their IP addresses or domain names and reject everything else
- Compare domain names for exact equality after lowercasing ASCII letters. Do not use substring or suffix matching, which lets an attacker-controlled name match an approved one
- Prefer an allowlist even when it is inconvenient. Denylists are bypass-prone and are a last resort

### 2. **Do Not Accept Complete URLs from Users**
- URLs are hard to validate and different parsers can read different hosts from the same string
- Accept only an IP address or domain name where network information is needed, then build the request yourself from the matched allowlist entry together with a scheme, port and path the application fixes
- If a URL crosses a service boundary as a string and is parsed again, reject any URL on which the parsers disagree about the host

### 3. **Validate Destinations Before Connecting When Any External Target Is Allowed**
- For features such as webhooks and URL imports where an allowlist is impossible, validate the address format with a library, then require a public destination: reject loopback, link-local, private, multicast and other special-purpose addresses for both IPv4 and IPv6
- For a domain name, resolve both `A` and `AAAA` records and apply the same check to every address returned
- Normalize IPv4-mapped and NAT64 IPv6 addresses to their IPv4 form before comparing, or a blocked address stays reachable through its IPv6 form
- Allow only the protocols the feature needs, usually `HTTP` and `HTTPS`. SSRF is not limited to HTTP, and other schemes (such as `file`) can be abused

### 4. **Connect Only to the Address You Validated**
- Resolving a name once to check it and again to connect lets the answer change in between (DNS rebinding). Validate the resolved IP, then make the HTTP client connect to that address
- Preserve the original host name for the `Host` header, TLS server name indication and certificate verification
- Apply the same destination policy to retries and fallback connections

### 5. **Do Not Follow Redirects Blindly**
- Disable redirect following in the HTTP client used for requests built from user-influenced input

### 6. **Restrict Egress at the Network Layer**
- Use firewall rules to give the application only the network routes it needs, so a successful SSRF cannot reach other systems
- Use network segmentation to block illegitimate calls at the network level. This limits the impact of an application-layer bypass
- Monitor allowlisted domains and alert when one starts resolving to loopback, link-local, private or other special-purpose addresses

### 7. **Protect Cloud Metadata Services**
- In cloud environments, SSRF is often used to steal credentials and access tokens from instance metadata services, so protect them explicitly
- On AWS, migrate to IMDSv2 and disable IMDSv1. Treat this as defense in depth that mitigates some SSRF cases, not as a replacement for destination controls
- Block link-local address ranges and metadata host names in any denylist you must use

### 8. **Cover Server-Side Fetchers and Renderers**
- HTML-to-PDF converters, image and video processors, link previewers and document converters fetch URLs found in content they process. Apply the same destination controls to them
- Fix XML parsers that resolve external entities, because XXE can also be used to make server-side requests

### 9. **Review and Detect**
- Review every code path in which the server makes a request that user input can influence, including webhooks, imports, API integrations and file upload by URL
- Use static analysis rules for SSRF to find these paths

**Related OWASP cheat sheets:** [Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) and [Server-Side Document and Media Rendering](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Document_and_Media_Rendering_Cheat_Sheet.html). See also [AWS: instance metadata retrieval](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instancedata-data-retrieval.html) and [CWE-918](https://cwe.mitre.org/data/definitions/918.html).

## Payloads
See `ssrf-payloads.txt` for a comprehensive list of SSRF payloads.

## Additional Payloads
See `advanced-ssrf-payloads.txt` for URL parser variants, redirect/rebinding inputs and cloud metadata request headers/bodies. Select the section matching the target input context. Use controlled callback and redirect endpoints; verify outbound requests without retrieving real metadata credentials.

## Additional Payloads
See `headless-renderer-payloads.txt` for SSRF through HTML/PDF renderers, headless browsers, link-preview fetchers and document converters, including file read, metadata access, redirect and DNS rebinding checks, and SVG/Office/media fixtures.

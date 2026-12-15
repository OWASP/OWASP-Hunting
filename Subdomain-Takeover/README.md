# Subdomain Takeover

## Description
A subdomain takeover happens when a DNS record (usually a CNAME, but also A, NS or MX) points at a third-party service or resource that is no longer claimed, so an attacker can register the resource and serve content from the victim's subdomain. Impact includes phishing from a trusted domain, cookie theft for parent-domain cookies, CORS and CSP trust abuse, OAuth redirect abuse and email interception for dangling MX.

## Common Attack Vectors
- Dangling CNAME to a deprovisioned SaaS (object storage, static hosting, PaaS, help desks, CDNs)
- Dangling NS delegation to a zone that no longer exists at the provider (full-zone takeover)
- Dangling A/AAAA to released cloud IP addresses or elastic IPs
- Expired registrar domains used as a CNAME target
- MX records pointing at an unclaimed mail domain
- Wildcard DNS combined with a claimable service
- Dangling references in scripts, CSS and OAuth redirect allow-lists

## Testing Approach
Enumerate subdomains from certificate transparency, passive DNS and your own resolver. Resolve each name and record the CNAME chain. A takeover candidate has a CNAME to a provider and an HTTP response matching that provider's "unclaimed" fingerprint, or `NXDOMAIN` on the CNAME target. Verify that the provider allows claiming the resource and that the program's scope includes the host. Prove control only with a harmless, unlinked file (for example a text file with a unique marker at an unguessable path), never with defacement. Remove the claimed resource when finished and report promptly.

## Remediation

### 1. **Decommission in the Right Order**
- Remove or update the DNS record before deleting the cloud resource it points to, and wait at least the record's TTL for the change to propagate. Deleting the resource first leaves a window in which anyone can claim it
- If removing a record immediately would break links or bookmarks, point it to a server you control that returns a redirect or maintenance page, then remove it later
- Check every record type that can dangle: `CNAME`, `A`, `NS` and `MX`. Delegations (`NS`) to a third-party DNS provider whose account is closed, and `MX` records that point to deprovisioned mail services, are especially dangerous

### 2. **Keep a DNS Inventory Linked to Resource Ownership**
- Record for each DNS record what resource it points to, which team owns that resource, which project it belongs to, when it was created and expected to be retired, and why it exists
- Update it during every infrastructure change. Managing DNS records and cloud resources together in infrastructure as code can serve as a living inventory
- Include zones inherited through mergers and acquisitions, and temporary names created for tests and demos

### 3. **Detect Dangling Records Automatically**
- Scan all DNS records on a schedule, daily or weekly, to check that targets still exist and respond with expected content and not a provider's default error page
- Add DNS checks to deployment and teardown pipelines, so decommissioning is not complete until the associated records are gone
- Alert when new `CNAME` records are created and when targets return `404`, `NXDOMAIN` or provider error pages
- Use maintained scanners and the community reference of which services are claimable, because provider behavior changes

### 4. **Use Provider Domain Verification Where Offered**
- Where a provider lets you verify domain ownership before a custom domain can be attached, use it and keep the verification record in place as long as the DNS record exists, including after the resource is decommissioned
- Check each provider's current behavior, because verification scope differs (for example, not every deeper name covered by wildcard DNS is protected)

### 5. **Restrict Wildcard DNS Records**
- Avoid wildcard records unless absolutely necessary, because they resolve for any subdomain, including services that no longer exist
- If required, scope them as narrowly as possible, put a reverse proxy or load balancer with an allowlist of valid host names in front, and monitor Certificate Transparency logs for unexpected certificates

### 6. **Follow a Decommissioning Checklist**
- Identify all DNS records for the service, update or remove them, wait for propagation, then decommission the resource
- Revoke or let expire certificates issued for the subdomain, and update the DNS inventory
- Remove the subdomain from OAuth redirect allowlists, CSP directives and CORS configurations
- Verify that the name no longer resolves to the old content, and run a takeover scan to confirm it is not claimable

### 7. **Limit the Damage of a Takeover**
- **Cookies:** do not scope session cookies to the parent domain unless necessary. Set them on the specific host name and use the `__Host-` cookie prefix where possible
- **Content Security Policy:** list trusted subdomains explicitly and do not use `*.example.com`, because a taken-over subdomain would match the wildcard
- **CORS:** validate origins against an explicit allowlist instead of wildcard subdomain patterns
- **OAuth and SSO:** use exact-match redirect URIs, not subdomain patterns
- **Email:** review SPF records that include mechanisms matching infrastructure you no longer control

### 8. **Monitor and Respond**
- Watch for signs of takeover: unexpected content or parking pages on a subdomain, certificates issued to unknown parties in Certificate Transparency logs, a subdomain resolving outside your known infrastructure, and DMARC reports showing mail you did not send
- If a takeover is found, remove the DNS record immediately, revoke certificates issued during the takeover, assess the impact on cookies, OAuth and email, notify affected users if data may have been exposed, and scan all zones for other dangling records
- Find the process gap that allowed the dangling record and fix the decommissioning procedure

**Related OWASP cheat sheets:** [Subdomain Takeover Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Subdomain_Takeover_Prevention_Cheat_Sheet.html), [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Content Security Policy](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html), [OAuth 2.0 Protocol](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html) and [Infrastructure as Code Security](https://cheatsheetseries.owasp.org/cheatsheets/Infrastructure_as_Code_Security_Cheat_Sheet.html).

## Payloads
See `subdomain-takeover-payloads.txt` for fingerprints, DNS checks and proof-of-control markers. These are detection aids, not a guarantee of exploitability; always confirm the claim process at the provider.

## References
- [OWASP WSTG-CONF-10: Test for Subdomain Takeover](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/02-Configuration_and_Deployment_Management_Testing/10-Test_for_Subdomain_Takeover)
- [CWE-284: Improper Access Control](https://cwe.mitre.org/data/definitions/284.html)
- [OWASP WSTG: Test for Subdomain Takeover](https://owasp.org/www-project-web-security-testing-guide/)
- [can-i-take-over-xyz (community fingerprint list)](https://github.com/EdOverflow/can-i-take-over-xyz)
- [MDN: CNAME and DNS](https://developer.mozilla.org/en-US/docs/Glossary/CNAME)

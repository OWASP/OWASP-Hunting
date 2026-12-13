# Open Redirect

## Description
Open redirect vulnerabilities occur when a web application accepts user-controlled input that specifies a link to an external site and uses that link in a redirect. This can be used for phishing attacks or to bypass security controls.

## Common Attack Vectors
- URL parameters (redirect, url, return, next)
- Login/logout redirect parameters
- OAuth callback URLs
- Error page redirects

## Testing Approach
Submit external URLs in redirect parameters to test if the application redirects to arbitrary external sites.

## Remediation

### 1. **Avoid User-Supplied Redirect URLs**
- Redirect to fixed destinations, or accept a short key (for example `?next=orders`) and map it to a URL on the server
- Store the return location in the session before login instead of passing it in a parameter

### 2. **Allow Only Relative Paths or Allowlisted Hosts**
- If a URL must be accepted, parse it with a standard URL parser and allow either a relative path that starts with a single `/`, or an absolute `https` URL whose exact host is on an allowlist
- Reject scheme-relative URLs (`//evil.test`), backslash forms (`/\evil.test`), `javascript:` and `data:` schemes, user-info tricks (`https://trusted@evil.test`) and encoded variants
- Do not use `startsWith`, `contains` or unanchored regular expressions to compare hosts

### 3. **Check After Decoding, and Use the Parsed Value**
- Validate the fully decoded URL, and redirect to the URL you validated (rebuilt from its parsed parts), not the original string

### 4. **Confirm External Redirects**
- When users must be sent to arbitrary external sites, show an interstitial page that displays the destination and asks for confirmation

### 5. **Register OAuth Redirect URIs Exactly**
- In OAuth and SSO flows, compare `redirect_uri` against pre-registered values with an exact string match, as OAuth 2.0 Security Best Current Practice requires

**Related OWASP references:** [Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html) and [WSTG: Testing for Client-side URL Redirect](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side_Testing/04-Testing_for_Client-side_URL_Redirect). See also [RFC 9700 (OAuth 2.0 Security BCP)](https://www.rfc-editor.org/rfc/rfc9700).

## Payloads
See `open-redirect-payloads.txt` for a comprehensive list of open redirect payloads.

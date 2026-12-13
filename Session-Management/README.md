# Session Management

## Description
Session management binds browser state and tokens to an authenticated identity over time. Testing must cover rotation, expiry, logout, recovery, privilege changes and refresh-token reuse rather than only token shape.

## Common Attack Vectors
- Session fixation across authentication and step-up
- Logout and global revocation
- Idle versus absolute expiry
- Refresh-token rotation and reuse
- Concurrent sessions and device removal
- Cookie scope, duplicate names and transport precedence
- Recovery, password change and privilege transitions

## Testing Approach
Use two browser profiles and locally issued test sessions. Capture token identifiers privately and compare rotation without committing real values. The payload file contains placeholders, endpoint templates and sequences; it is not a password list. Use the fixture clock to test expiry instead of waiting or generating traffic.

Verify authorization through a fresh server request after every lifecycle event. Browser back navigation and cached content do not prove a revoked server session still works. Immediate access-token invalidation is deployment-dependent: document the promised revocation policy and distinguish short-lived stateless access tokens from server sessions and refresh tokens. Treat cookie flags as controls whose actual consequences need browser validation.

## Remediation

### 1. **Use a Maintained Session Implementation and Strong Session IDs**
- Use your framework's built-in session management instead of building your own, keep it up to date, and review its default configuration
- If you must generate IDs yourself, use a cryptographically secure random number generator and at least 128 bits of size. Session IDs need at least 64 bits of entropy, and any fixed or predictable part reduces it
- Make the ID a meaningless identifier. Keep user data, roles, privileges and timeouts in server-side session state, never in the ID
- Use a generic name for the session cookie instead of the framework default, which can be fingerprinted

### 2. **Accept Only Server-Issued IDs, Only from Cookies**
- Use strict session management: never accept a session ID the server did not create, and do not create a session for an arbitrary ID the client supplies
- Accept session IDs only through cookies, and refuse them in URLs or other parameters, which can leak through links, logs, history and the `Referer` header and enable fixation
- Treat the session ID as untrusted input, and validate it. If several cookies make up a session, verify all of them and the relationship between them

### 3. **Renew the Session ID When Privileges Change**
- Issue a new session ID after authentication and after any other change of privilege level, including step-up authentication, so that an ID set before login cannot be used afterwards
- Consider using different cookie names before and after authentication, so anonymous and authenticated state are not mixed
- Require reauthentication after high-risk events such as changing a password or email address, account recovery, and sign-ins from new devices

### 4. **Set Restrictive Cookie Attributes**
- Set `Secure` so the cookie is only sent over HTTPS, and `HttpOnly` so scripts cannot read it. `HttpOnly` limits theft through XSS but does not stop other abuse of a session
- Set `SameSite` as defense in depth against CSRF, not as the only protection
- Do not set the `Domain` attribute, and keep `Path` as narrow as the application allows, so the cookie is not shared with other subdomains and applications. Do not mix applications of different security levels on one domain
- Use the `__Host-` cookie name prefix for session cookies where possible
- Use non-persistent cookies where login does not need to survive browser restarts, and do not rely on the browser closing to end a session

### 5. **Use HTTPS for the Whole Session**
- Serve the whole session over HTTPS, not only the login page, and use HTTP Strict Transport Security
- Do not move a session between HTTP and HTTPS. When redirecting to HTTPS, set or regenerate the cookie after the redirect
- Do not mix encrypted and unencrypted content on the same page or host

### 6. **Enforce Idle and Absolute Timeouts on the Server**
- Give every session an idle timeout and an absolute timeout, and enforce both on the server. Never trust a client-side timer or token field for expiry
- Choose values by risk. Typical idle timeouts range from 2 to 5 minutes for high-value applications and 15 to 30 minutes for low-risk ones. Document the values and the reasons for them
- Optionally renew the session ID periodically (a renewal timeout) so a stolen ID is useful for a shorter time
- On expiry, invalidate the session on the server and clear the cookie on the client

### 7. **Make Logout and Revocation Complete**
- Provide a visible logout control on every page. Logout must destroy the session on the server, not only clear the cookie
- Revoke every ID that belongs to the same logical session, including IDs from rotation and any still accepted during a grace period
- Set cache policy headers on sensitive pages, so private content is not available from the browser cache after logout. Use `Clear-Site-Data` where it fits
- Do not depend on browser-close events to log users out

### 8. **Handle Refresh Tokens and Concurrent Sessions**
- Sender-constrain refresh tokens, or rotate them on every use and invalidate the old one immediately, so reuse of a token can be detected. See the OAuth-OIDC category and the OAuth 2.0 cheat sheet
- Decide whether simultaneous logins are allowed. If not, end the earlier session at each new login or ask the user which to keep
- Let users see their active sessions and end them remotely, and notify them of concurrent logins. Protect administrative interfaces that manage sessions, because they allow impersonation

### 9. **Protect Session Storage**
- Restrict access to the session store, and encrypt its backups and replicas
- If read-only exposure of the store is part of your threat model, store a one-way hash of the session secret instead of the raw value, so that the stored data cannot be replayed

### 10. **Detect and Log Session Attacks**
- Log creation, renewal and destruction of sessions with timestamp, source IP address, resource, event type and result. Do not log session IDs or other sensitive values
- Detect and respond to repeated attempts with different session IDs, and to anomalies such as manipulated IDs
- Bind sessions to client properties such as IP address or User-Agent only as a detection signal, because a skilled attacker can reuse them

**Related OWASP cheat sheets:** [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [OAuth 2.0 Protocol](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) and [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html). See also [CWE-384: Session Fixation](https://cwe.mitre.org/data/definitions/384.html) and [CWE-613: Insufficient Session Expiration](https://cwe.mitre.org/data/definitions/613.html).

## Payloads
See `session-management-payloads.txt` for lifecycle sequences, token-placement controls and harmless preference requests. Use OAuth-OIDC for flow binding and JWT-Vulnerabilities for signed claim validation.

## References
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)

# JWT (JSON Web Token) Vulnerabilities

## Description
JWT vulnerabilities occur when JSON Web Tokens are improperly implemented or validated, allowing attackers to forge tokens, escalate privileges, or bypass authentication mechanisms. JWTs are widely used for authentication and authorization in modern web applications.

## Common Vulnerabilities
- **None Algorithm** - Setting `alg` to `none` to bypass signature verification
- **Algorithm Confusion** - Switching from RS256 to HS256
- **Weak Secret Key** - Using weak or default secrets for HMAC
- **Key Injection** - Injecting public key in JWK header
- **Token Expiration** - Missing or improper `exp` validation
- **SQL Injection in Claims** - Injecting SQL in JWT claims
- **XSS in Claims** - Storing and reflecting XSS payloads in JWT

## JWT Structure
```
header.payload.signature
```
- **Header**: Contains algorithm and token type
- **Payload**: Contains claims (user data)
- **Signature**: Cryptographic signature

## Common Attack Vectors
- Authentication endpoints
- Authorization headers
- Cookie-based JWT storage
- URL parameters with JWT
- Local/Session storage

## Impact
- Authentication bypass
- Privilege escalation
- Account takeover
- Access to unauthorized resources
- Identity spoofing

## Testing Approach
1. Decode the JWT to examine header and payload
2. Test with `alg: none` in header
3. Test algorithm confusion (RS256 → HS256)
4. Brute force weak secrets
5. Modify claims (user ID, role, permissions)
6. Test token expiration validation
7. Check for sensitive data exposure in payload

## Remediation

### 1. **Pin the Accepted Algorithms**
- Configure the verifier with an explicit allowlist of algorithms, and never let the token's `alg` header choose how it is verified
- Reject `alg: none` and any unsecured JWT, unless the application explicitly asks for one
- Bind each key to exactly one algorithm, so a public RSA or EC key can never be used as an HMAC secret (RS256 to HS256 confusion)

### 2. **Use Strong, Separate Keys**
- Generate HMAC secrets with a cryptographically secure random generator, at least as long as the hash output, and never use a password or a default value
- Prefer asymmetric signatures when several services verify tokens, so verifiers do not hold the signing key
- Use separate keys per issuer and per token type, and rotate keys with a `kid` for each one

### 3. **Never Trust Key Material Named in the Token**
- Ignore `jwk`, `x5c` and similar headers unless they are anchored to a trusted issuer's key set
- Fetch `jku` or `x5u` key sets only from an allowlist of URLs, and send no cookies or credentials with that request
- Treat `kid` as untrusted input: look it up only in your own key store, and validate it before using it in a file path, query or URL

### 4. **Validate Every Claim the Application Relies On**
- Check `exp` on every request and reject expired tokens, allowing only a small clock skew. Check `nbf` and `iat` where they are used
- Require `iss` to match an expected issuer exactly, and pick verification keys by that issuer rather than from a combined key set
- Require `aud` to contain your own service identifier, and reject tokens that are missing it or name someone else
- Confirm that `sub` refers to a valid, active subject in your application

### 5. **Keep Token Types Apart**
- Set and enforce an explicit `typ` for each kind of token (for example access tokens versus ID tokens or email links)
- Make the validation rules for different token types mutually exclusive, using `typ`, audience, issuer or keys, so one kind of token is never accepted as another

### 6. **Plan for Revocation and Replay**
- Keep access tokens short-lived, and use refresh tokens that can be revoked or server-side sessions where immediate revocation is needed
- Where tokens must be revoked before they expire, check a denylist keyed on `jti` and `iss`, or a token status list
- Where replay of a stolen token is a concern, sender-constrain tokens with DPoP or mutual TLS

### 7. **Treat Claims as Untrusted Data After Verification**
- A valid signature proves who issued the token, not that its values are safe. Use parameterized queries for any claim used in a database lookup, and encode claims before rendering them in HTML
- Do not put secrets or sensitive personal data in a signed JWT, because anyone holding it can read the payload. Use JWE, with an allowlist of `alg` and `enc` pairs, only when the payload must be confidential

### 8. **Reject the Whole Token on Any Failure**
- If a signature, decryption or claim check fails, reject the whole token, including every layer of a nested JWT
- Use a maintained library that implements these checks, and keep it updated

**Related OWASP cheat sheets:** [JSON Web Token](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_Cheat_Sheet.html), [Query Parameterization](https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html) and [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html). Specifications: [RFC 8725 (JWT Best Current Practices)](https://www.rfc-editor.org/rfc/rfc8725) and [RFC 7519 (JWT)](https://www.rfc-editor.org/rfc/rfc7519).

## Payloads
See `jwt-vulnerabilities-payloads.txt` for a comprehensive list of JWT attack payloads.

## Additional Payloads
See `claim-lifecycle-payloads.txt` for issuer/audience/type claim replacements, key-selection headers and replay/revocation request variants. Select the section matching the target input context. Claim replacements require a token signed by the lab issuer; compare acceptance against the documented issuer, audience and lifecycle policy.

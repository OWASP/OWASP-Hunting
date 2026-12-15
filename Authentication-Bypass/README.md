# Authentication Bypass

## Description
Authentication bypass vulnerabilities allow an attacker to gain access to a system without providing valid credentials. These vulnerabilities can result from flawed authentication logic, improper session management, or weak authentication mechanisms.

## Common Attack Vectors
- Login forms
- Password reset functionality
- Multi-factor authentication
- Session tokens
- JWT tokens
- OAuth flows

## Testing Approach
Test authentication mechanisms for logical flaws, parameter manipulation, and bypass techniques that allow unauthorized access.

## Related Resources
For comprehensive password reset vulnerability testing, see the **[Password Reset](../Password-Reset/)** directory which contains detailed PoC examples and specialized payloads for password reset attacks.

## Remediation

### 1. **Enforce Authentication on the Server for Every Request**
- Check authentication in a central filter or middleware that protects every route by default, with an explicit allowlist of public routes
- Never rely on client-side checks, hidden fields, redirects or parameters such as `authenticated=true` or `role=admin`
- Apply the same checks to every HTTP method, API version and alternate path to the same resource

### 2. **Make the Login Flow Fail Closed**
- Treat any error, exception or missing value during credential checks as a failed login
- Compare credentials with a constant-time check against a properly hashed password, and return the same generic message for an unknown user and a wrong password
- Use a vetted authentication framework instead of custom login logic where possible

### 3. **Complete Multi-Step Flows in Order**
- Track the progress of multi-step flows (password, then MFA, then consent) on the server, and only create a full session after every required step succeeds
- Do not let a client skip a step by calling a later endpoint directly or by changing a step parameter
- Bind one-time codes and reset tokens to the user and the flow they were issued for, make them single-use and short-lived, and limit attempts

### 4. **Issue Fresh Sessions After Login**
- Generate a new session identifier after successful authentication and after any privilege change, and invalidate the old one
- Use session cookies with `Secure`, `HttpOnly` and an appropriate `SameSite` attribute, and expire sessions on the server

### 5. **Validate Tokens and Federated Logins Fully**
- Verify the signature, algorithm, issuer, audience and expiry of every token before trusting its claims (see the JWT-Vulnerabilities category)
- For OAuth and OpenID Connect, validate `state`, `nonce` and the ID token, and identify users by issuer and subject (see the OAuth-OIDC category)

### 6. **Limit Guessing and Monitor Failures**
- Rate-limit and progressively delay failed logins, MFA codes and reset attempts per account and per source
- Log authentication failures and unusual successes, and alert on patterns such as many accounts failing from one source

**Related OWASP cheat sheets:** [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html), [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) and [Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## Payloads
See `auth-bypass-payloads.txt` for a comprehensive list of authentication bypass payloads and techniques.

## References
- [OWASP Top 10:2021 A07:2021 Identification and Authentication Failures](https://top10.owasp.org/2021/A07_2021-Identification_and_Authentication_Failures/)
- [OWASP Web Security Testing Guide WSTG-ATHN-03: Testing for Bypassing Authentication Schema](https://wstg.owasp.org/latest/08-Authentication/03-Bypassing_Authentication_Schema/)
- [CWE-287: Improper Authentication](https://cwe.mitre.org/data/definitions/287.html)
- [CWE-288: Authentication Bypass Using an Alternate Path or Channel](https://cwe.mitre.org/data/definitions/288.html)
- [CWE-306: Missing Authentication for Critical Functionality](https://cwe.mitre.org/data/definitions/306.html)
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)

# Weak Passwords

## Description
Weak password vulnerabilities occur when systems allow or use passwords that are easily guessable or commonly used. This includes default passwords, dictionary words, and simple patterns that can be easily compromised through brute force or dictionary attacks.

## Common Attack Vectors
- Login forms
- Account creation
- Password reset
- Administrative interfaces
- Default credentials on devices/services

## Testing Approach
Test systems with common weak passwords, default credentials, and dictionary words to identify weak password policies or default configurations.

## Remediation

### 1. **Set a Length-Based Password Policy**
- Enforce a minimum length. Passwords shorter than 8 characters are considered weak when MFA is enabled, and shorter than 15 characters when it is not (NIST SP 800-63B)
- Allow a maximum length of at least 64 characters so users can use passphrases, and do not silently truncate passwords
- Allow all characters, including Unicode and whitespace. Do not impose composition rules such as required upper-case letters, digits or symbols
- Avoid forced periodic password changes. Require a change when there is evidence of compromise, and encourage strong passwords and MFA instead

### 2. **Block Common and Breached Passwords**
- Reject passwords found in lists of common or previously breached passwords, for example through the Pwned Passwords service or a copy you host yourself, at registration, password change and reset
- Check the age and quality of any password list you use, because lists are not guaranteed to be up to date
- Consider a password strength meter to help users choose better passwords

### 3. **Remove Default and Shared Credentials**
- Remove default accounts and databases, and change default credentials on devices, services and administrative interfaces before they are reachable
- Do not allow sensitive internal accounts, such as those used between a front end and a backend or database, to log in through any front-end user interface
- Do not use the same authentication system for internal access and for public access

### 4. **Store Passwords with a Password Hashing Algorithm**
- Hash passwords with a slow, adaptive algorithm such as Argon2id, with a unique salt and a tuned work factor. See the Weak-Cryptography category
- Compare hashes with a safe comparison function, and transmit passwords only over TLS

### 5. **Slow Down Guessing**
- Offer and encourage MFA, which is the strongest defense against brute force, credential stuffing and password spraying, and require it for administrative users
- Throttle login attempts. Count failed logins per account, not only per source IP address, so distributing the attack across many addresses does not avoid the limit
- Choose lockout threshold, observation window and duration deliberately. Consider exponential lockout durations, and design it so lockout cannot be abused to deny service to other users, for example by letting the forgotten-password flow still work
- Use CAPTCHA only as an additional layer, because many implementations can be solved automatically or outsourced
- Return the same generic response and similar timing for existing and non-existing accounts, so usernames cannot be enumerated

### 6. **Secure Password Change and Recovery**
- Require the current password, and an active authenticated session, to change a password
- Make recovery no weaker than normal authentication. See the Password-Reset category

### 7. **Log and Monitor Authentication**
- Log and review all failed logins, password failures and account lockouts, and alert in real time on attack patterns
- Defend against credential stuffing and password spraying with the controls in the Credential Stuffing Prevention cheat sheet

**Related OWASP cheat sheets:** [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Credential Stuffing Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html), [Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html), [Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) and [Database Security](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html). See also [CWE-521: Weak Password Requirements](https://cwe.mitre.org/data/definitions/521.html) and [CWE-1392: Use of Default Credentials](https://cwe.mitre.org/data/definitions/1392.html).

## Payloads
See `weak-passwords-payloads.txt` for a comprehensive list of common weak passwords and default credentials.

## Additional Payloads
See `weak-passwords-extended.txt` for About 390 additional common passwords, keyboard walks, service defaults, season/month patterns, leet mutations and company-name templates for password-policy and brute-force resistance tests.

## References
- [OWASP Top 10:2021 A07:2021 Identification and Authentication Failures](https://top10.owasp.org/A07_2021-Identification_and_Authentication_Failures/)

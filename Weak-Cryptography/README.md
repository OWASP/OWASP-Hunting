# Weak Cryptography

## Description
Weak cryptography vulnerabilities occur when applications use outdated, weak, or improperly implemented cryptographic algorithms and protocols. This can lead to data exposure, man-in-the-middle attacks, and other security breaches.

## Common Issues
- Use of weak hashing algorithms (MD5, SHA1)
- Weak encryption algorithms (DES, RC4)
- Hardcoded cryptographic keys
- Insufficient key lengths
- Improper SSL/TLS configuration
- Predictable random number generation

## Testing Approach
Identify cryptographic implementations and test for weak algorithms, hardcoded secrets, and improper configurations.

## Remediation

### 1. **Use Strong, Standard Algorithms and Key Sizes**
- For symmetric encryption, use AES with a key of at least 128 bits, ideally 256 bits, and replace weak or obsolete ciphers such as DES and RC4
- Use authenticated cipher modes such as GCM or CCM, which protect integrity and authenticity as well as confidentiality. If only CTR or CBC is available, add separate authentication such as Encrypt-then-MAC. Do not use ECB outside of very specific circumstances
- Where RSA encryption is still required, use at least 2048-bit keys and the OAEP padding scheme from a maintained library
- Never design your own cryptographic algorithm, and use well-maintained libraries instead of implementing primitives yourself

### 2. **Store Passwords with a Password Hashing Algorithm**
- Hash passwords with a slow, adaptive algorithm such as Argon2id, scrypt, bcrypt or PBKDF2 and a tuned work factor, and do not store them with fast hashes such as MD5 or SHA-1 or with reversible encryption
- Prefer Argon2id for new applications. Use bcrypt only for legacy systems, with a work factor of 10 or more and a limit of 72 bytes on the password. Use PBKDF2 with HMAC-SHA-256 if FIPS compliance is required
- Use a unique random salt per password. Modern libraries generate and manage it for you
- Consider a pepper stored separately from the database, in a vault or HSM, as extra defense in depth
- Upgrade legacy hashes: re-hash a password with the new algorithm when the user next signs in, and plan for hashing algorithms to change again

### 3. **Generate Random Values with a CSPRNG**
- Use a cryptographically secure random number generator for keys, IVs, salts, session identifiers and reset or CSRF tokens. General-purpose generators such as `rand()` or `Math.random()` must not be used for anything security-critical
- Do not assume UUIDs are unpredictable: version 1 UUIDs are built from a timestamp and a MAC address, and whether version 4 UUIDs are random depends on the implementation

### 4. **Never Hardcode Keys**
- Do not commit cryptographic keys, secrets or API keys to source code repositories, or embed them in binaries, container images or configuration files
- Generate keys with a cryptographically secure function, not from common words or phrases
- Keep keys apart from the data they protect, and use independent keys for independent purposes

### 5. **Store and Manage Keys Properly**
- Use the secure key storage provided by the platform: an HSM or virtual HSM, or a cloud key vault or key management service
- Define and test processes for generating, distributing, rotating and decommissioning keys
- Rotate keys when compromise is suspected or after a defined cryptoperiod, before the limits of the cipher mode are reached, and when a new attack on the algorithm is announced
- Build the code and processes to rotate keys and change algorithms or libraries before you need them

### 6. **Configure TLS Securely**
- Default to TLS 1.3 and allow TLS 1.2 only for compatibility. Disable SSL 2.0 and 3.0 and TLS 1.0 and 1.1
- Support only strong AEAD cipher suites. Disable null, anonymous and export ciphers, and RSA key transport and static Diffie-Hellman, which do not provide forward secrecy
- Disable TLS compression
- Keep TLS libraries patched, because the libraries themselves have had serious vulnerabilities
- Test the configuration with a TLS scanner, for example the OWASP Web Security Testing Guide's TLS tests

### 7. **Use Sound Certificates and Enforce HTTPS**
- Use certificates signed with SHA-256 and strong keys, with correct domain names, and protect the private keys with filesystem permissions and other controls
- Do not mix TLS and non-TLS content, and serve all pages over TLS
- Set the `Secure` attribute on cookies and use HTTP Strict Transport Security

### 8. **Do Not Rely on Encryption Alone**
- Design the application to stay secure even if a cryptographic control fails: protect encrypted data with access control and do not rely on encrypted URL parameters for security
- Minimize the sensitive data you store, because data you do not keep cannot be exposed

**Related OWASP cheat sheets:** [Cryptographic Storage](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html), [Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Key Management](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html), [Transport Layer Security](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) and [HTTP Strict Transport Security](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html). See also the [OWASP Web Security Testing Guide: Testing for Weak TLS](https://owasp.org/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/09-Testing_for_Weak_Cryptography/01-Testing_for_Weak_Transport_Layer_Security) and [CWE-327](https://cwe.mitre.org/data/definitions/327.html).

## Payloads
See `weak-crypto-payloads.txt` for a comprehensive list of weak cryptography indicators and test cases.

## References
- [OWASP Top 10:2021 A02:2021 Cryptographic Failures](https://top10.owasp.org/A02_2021-Cryptographic_Failures/)

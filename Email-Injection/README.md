# Email (SMTP, IMAP and MIME) Injection

## Description
Email injection occurs when user input is placed into a mail message or protocol command without stripping CR/LF or MIME structure. Typical sinks are contact and invite forms, password-reset mailers, "send to a friend" features and webmail clients (IMAP/SMTP command injection). Impact includes spamming, phishing from a trusted sender, reset-link redirection, header spoofing and data exfiltration via added recipients.

## Common Attack Vectors
- To, From, Subject, Reply-To and custom headers built from form input
- Additional `Cc:` and `Bcc:` recipients added with CR/LF
- Body injection through a header that ends the header block early
- MIME boundary and content-type manipulation, HTML injection in HTML email
- IMAP/SMTP command injection in webmail and mail-proxy features
- Email-address parsing differences (quoted local parts, comments, encoded words) that bypass validation or domain allow-lists
- Password-reset and invitation mailers where the recipient can be duplicated

## Testing Approach
Use mailboxes you own. Add a second recipient you control through a CRLF in the field and check which mailbox receives the message and with what headers. Compare how the validator and the mail library parse the same address; mismatches create allow-list bypasses. For webmail and mail proxies, inject protocol commands such as `NOOP` and observe protocol-level errors. Do not email third parties or send bulk messages.

## Remediation

### 1. **Never Build Mail Headers or Protocol Commands from Raw Input**
- Create messages and set recipients, subject and headers through your mail library's API, not by concatenating strings into a header block
- Reject or strip carriage return (CR) and line feed (LF) in every value that goes into a header such as `To`, `From`, `Subject`, `Reply-To` or a custom header. A CR/LF is what lets an attacker end a header line and add `Cc:` or `Bcc:` recipients, or end the header block early and inject a body
- Never pass user input into raw IMAP or SMTP commands in webmail and mail-proxy features. Use the library's commands with validated, typed parameters

### 2. **Control the Sender and Recipients on the Server**
- Let users supply only the values the feature needs, and set the sender and the recipient list in server-side code. Contact forms, invitations and "send to a friend" features should not allow extra recipients

### 3. **Validate and Parse Addresses Consistently**
- Use a well-tested library to validate addresses instead of a custom regular expression, accept the broad range of valid formats, and reject only clearly malformed input
- Parse addresses with the same logic in validation and in sending. If the validator and the mail library read the same address differently, domain allow-lists can be bypassed
- Normalize Unicode input, convert internationalized domains to punycode for comparison, and be cautious with homoglyphs and internationalized local parts

### 4. **Encode Untrusted Data in HTML Email**
- Encode untrusted data before putting it into an HTML email body, as for a web page. See the XSS category

### 5. **Harden Reset, Invitation and Address-Change Mailers**
- Use single-use, time-limited tokens for password reset and verification mail, invalidate them after use or expiry, and rate limit requests
- Do not disclose whether an address exists, and avoid timing differences between valid and invalid cases
- Require re-authentication to change an email address, notify the existing address and confirm the new one

### 6. **Monitor and Log Safely**
- Log verification attempts and failures, monitor reset activity, and alert on abnormal sending patterns
- Mask email addresses in logs, and never log tokens or full verification or reset URLs

**Related OWASP cheat sheets:** [Email Validation and Verification](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html), [Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html), [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) and [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html). See also the [OWASP Web Security Testing Guide: IMAP/SMTP Injection](https://github.com/OWASP/wstg/blob/master/document/11-Injection/22-IMAP_SMTP_Injection.md) and [RFC 5322](https://www.rfc-editor.org/rfc/rfc5322.html).

## Payloads
See `email-injection-payloads.txt`. Replace the addresses with mailboxes you control.

## Local email subject round-trip check

Use Python 3's standard library to check that ordinary subject text survives serialization and parsing. This example builds and parses messages in memory without sending mail.

```python
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser

subjects = ("Daily status", 'He said "hello"', "Café meeting")

for subject in subjects:
    message = EmailMessage(policy=policy.default)
    message["Subject"] = subject
    parsed = BytesParser(policy=policy.default).parsebytes(message.as_bytes())
    assert parsed.get_all("Subject", []) == [subject]

print("All three subjects round-tripped exactly once.")
```

A passing run prints the success line after verifying that each parsed message has exactly one `Subject` field and its decoded value matches the original, including the quotes and accent. This checks ordinary subject handling.

## References
- [OWASP Top 10:2021 A03:2021 Injection](https://owasp.org/Top10/A03_2021-Injection/)
- [CWE-93: Improper Neutralization of CRLF Sequences ('CRLF Injection')](https://cwe.mitre.org/data/definitions/93.html)
- [CWE-88: Improper Neutralization of Argument Delimiters in a Command ('Argument Injection')](https://cwe.mitre.org/data/definitions/88.html)
- [OWASP WSTG: Testing for IMAP/SMTP Injection](https://owasp.org/www-project-web-security-testing-guide/)
- [RFC 5322: Internet Message Format](https://www.rfc-editor.org/rfc/rfc5322.html)
- [RFC 3501: IMAP4rev1](https://www.rfc-editor.org/rfc/rfc3501.html)

# SAML Vulnerabilities

## Description
SAML implementation flaws arise when a service provider consumes an assertion that was not correctly signed, bound to its request, intended for its audience, or still valid. XML structure and signature verification must refer to the same assertion.

## Common Attack Vectors
- Response and assertion signature enforcement
- XML signature wrapping and duplicate ID handling
- Issuer, audience, destination and recipient validation
- InResponseTo binding and unsolicited responses
- Assertion replay, expiry and authentication context
- Untrusted certificates and metadata
- RelayState validation

## Testing Approach
Use a local identity provider, a service provider and two test identities. Capture a valid response as the positive control. Change one field at a time. Structural or signature mutations should fail verification; use the trusted lab identity provider to re-sign claim mutations when testing downstream claim validation. XML fragments in the payload file replace matching elements in that captured response; they are not complete signed assertions. Base64-encode the complete XML for HTTP-POST binding and URL-encode form values. Redirect binding additionally requires the correct binding-specific compression and signature handling.

For wrapping tests, verify that the application consumes the same assertion that the signature verified. A parse error, a login page or an HTTP 200 alone proves no bypass. Record the resulting test identity and rejection reason. Replay a captured test assertion twice within its validity window and verify single-use enforcement where required. Never reuse real users' assertions.

## Remediation

### 1. **Use a Maintained SAML Library**
- Use a well-maintained SAML library and keep it current, instead of writing your own XML signature or assertion handling

### 2. **Require and Verify Signatures Correctly**
- Require a valid signature on the assertion (or the whole response), and reject unsigned assertions and weak algorithms such as SHA-1
- Verify signatures only with the certificate from the identity provider's trusted metadata, never with a key or certificate included in the message

### 3. **Process the Same Element You Verified**
- Use only the assertion that the signature covers, selected by the verified reference, rather than searching the document again by tag name or ID
- Validate the response against the SAML schema, reject documents with duplicate IDs, and disable DTDs and external entities in the XML parser

### 4. **Validate Every Condition**
- Check `Issuer`, `Audience`, `Destination` and `Recipient` against your own configured values
- Enforce `NotBefore`, `NotOnOrAfter` and `SubjectConfirmationData` limits with a small clock skew

### 5. **Bind Responses to Requests and Prevent Replay**
- Check `InResponseTo` against the request your service provider sent, and reject unsolicited responses unless you deliberately support IdP-initiated login
- Keep a cache of assertion IDs until they expire and reject any ID seen before

### 6. **Validate RelayState and Account Mapping**
- Treat `RelayState` as an untrusted redirect and allow only local paths or allowlisted URLs
- Map users by a stable, IdP-scoped identifier, and do not merge accounts just because an email address matches

**Related OWASP references:** [SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html) and [XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html). See also [OASIS SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

## Payloads
See `saml-vulnerabilities-payloads.txt` for element replacements and bounded request sequences. Replace lab URLs, timestamps and IDs with values from the fixture. Unsigned examples are negative controls, not signature bypasses.

## References
- [OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html)
- [OASIS SAML 2.0 Specifications](https://docs.oasis-open.org/security/saml/v2.0/)

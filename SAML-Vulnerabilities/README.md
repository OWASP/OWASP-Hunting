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

## Local Metadata Parsing Check

Before testing signature or binding flaws, confirm the baseline: the service provider reads the fields it relies on from metadata, and metadata with a mandatory field missing is rejected with a clear error. The script below parses a synthetic SAML 2.0 metadata document with one entity identifier and one assertion consumer service, then three copies that each lack one mandatory field. It uses only the Python standard library and reads nothing from the network.

```python
import xml.etree.ElementTree as ET

MD = "urn:oasis:names:tc:SAML:2.0:metadata"
SAML2 = "urn:oasis:names:tc:SAML:2.0:protocol"
POST = "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
ENTITY_ID, ACS_URL = "https://sp.example.test/metadata", "https://sp.example.test/acs"  # synthetic
VALID = f"""<md:EntityDescriptor xmlns:md="{MD}" entityID="{ENTITY_ID}">
  <md:SPSSODescriptor protocolSupportEnumeration="{SAML2}">
    <md:AssertionConsumerService index="0" Binding="{POST}" Location="{ACS_URL}"/>
  </md:SPSSODescriptor>
</md:EntityDescriptor>"""


class MetadataError(ValueError):
    pass


def read_metadata(xml_text):
    root = ET.fromstring(xml_text)  # a string, so nothing is fetched
    if root.tag != f"{{{MD}}}EntityDescriptor":
        raise MetadataError("root element is not md:EntityDescriptor")
    if not root.get("entityID"):
        raise MetadataError("EntityDescriptor is missing entityID")
    sp = root.find(f"{{{MD}}}SPSSODescriptor")
    if sp is None or SAML2 not in sp.get("protocolSupportEnumeration", "").split():
        raise MetadataError("no SPSSODescriptor that supports SAML 2.0")
    endpoints = []
    for acs in sp.findall(f"{{{MD}}}AssertionConsumerService"):
        missing = [name for name in ("index", "Binding", "Location") if not acs.get(name)]
        if missing:
            raise MetadataError(f"AssertionConsumerService is missing {', '.join(missing)}")
        endpoints.append((acs.get("Binding"), acs.get("Location")))
    if not endpoints:
        raise MetadataError("SPSSODescriptor has no AssertionConsumerService")
    return root.get("entityID"), endpoints


entity_id, endpoints = read_metadata(VALID)
assert (entity_id, endpoints) == (ENTITY_ID, [(POST, ACS_URL)]), (entity_id, endpoints)
print(f"{'valid metadata':<22} entityID={entity_id} ACS={endpoints[0][1]}")

BROKEN = {  # fixture -> expected error
    "no entityID": (VALID.replace(f' entityID="{ENTITY_ID}"', ""), "EntityDescriptor is missing entityID"),
    "no SAML 2.0 protocol": (VALID.replace(SAML2, ""), "no SPSSODescriptor that supports SAML 2.0"),
    "no ACS Location": (VALID.replace(f' Location="{ACS_URL}"', ""), "AssertionConsumerService is missing Location"),
}
for name, (xml_text, expected) in BROKEN.items():
    try:
        read_metadata(xml_text)
    except MetadataError as err:
        assert str(err) == expected, (name, str(err))
        print(f"{name:<22} rejected: {err}")
    else:
        raise AssertionError(f"{name}: metadata was accepted")
```

A passing run prints the following and exits with status 0:

```text
valid metadata         entityID=https://sp.example.test/metadata ACS=https://sp.example.test/acs
no entityID            rejected: EntityDescriptor is missing entityID
no SAML 2.0 protocol   rejected: no SPSSODescriptor that supports SAML 2.0
no ACS Location        rejected: AssertionConsumerService is missing Location
```

Any other result raises an `AssertionError`, for example if metadata without `entityID` is accepted. To check your own service provider, load the same fixtures through its metadata import and compare the fields it stores and the errors it reports. `xml.etree.ElementTree` does not fetch external entities; for metadata you did not write, use a hardened parser such as `defusedxml` (see `XXE/`).

## References
- [OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html)
- [OASIS SAML 2.0 Specifications](https://docs.oasis-open.org/security/saml/v2.0/)
- [OWASP Top 10:2021 A07 Identification and Authentication Failures](https://owasp.org/Top10/2021/A07_2021-Identification_and_Authentication_Failures/)
- [CWE-347: Improper Verification of Cryptographic Signature](https://cwe.mitre.org/data/definitions/347.html)
- [CWE-294: Authentication Bypass by Capture-replay](https://cwe.mitre.org/data/definitions/294.html)

# XML Injection

## Description
XML Injection vulnerabilities occur when user-supplied data is inserted into XML documents without proper validation or sanitization. This can lead to XML External Entity (XXE) attacks, XML injection attacks, and other security issues.

## Common Attack Vectors
- XML External Entity (XXE) injection
- XML structure manipulation
- SOAP injection
- XPath injection via XML
- XML Entity Expansion (Billion Laughs attack)

## Testing Approach
Test XML input fields, file uploads, and APIs that accept XML data. Try injecting malicious XML entities and structures to manipulate the application behavior.

## Local XML Text Escaping Round-Trip Fixtures
To verify that an XML serializer properly escapes ordinary text containing XML metacharacters (`&`, `<`) rather than interpolating raw markup, build a fixed `<note>` element using the serializer's text API and parse it back locally:

```python
import xml.etree.ElementTree as ET

for value in ["hello", "R&D", "3 < 5"]:
    note = ET.Element("note")
    note.text = value
    serialized = ET.tostring(note, encoding="unicode")

    parsed = ET.fromstring(serialized)
    assert parsed.tag == "note"
    assert len(parsed) == 0
    assert parsed.text == value
    print(f"{value!r} -> {serialized} -> {parsed.text!r}")
```

In this check:
- `hello` serves as the plain-text baseline (`<note>hello</note>`).
- `R&D` serializes to `<note>R&amp;D</note>` and round-trips back to `'R&D'`.
- `3 < 5` serializes to `<note>3 &lt; 5</note>` and round-trips back to `'3 < 5'`, with zero child elements on the parsed `<note>` node.

## Remediation

### 1. **Build XML with a Serializer, Not String Concatenation**
- Create documents through the XML library's element, attribute and text APIs, so ordinary text containing `&` or `<` is escaped instead of being interpreted as markup
- Never paste untrusted values into XML text, attribute values, element names or CDATA sections. If no safe API exists, escape for the exact XML context
- Treat untrusted data sent to an interpreter, XML included, as an injection risk, as with SQL or LDAP queries

### 2. **Disable DTDs and External Resources When Parsing**
- Disable document type definitions (DTDs) whenever possible, and reject `DOCTYPE` declarations where the parser supports it
- If DTDs are required, disable external entity resolution and external DTD loading, and limit entity expansion
- Keep XInclude disabled unless it is explicitly required, and restrict external access during schema validation and style sheet processing as well as parsing
- Treat a security setting that the parser does not support as a configuration failure. Do not process untrusted XML with partial hardening
- See the OWASP XML External Entity Prevention cheat sheet for per-language settings

### 3. **Accept Only Well-Formed Documents**
- Use a parser that follows the W3C specifications, accept only well-formed documents, and reject the rest instead of repairing them
- Avoid parser recovery modes. They accept and correct malformed input in parser-specific ways, so two parsers can disagree about what a document contains

### 4. **Validate Against a Strict Schema and Reject Failures**
- Validate every document against a precisely defined XML Schema (not a DTD) in which each element and attribute has explicit restrictions such as length, pattern, enumeration and numeric range
- Use a strict, versioned schema stored locally with the application, or from an integrity-checked repository, and do not follow schema location hints embedded in the document
- Accept a document only if the whole document passes. Do not repair a document that fails validation
- Schema validity is not authorization. Resolve identifiers against server-side state and do not trust document content for access decisions

### 5. **Limit Size, Depth and Expansion**
- Enforce limits on document size, nesting depth, element and attribute counts, and text and attribute value lengths while parsing
- Use a finite `maxOccurs` in schemas instead of `unbounded`
- Limit entity expansion and size as well, because limits on the input do not bound what entities expand to

### 6. **Protect the Schemas Themselves**
- Do not embed the schema in the document being validated, because an attacker can change its restrictions
- Set file permissions so that unprivileged users cannot modify local schemas
- If a schema must be fetched remotely, use HTTPS with certificate and hostname verification, and prefer a local copy

### 7. **Harden SOAP and Web Service Endpoints**
- Validate SOAP payloads against their XSD, with a maximum length and character set for each parameter and allowlist patterns for fixed-format values
- Validate input for malformed XML, XML bombs, external entity attacks and anything outside a strong allowlist
- Use XML digital signatures where message integrity matters, and encode output sent to clients as data

**Related OWASP cheat sheets:** [XML Security](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html), [XML External Entity Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html), [Web Service Security](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html), [Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html), [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) and [XPath Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XPath_Injection_Prevention_Cheat_Sheet.html). See also [CWE-91: XML Injection](https://cwe.mitre.org/data/definitions/91.html).

## Payloads
See `xml-injection-payloads.txt` for a comprehensive list of XML injection payloads.

## References
- [OWASP Top 10:2021 A03:2021 Injection](https://top10.owasp.org/A03_2021-Injection/)

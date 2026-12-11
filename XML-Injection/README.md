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

## Payloads
See `xml-injection-payloads.txt` for a comprehensive list of XML injection payloads.

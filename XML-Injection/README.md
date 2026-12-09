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

## Payloads
See `xml-injection-payloads.txt` for a comprehensive list of XML injection payloads.

## Local Serializer Check

Verify the XML serializer's metacharacter escaping in ordinary text before testing injection payloads. The script below builds a fixed `<note>` element containing each value (`hello` as the plain-text baseline, plus `R&D` and `3 < 5`) with the serializer's text API, then parses it locally and confirms the element name, the absence of child elements, and the exact original text.

```python
import xml.etree.ElementTree as ET  # serializer side only: builds the document in memory
from defusedxml.ElementTree import fromstring  # safe parse; rejects DTD/entity expansion

values = ['hello', 'R&D', '3 < 5']

for value in values:
    note = ET.Element('note')
    note.text = value

    serialized = ET.tostring(note, encoding='utf-8')
    parsed = fromstring(serialized)

    assert parsed.tag == 'note'
    assert len(parsed) == 0, 'note must have no child elements'
    assert parsed.text == value, f'text mismatch: {parsed.text!r} != {value!r}'

    print(f'{value!r} -> {serialized.decode()} (round-trip OK)')
```

This check covers XML text serialization only. Structure manipulation, entities, and expansion attacks need their own tests against the payloads above.

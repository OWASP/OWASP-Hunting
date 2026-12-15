# XML External Entity (XXE) Injection

## Description
XXE occurs when an XML parser resolves attacker-controlled DTDs, entities or external resources. Impact ranges from local file disclosure and SSRF to denial of service and, in some parser/language combinations, code execution. XXE is distinct from general XML injection (see `XML-Injection/`) because the bug lives in parser configuration, not in how a document is built.

## Common Attack Vectors
- XML request bodies (SOAP, XML-RPC, REST endpoints that accept `application/xml` or `text/xml`)
- Content-type switching: JSON endpoints that also parse XML when the header is changed
- File formats that are XML inside a ZIP: DOCX, XLSX, PPTX, ODT, EPUB
- SVG, RSS/Atom, SAML, SOAP, XMP metadata and sitemap uploads or imports
- XInclude and XSLT features when the application cannot control the whole document
- Parameter entities for blind, out-of-band and error-based exfiltration

## Testing Approach
Start with a benign internal entity (`<!ENTITY t "xxe-marker">`) and confirm that the response reflects it. If entities expand, move to an out-of-band callback on infrastructure you control before attempting any file read. For blind cases use a hosted DTD and parameter entities. Read only harmless, well-known files (`/etc/hostname`, `win.ini`) and stop once resolution is proven. Test the same body with a changed `Content-Type`, and unpack Office/SVG fixtures to edit the XML parts. Parsers differ: Java, PHP (libxml), .NET, Python (lxml) and Ruby (Nokogiri) have different defaults, so record the parser if known.

## Remediation

### 1. **Disable DTDs and External Entities in Every Parser**
- Configure each XML parser to reject `DOCTYPE` declarations entirely; where that is not possible, disable external general entities, external parameter entities and external DTD loading
- Apply this to every parser the application uses, including those inside libraries for SOAP, SAML, SVG, RSS, Office files and XSLT

### 2. **Use Safe Language-Specific Settings**
- Java: set `http://apache.org/xml/features/disallow-doctype-decl` to `true` on `DocumentBuilderFactory`, `SAXParserFactory` and similar factories, and turn off XInclude
- Python: use `defusedxml` for untrusted XML
- .NET: use `DtdProcessing.Prohibit` with `XmlReader`, and `XmlResolver = null`
- PHP: keep libxml 2.9 or later, and do not pass `LIBXML_NOENT` or `LIBXML_DTDLOAD`

### 3. **Limit Entity Expansion**
- Keep entity expansion limits on, even where DTDs are needed, to stop "billion laughs" and quadratic blowup attacks

### 4. **Accept XML Only Where It Is Needed**
- Reject `application/xml` and `text/xml` on endpoints that should only accept JSON, so content-type switching does not reach an XML parser
- Prefer simpler formats such as JSON for new APIs

### 5. **Treat XML Files and XSLT as Untrusted Input**
- Process uploaded SVG, DOCX, XLSX and other XML-based files with hardened parsers, and do not allow user-supplied XSLT

### 6. **Reduce the Impact**
- Run parsing services with least privilege and restrict their outbound network access, so a missed parser cannot read secrets or reach internal services

**Related OWASP references:** [XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) and [XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html). See also [defusedxml](https://github.com/tiran/defusedxml) and [CWE-611](https://cwe.mitre.org/data/definitions/611.html).

## Payloads
See `xxe-payloads.txt` for entity detection, file read, SSRF, blind and out-of-band, XInclude, file-format and denial-of-service fixtures. Payloads are independent cases. Replace `oast.example.test` and `app.example.test` with systems you control.

## References
- [OWASP Top 10:2021 A05:2021 Security Misconfiguration](https://owasp.org/Top10/A05_2021-Security_Misconfiguration/)
- [OWASP XXE Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html)
- [OWASP Web Security Testing Guide: XML Injection](https://owasp.org/www-project-web-security-testing-guide/)
- [PortSwigger Web Security Academy: XXE](https://portswigger.net/web-security/xxe)

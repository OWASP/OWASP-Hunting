# XPath and XSLT Injection

## Description
XPath injection occurs when user input is concatenated into an XPath query against an XML data store, allowing authentication bypass and data extraction. XSLT injection occurs when input reaches a stylesheet or a transformation engine, which can lead to file read, SSRF and, with extension functions enabled, code execution. XQuery injection is closely related. These are distinct from XML injection in `XML-Injection/` and XXE in `XXE/`.

## Common Attack Vectors
- Login forms and search fields backed by XML documents
- SOAP and legacy enterprise services that query XML stores
- Report, invoice and document generators that apply XSLT stylesheets
- Applications that accept a user-supplied stylesheet or `<?xml-stylesheet?>` reference
- XQuery, XSLT 2.0/3.0 and `eval` or extension functions (Saxon, Xalan, libxslt)

## Testing Approach
For XPath, send a single quote or double quote and look for parser errors. Then use boolean differences (`' or '1'='1` vs `' and '1'='2`) to confirm injection. Use `substring`, `string-length` and `count` for blind extraction one character at a time. For XSLT, identify the processor with `system-property('xsl:vendor')` and `system-property('xsl:version')` and test `document()` and `unparsed-text()` for file read. Keep tests read-only and stop once the vendor or a harmless file is read.

## Remediation

### 1. **Bind Values to Fixed XPath Expressions**
- Write the XPath expression in application code and supply external values separately through an XPath API that supports variable binding. Do not concatenate or interpolate input into the expression
- Compiling an expression after concatenation does not separate data from query syntax. Accepting an XPath string or compiling it does not by itself mean the API supports variable binding, so check the documentation of your API
- If the API cannot bind values, prefer one that can. Where practical, use a fixed expression to retrieve an authorized set of records and compare values in application code
- Do not substitute ad hoc quote replacement for variable binding

### 2. **Keep Query Structure Under Application Control**
- XPath variables represent values. They do not substitute expression fragments such as paths, predicates, operators or function calls
- When a user selects a query mode, map the choice to a complete, fixed expression defined by the application, and reject unknown choices. Do not insert the selected choice into a path or accept user-supplied predicates, operators or function calls

### 3. **Validate Input as a Complement**
- Validate values against the expected types, lengths and business rules. Validation complements binding and does not make a dynamically built XPath expression safe

### 4. **Authorize Each Request Separately**
- Check the caller's permission to access each requested resource. A fixed query, a narrow path or a bound identifier does not establish permission

### 5. **Keep Error Details Away from Clients**
- Do not return XPath expressions, XML contents or stack traces in client-facing errors. Generic errors reduce disclosure, and they do not prevent injection

### 6. **Control XSLT Stylesheets and External Resources**
- Choose the stylesheet in application code. Do not trust a stylesheet reference supplied by the input document, such as an `xml-stylesheet` instruction,. Do not accept stylesheets from untrusted users
- XSLT can load resources through stylesheet imports, includes and `document()`, independently of external entities. For a trusted, application-owned stylesheet that needs no external resources, set the processor's external-access restrictions before the stylesheet is compiled
- Limiting external access is not a sandbox for untrusted stylesheets, so do not rely on it to run stylesheets written by untrusted parties
- Configure the XML parser as described in the XML External Entity Prevention cheat sheet. Parser hardening does not fix unsafe XPath construction, and binding values does not harden the parser. Stop processing if a required security setting cannot be applied

### 7. **Review Usage**
- Find every call that evaluates or compiles XPath, trace each expression back to application-controlled text, and verify that external values reach it only through variable binding. For fixed query mappings, verify that unknown choices are rejected
- Include tests for ordinary valid values, absent records and access to resources outside the caller's permissions

**Related OWASP cheat sheets:** [XPath Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XPath_Injection_Prevention_Cheat_Sheet.html), [XML External Entity Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html), [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) and [Error Handling](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html). See also [CWE-643: XPath Injection](https://cwe.mitre.org/data/definitions/643.html).

## Payloads
See `xpath-xslt-payloads.txt`. Replace `oast.example.test` with a controlled host.

## References
- [OWASP Top 10:2021 A03:2021 Injection](https://owasp.org/Top10/A03_2021-Injection/)
- [OWASP: XPath Injection](https://owasp.org/www-community/attacks/XPATH_Injection)
- [OWASP WSTG: Testing for XPath Injection](https://owasp.org/www-project-web-security-testing-guide/)
- [W3C XPath 3.1](https://www.w3.org/TR/xpath-31/)

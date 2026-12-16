# CSV Injection (Formula Injection)

## Description
CSV Injection (also known as Formula Injection) is a vulnerability that occurs when websites embed untrusted input inside CSV files. When a spreadsheet application (like Microsoft Excel, LibreOffice Calc, or Google Sheets) opens a CSV file containing malicious formulas, it may execute the formulas, leading to arbitrary command execution, information disclosure, or other attacks.

## Common Attack Vectors
- Export functionality (user data, reports, analytics)
- Contact forms that export to CSV
- User profile data exports
- Order history exports
- Any feature that generates downloadable CSV files
- Import/Export features in CRM systems
- Billing and invoice downloads
- Survey results exports

## Testing Approach
Submit formula characters (=, +, -, @, \t, \r) followed by commands or formulas in:
- Name fields
- Address fields
- Comment/description fields
- Any user-controllable data that might be exported to CSV

## Risk Impact
- Remote code execution via DDE (Dynamic Data Exchange)
- Information disclosure (reading local files)
- SSRF (Server-Side Request Forgery)
- Credential theft
- Malware distribution

## Common Vulnerable Patterns
- Direct export of user input to CSV without sanitization
- Missing CSV encoding/escaping
- Lack of formula character stripping
- Client-side only validation

## Remediation

There is no universal CSV sanitization that is safe for every spreadsheet program and every downstream consumer. Choose the controls below according to who opens the file.

### 1. **Neutralize Cells That Start Like a Formula**
- Make sure no exported cell begins with `=`, `+`, `-`, `@`, a tab, a carriage return or a line feed
- Include the full-width variants of the formula characters, which can be interpreted as formulas in some locales, for example Japanese environments
- Apply the control to every user-controlled field that is exported

### 2. **Handle Separators and Quotes, Not Only the First Character**
- Checking only the start of the input is not enough. An attacker can use a field separator (`,` or `;`) or a quote to start a new cell, so that the dangerous character ends up at the beginning of a cell even though it is in the middle of the input

### 3. **Force Spreadsheets to Read Cells as Text**
- Wrap each field in double quotes, escape every double quote with another double quote, and prepend a single quote to each field, so the spreadsheet reads the content as text
- These techniques are not reliable in Microsoft Excel after the file is saved and reopened, because Excel can remove quotes or escape characters and a previously escaped formula can become active again
- For files meant to be opened in Excel, prefix any cell that starts with `=`, `+`, `-` or `@` with a tab character inside the quoted field. This behavior was observed in Excel and may differ in other spreadsheet applications

### 4. **Understand the Trade-Offs for Downstream Systems**
- A tab or quote prefix remains part of the stored data and can affect later programmatic imports
- Apply the text-prefix approach to files intended for people to view in a spreadsheet. For machine-to-machine exports, keep the data unmodified and document that consumers must treat it as untrusted

### 5. **Test with the Real Programs**
- Test exports in the spreadsheet applications your users actually use, and re-open the file after saving it, because behavior differs between applications and after a save
- Review every feature that generates downloadable CSV files, not only the obvious ones

**Related references:** [OWASP: CSV Injection](https://owasp.org/www-community/attacks/CSV_Injection) and [CWE-1236: Improper Neutralization of Formula Elements in a CSV File](https://cwe.mitre.org/data/definitions/1236.html), and OWASP Top 10 [A03:2021 – Injection](https://owasp.org/Top10/A03_2021-Injection/).



## Payloads
See `csv-injection-payloads.txt` for a comprehensive list of CSV injection payloads covering:
- Formula injection techniques
- DDE (Dynamic Data Exchange) attacks
- Command execution payloads
- Data exfiltration methods
- Multi-application compatibility

## Local Export Check

Before evaluating formula handling, confirm the exporter's baseline quoting and text preservation with literal values. The script below writes `North, East`, `He said "hello"`, and `Café` through Python's CSV writer and parses them back, verifying each value occupies exactly one cell and round-trips without modification.

```python
import csv
import io

values = ['North, East', 'He said "hello"', 'Café']

out = io.StringIO()
csv.writer(out, quoting=csv.QUOTE_MINIMAL).writerow(values)
serialized = out.getvalue()

rows = list(csv.reader(io.StringIO(serialized)))
assert rows == [values], f'round-trip mismatch: {rows} != {[values]}'

print('serialized:', serialized.strip())
print('round-trip OK:', rows[0])
```

This check covers CSV serialization only. Formula neutralization (`=`, `+`, `-`, `@`, tab and CR prefixes) needs its own test against the payloads above.

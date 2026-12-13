# Log Injection

## Description
Log injection vulnerabilities occur when an application includes untrusted data in log files without proper validation or encoding. Attackers can exploit this to forge log entries, inject malicious content into logs, or hide their activities by manipulating log data.

## Common Attack Vectors
- User input fields that get logged
- HTTP headers
- Error messages
- Authentication attempts
- Application events

## Common Techniques
- CRLF injection to create fake log entries
- Log forging
- Log poisoning
- Log file pollution

## Testing Approach
Submit special characters and control sequences in input fields that are logged to test for log injection vulnerabilities.

## Remediation

### 1. **Use Structured Log Formats**
- Do not use unstructured text log formats. In many logging frameworks they allow log entry injection through carriage return (CR) and line feed (LF) characters, and some frameworks do not treat this as a vulnerability to be fixed
- Use a structured format such as JSON, with a fixed event name and severity and the user-controlled value kept in its own field, so the encoder escapes it
- Keep log message templates constant. Parameterized logging alone does not prevent CR/LF injection, so use a structured encoder that escapes values correctly

### 2. **Sanitize and Encode All Event Data**
- Sanitize event data to remove or neutralize CR, LF and delimiter characters before it is logged
- Encode data correctly for the output format, such as JSON, CSV or syslog
- Limit the size of any user-controlled value used to build a log message, for example with a maximum string length in the logging layer

### 3. **Treat Event Data from Other Sources as Untrusted**
- Data from other trust zones, and anything from users, headers or other systems, can be missing, modified, forged, replayed or malicious
- Validate event data before logging it. If a field is malformed, omit it or replace it safely, record the validation failure with bounded, safe context, and do not discard the whole security event

### 4. **Keep Sensitive Data Out of Logs**
- Remove, mask, hash or encrypt credentials, session identifiers, access tokens, connection strings and sensitive personal data before they are logged
- Remember that logs can hold PII and technical secrets, so attackers target them. Restrict who can read them

### 5. **Sanitize at Display Time**
- Sanitization can also be done after log collection and before logs are displayed. Treat log content as untrusted in log viewers and dashboards
- When logs are shown in a web page, apply output encoding for HTML so injected markup is displayed as text. See the XSS category

### 6. **Make the Logging Layer Reliable**
- Use a single, well-tested logging module instead of ad-hoc logging calls, so the controls above are applied consistently
- Make sure failures in the logging system neither stop the application nor leak information, and synchronize time across systems so events can be correlated
- Protect log integrity, because attackers may try to forge entries, destroy or prevent writes of other entries, or log the wrong identity to hide their actions

### 7. **Test and Review**
- Include logging in code review and security testing, and test that logging mechanisms are not susceptible to injection

**Related OWASP cheat sheets:** [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [Logging Vocabulary](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Vocabulary_Cheat_Sheet.html), [Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html) and [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html). See also [OWASP Log Injection](https://owasp.org/www-community/attacks/Log_Injection), [CWE-117](https://cwe.mitre.org/data/definitions/117.html) and [CWE-93](https://cwe.mitre.org/data/definitions/93.html).

## Payloads
See `log-injection-payloads.txt` for a comprehensive list of log injection payloads.

## Structured JSON Logging Baseline
Before testing injection payloads, confirm that the logger handles ordinary text correctly. Each value below is written as its own event with a fixed event name and severity, and the user-controlled value is kept in a dedicated `input` field. The JSON formatter escapes embedded quotes and preserves non-ASCII characters directly because it uses `ensure_ascii=False`. Parsing each record should recover the exact original value.

| Fixture value | Why it is included |
|---|---|
| `plain text` | Plain ASCII control case |
| `He said "hello"` | Embedded double quotes must be escaped, not break the record |
| `Café` | Non-ASCII characters must survive serialization |

Local check using only the Python standard library, with an in-memory buffer and no network or files:

```python
import io
import json
import logging


class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps(
            {
                "event": record.getMessage(),
                "severity": record.levelname,
                "input": record.input,
            },
            ensure_ascii=False,
        )


VALUES = ["plain text", 'He said "hello"', "Café"]

buffer = io.StringIO()
handler = logging.StreamHandler(buffer)
handler.setFormatter(JsonFormatter())
logger = logging.getLogger("json-fixture")
logger.setLevel(logging.INFO)
logger.addHandler(handler)
logger.propagate = False

for value in VALUES:
    logger.info("user_input", extra={"input": value})

lines = buffer.getvalue().splitlines()
records = [json.loads(line) for line in lines]

assert len(records) == len(VALUES)
assert [r["input"] for r in records] == VALUES  # exact round-trip
assert {r["event"] for r in records} == {"user_input"}  # event name fixed
assert {r["severity"] for r in records} == {"INFO"}  # severity fixed
print("ok: %d records round-tripped" % len(records))
```

If these assertions pass, any later difference in the log output for an injection payload comes from that payload, not from the logger's baseline handling of text.

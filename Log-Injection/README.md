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

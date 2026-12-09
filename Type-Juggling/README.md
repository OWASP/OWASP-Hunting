# Type Juggling and Type Confusion

## Description
Loosely typed languages convert values implicitly when comparing or processing them. PHP's `==`, JavaScript's `==` and `isNaN`, and permissive JSON/YAML parsing allow different values to compare as equal or select unexpected branches. Attackers abuse this to bypass authentication, compare token or hash values against a number, and trick signature or password checks. Magic hash strings (`0e...`) are the best-known example.

## Common Attack Vectors
- PHP loose comparison with `==`, `!=`, `in_array`, `switch`, `array_search` and `strcmp`
- Hash comparisons where the digest looks like scientific notation (`0e` followed by digits)
- JSON bodies with `true`, `0`, `null`, arrays or objects in place of a string
- Array parameters (`password[]=x`) that make string functions return `NULL`
- JavaScript loose equality, `parseInt`, truthiness and prototype-based coercion
- Numeric strings, whitespace, hex, octal and scientific notation in comparisons
- Type confusion in YAML, XML and query-string parsers

## Testing Approach
Identify the language and the comparison. In PHP, send integers, booleans, `null`, empty arrays and `0e...` strings in JSON in place of strings, and send array notation for form fields. Compare the response with the baseline (invalid password). For hash comparison, test known `0e` strings that hash to `0e...` values. Authentication bypass is confirmed only when you can log in as your own test account; do not use these techniques against other users.

## Payloads
See `type-juggling-payloads.txt` for PHP and JavaScript juggling inputs and magic hash reference strings.

## References
- [PHP manual: Type Comparison Tables](https://www.php.net/manual/en/types.comparisons.php)
- [OWASP WSTG: Testing for Weak Password Policy and Authentication](https://owasp.org/www-project-web-security-testing-guide/)
- [CWE-1025: Comparison Using Wrong Factors](https://cwe.mitre.org/data/definitions/1025.html)

## Local Schema Check

Verify strict field typing before testing juggling payloads. The script below validates a product-catalog schema whose `displayCode` field must be a string. `{"displayCode":"42"}` passes and stays a string after parsing; `{"displayCode":42}` produces a field-level type error because coercion is disabled.

```python
import json

FIELD_TYPES = {'displayCode': str}

def validate(product):
    for field, expected in FIELD_TYPES.items():
        value = product.get(field)
        if not isinstance(value, expected):
            raise TypeError(f'{field}: expected {expected.__name__}, got {type(value).__name__}')

string_doc = json.loads('{"displayCode":"42"}')
validate(string_doc)
assert string_doc['displayCode'] == '42' and isinstance(string_doc['displayCode'], str)
print('string accepted and preserved:', string_doc['displayCode'])

number_doc = json.loads('{"displayCode":42}')
try:
    validate(number_doc)
except TypeError as exc:
    print('numeric rejected with field-level error:', exc)
```

Swap `json.loads` for your application's parser (or a schema library like `jsonschema` with `"type": "string"`) to reproduce this with the real product catalog. Strict typing at the field level is the control this fixture verifies; it does not test PHP loose comparison or magic hashes.

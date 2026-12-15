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

## Local JSON Type-Preservation Fixtures
To verify that an application's JSON parser and schema validator preserve types without implicit coercion, test a local product-catalog schema with a string-valued `displayCode` field against both `{"displayCode":"42"}` and `{"displayCode":42}`:

```python
import json
from jsonschema import Draft202012Validator

schema = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "ProductCatalogItem",
    "type": "object",
    "required": ["displayCode"],
    "additionalProperties": False,
    "properties": {
        "displayCode": {"type": "string"},
    },
}

validator = Draft202012Validator(schema)

# 1. String input passes validation and remains a str after parsing
valid_payload = json.loads('{"displayCode":"42"}')
validator.validate(valid_payload)
assert isinstance(valid_payload["displayCode"], str)

# 2. Numeric input produces a field-level type error when coercion is disabled
invalid_payload = json.loads('{"displayCode":42}')
errors = list(validator.iter_errors(invalid_payload))
assert len(errors) == 1
assert list(errors[0].path) == ["displayCode"]
assert errors[0].message == "42 is not of type 'string'"
```

Run this self-contained check locally (with `jsonschema` installed) to confirm that `{"displayCode":"42"}` stays a string and `{"displayCode":42}` fails at `displayCode` with a type error instead of being coerced.

## Remediation

OWASP has no dedicated cheat sheet for type juggling, so this section relies on the OWASP Authentication and Input Validation cheat sheets and on the official PHP and MDN documentation.

### 1. **Use Strict Comparison for Security Decisions**
- In PHP, `==` and `!=` compare values after type juggling. Use the identical operators `===` and `!==` for passwords, tokens, hashes, identifiers, roles and flags
- In JavaScript, strict equality (`===`) does the comparison without type conversion, and MDN describes it as almost always the correct comparison operation. Do not use `==` or truthiness checks to decide authentication or authorization
- Do not compare a digest or token with a number or boolean

### 2. **Use Strict Mode in Lookup Functions**
- Pass the `strict` argument to PHP's `in_array()` and `array_search()`, which otherwise compare loosely, so that, for example, a numeric string of the same value still matches. Loose checking can return counter-intuitive results with certain arrays

### 3. **Compare Secrets with the Right Functions**
- Compare user-supplied passwords with the language's secure password comparison function, such as PHP's `password_verify()`, which is safe against timing attacks
- Compare tokens, MACs and other secret strings with a constant-time function such as PHP's `hash_equals()`. Pass the known secret string first and the user-supplied string second
- Where you must write your own comparison, follow the Authentication cheat sheet: set the type of both variables explicitly, to protect against type confusion attacks such as magic hashes in PHP, set a maximum input length and return in constant time
- Never compare hash values with a loose operator. Digests that look like numbers can compare equal under type juggling

### 4. **Validate the Type of Every Input**
- Validate the expected type and format of each value before using it, including the form fields, JSON properties, query parameters and headers you read. Reject a value of the wrong type instead of coercing it, for example an array, boolean, number or null where a string is expected
- For JSON, use a schema validator or the framework's validators. Declare the expected type of each property, configure required and additional properties explicitly, and apply schemas to nested objects and arrays
- Use maintained parsers for each format, handle parse failures, and validate the resulting values before business processing or storage.

### 5. **Use Tooling and Tests**
- Use linters in the development process. JavaScript is dynamic and loosely typed, and linting tools help enforce rules that are hard to keep in mind
- Test security-sensitive comparisons and parsers with values of unexpected types, such as arrays, booleans, null, numeric strings and strings that look like scientific notation, and confirm the outcome is a rejection

**Related references:** [OWASP Authentication Cheat Sheet: Compare Password Hashes Using Safe Functions](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [PHP: Comparison Operators](https://www.php.net/manual/en/language.operators.comparison.php), [PHP: hash_equals](https://www.php.net/manual/en/function.hash-equals.php), [PHP: password_verify](https://www.php.net/manual/en/function.password-verify.php), [PHP: in_array](https://www.php.net/manual/en/function.in-array.php) and [MDN: Equality comparisons and sameness](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Equality_comparisons_and_sameness).

## Payloads
See `type-juggling-payloads.txt` for PHP and JavaScript juggling inputs and magic hash reference strings.

## References
- [PHP manual: Type Comparison Tables](https://www.php.net/manual/en/types.comparisons.php)
- [OWASP WSTG: Testing for Weak Password Policy and Authentication](https://owasp.org/www-project-web-security-testing-guide/)
- [CWE-1025: Comparison Using Wrong Factors](https://cwe.mitre.org/data/definitions/1025.html)
- [OWASP WSTG-ATHN-04: Testing for Bypassing Authentication Schema](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/04-Authentication_Testing/04-Testing_for_Bypassing_Authentication_Schema)

# Type Juggling Vulnerabilities

## Description
Type juggling occurs when an application implicitly converts values between types (for example, treating the string `"42"` and the number `42` as interchangeable) during comparisons, lookups, or schema validation. When coercion is enabled, an attacker can bypass type-based checks by submitting a value of the wrong type that the system silently coerces, leading to authentication or authorization bypasses and unexpected business-logic behavior. Strict type-preserving validation rejects the wrong type outright instead of coercing it.

## Common Attack Vectors
- String vs numeric comparison in authentication/authorization checks
- Loose equality (`==`) instead of strict equality (`===`)
- Schema validation with type coercion enabled
- Numeric IDs accepted as strings (and vice versa) in lookup keys
- Boolean coercion of non-boolean values

## Testing Approach
- Confirm that strict (`===`) comparisons reject cross-type inputs.
- Confirm that schema validation rejects a value whose type does not match the declared schema type when coercion is disabled.
- Confirm that a correctly typed value passes and preserves its type after parsing.
- Test boundary values such as `"42"` vs `42`, `"true"` vs `true`, `"0"` vs `0`.

## JSON type-preservation fixtures (schema tests)

Use a local product-catalog schema with a string-valued `displayCode` field to demonstrate strict validation. Compare `{"displayCode":"42"}` with `{"displayCode":42}`.

**Schema (`product-catalog.schema.json`)**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Product catalog entry",
  "type": "object",
  "properties": {
    "displayCode": { "type": "string" }
  },
  "required": ["displayCode"]
}
```

**Fixture 1 — string input (should pass)**

Input:
```json
{ "displayCode": "42" }
```

Expected result: validation passes and `displayCode` remains the string `"42"` after parsing (type preserved).

**Fixture 2 — numeric input (should fail, coercion disabled)**

Input:
```json
{ "displayCode": 42 }
```

Expected result: validation produces a field-level type error on `displayCode` (number supplied where a string is required). With coercion disabled, `42` is not accepted as `"42"`.

## Acceptance criteria

| # | Criterion | Expected result |
|---|-----------|-----------------|
| 1 | String input `{"displayCode":"42"}` passes validation and remains a string after parsing. | Pass |
| 2 | Numeric input `{"displayCode":42}` produces a field-level type error when coercion is disabled. | Pass |
| 3 | Example is self-contained and reproducible with a local JSON Schema validator. | Pass |

## Risk Impact
- Authentication bypass
- Authorization bypass
- Business-logic bypass
- Unexpected type coercion leading to incorrect comparisons

## Common Vulnerable Patterns
- Schema validation libraries with coercion enabled by default
- Loose equality comparisons (`==`, `!=`)
- Type juggling in loosely typed languages (e.g., PHP)
- Trusting client-provided types without server-side re-validation

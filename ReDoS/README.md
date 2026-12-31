# Regular Expression Denial of Service (ReDoS)

## Description
ReDoS exploits regular expressions that backtrack exponentially or polynomially on crafted input. A single request can pin a CPU core for seconds or minutes and, on single-threaded runtimes such as Node.js, block every other request. Typical causes are nested quantifiers, overlapping alternation and unbounded repetition followed by a failing suffix.

## Common Attack Vectors
- Validation patterns for email, URL, username, date and password fields
- WAF and routing rules, input sanitisers and Markdown/HTML parsers
- Server-side search, filtering and log-processing patterns
- User-supplied regular expressions (search, rule and filter features)
- Client-side validation in the browser (impacts only the user, but can be chained)
- Regexes inside dependencies (look at CVEs in npm, PyPI and RubyGems libraries)

## Testing Approach
Find the regex or the feature that uses one. Send increasing input lengths (for example 10, 20, 30, 40 repetitions) and measure response time; exponential growth is the signature. Always use a small cap and a unique request marker, and test only against systems you own because this class degrades availability. Use static analysers (`safe-regex`, `rxxr2`, `recheck`) on a regex in source you are allowed to read. Report the pattern, the input family and the measured time curve.

## Remediation

### 1. **Use a Linear-Time Regular Expression Engine for Untrusted Input**
- Match untrusted input with an engine that guarantees linear-time matching, such as RE2, Go's `regexp` package, Rust's `regex` crate, or .NET's `RegexOptions.NonBacktracking` (.NET 7 and later)
- Most engines in common use by default (JavaScript, Java, Python, PHP's PCRE, Ruby and .NET) backtrack, so a pattern that can match the same text several ways can take exponential or polynomial time on crafted input

### 2. **Set a Match Timeout Where a Backtracking Engine Is Required**
- Use the engine's timeout where one exists, for example the .NET `Regex` timeout, `Regexp.timeout` in Ruby 3.2 and later, or the `timeout` argument of Python's third-party `regex` module
- Treat a timeout as a validation failure, and return an error to the user rather than continuing

### 3. **Bound the Input Before Matching**
- Enforce a maximum length on every value before a pattern is applied to it
- Remember that engines that give up after a backtracking limit, such as PHP's `pcre.backtrack_limit`, return an error value instead of a match or non-match. Check for that result and fail closed, so the case is not treated as valid input

### 4. **Write Patterns That Match Each Input Only One Way**
- Remove nested quantifiers such as `(a+)+`, `(a*)*` and `(\w+\s?)+`
- Avoid alternations whose branches can match the same text, such as `(a|a)*` or `(\w|\d)+`
- Avoid several adjacent quantified parts that can match the same characters, such as `\s*\s*$` or `.*.*=.*`
- Be careful with patterns that are only polynomial, for example `\s+$`, because long runs of whitespace can still be expensive
- Use regular expressions for simple, structured fields, and require a match of the whole value

### 5. **Be Careful with User-Supplied Patterns**
- Features that accept a regular expression from users, such as search filters, routing rules or log queries, carry the same risk even when the application's own patterns are safe
- Run user-supplied patterns on a non-backtracking engine, or with a timeout and input limits, and reject or limit patterns you cannot bound

### 6. **Check Patterns in Review and Dependencies**
- Check patterns with a ReDoS analysis tool in code review or CI
- Test valid, invalid and near-matching values, because near-misses are what trigger backtracking
- Track advisories for libraries and parsers that you use, because many published advisories for JavaScript packages are ReDoS issues
- Review client-side patterns too: a slow match freezes the tab of any user whose browser processes attacker-controlled content

### 7. **Limit the Impact of Slow Requests**
- Apply the resource-exhaustion controls from the Denial of Service cheat sheet, such as request timeouts and rate limiting, so a single slow request cannot starve a single-threaded server or a worker pool

**Related OWASP cheat sheets and references:** [Denial of Service](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html), [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [OWASP Web Security Testing Guide: Regular Expression Denial of Service](https://github.com/OWASP/wstg/blob/master/document/11-Injection/25-Regular_Expression_Denial_of_Service.md), [OWASP: Regular expression Denial of Service](https://owasp.org/www-community/attacks/Regular_expression_Denial_of_Service_-_ReDoS) and [CWE-1333](https://cwe.mitre.org/data/definitions/1333.html).

## Payloads
See `redos-payloads.txt` for input families that trigger classic vulnerable patterns, and generation commands. Use short lengths and stop at the first clear slowdown.

## References
- [OWASP API Security Top 10:2023 API4:2023 Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/)
- [OWASP: Regular expression Denial of Service - ReDoS](https://owasp.org/www-community/attacks/Regular_expression_Denial_of_Service_-_ReDoS)
- [OWASP Cheat Sheet: Denial of Service](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html)
- [CWE-1333: Inefficient Regular Expression Complexity](https://cwe.mitre.org/data/definitions/1333.html)

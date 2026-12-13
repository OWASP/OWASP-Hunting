# HTTP Parameter Pollution (HPP)

## Description
HTTP Parameter Pollution sends the same parameter more than once, or in several locations, and exploits disagreement about which value wins. A WAF, a front-end validation layer and a back-end framework often pick different values (first, last, array, concatenated). The mismatch can bypass validation, change authorisation decisions, override signed values, alter downstream requests, or poison server-side API calls.

## Common Attack Vectors
- Query string, form body and JSON key duplication
- Parameters supplied in both the URL and the body
- Array-style notation (`a[]=1&a[]=2`) and framework coercion
- Delimiter differences (`&`, `;`, `,`) and encoded separators
- Server-side parameter pollution: user input embedded into an internal API call or query string
- Signature or HMAC validation bypass through parameter order
- Mass assignment and parameter-name case differences
- OAuth `redirect_uri`, `scope` and `state` duplication

## Testing Approach
Find the framework and its duplicate-parameter rule (PHP takes the last, ASP.NET joins with commas, JSP/Servlet takes the first, Node/Express may produce arrays). Add a second copy of an accepted parameter and observe which value is used. Then probe the WAF-versus-application difference: put the benign value first and the test value last, and the reverse. For server-side pollution, inject encoded `&`, `#`, `=` and `../` characters into a value that is passed to an internal request and watch for behavioural changes. Use harmless markers and a test account.

## Remediation

### 1. **Reject Duplicate Parameters Where Only One Is Expected**
- For each endpoint, define which parameters may appear once and which may repeat, and return `400 Bad Request` when a single-value parameter appears more than once
- Do not silently pick the first or last value

### 2. **Read Each Parameter From One Place**
- Decide whether a value comes from the path, query string, body or headers, and read it only from there
- Do not merge query and body parameters into one collection when the two can disagree

### 3. **Make Every Layer Agree**
- Configure the WAF, gateway and application to parse duplicates, arrays, delimiters and encodings the same way, or have the front layer reject ambiguous requests
- Validate the value the application will actually use, after the framework has parsed it

### 4. **Build Internal Requests With Encoding**
- When user input becomes part of an internal API call, add it with a URL builder that encodes each value, so `&`, `#`, `=` and `;` cannot add parameters
- Prefer sending structured data, such as a JSON body, to internal services instead of string-built query strings

### 5. **Sign and Compare Canonical Forms**
- For signed requests or HMAC checks, define one canonical form (sorted keys, single values, fixed encoding) and verify the signature over exactly the parameters the application uses
- Reject requests that contain unsigned or duplicate parameters

### 6. **Bind Only Expected Fields**
- Bind parameters to an explicit input model and reject unknown names, including case variants, to avoid mass assignment through extra parameters
- In OAuth flows, reject duplicate `redirect_uri`, `scope`, `state` and `client_id` parameters

**Related references:** [OWASP WSTG: Testing for HTTP Parameter Pollution](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/04-Testing_for_HTTP_Parameter_Pollution), [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html) and [PortSwigger: Server-side parameter pollution](https://portswigger.net/web-security/api-testing/server-side-parameter-pollution).

## Payloads
See `http-parameter-pollution-payloads.txt`. Lines are query, body or URL fragments; apply them to a parameter that your target accepts.

## References
- [OWASP WSTG: Testing for HTTP Parameter Pollution](https://owasp.org/www-project-web-security-testing-guide/)
- [PortSwigger: Server-side parameter pollution](https://portswigger.net/web-security/api-testing/server-side-parameter-pollution)
- [CWE-235: Improper Handling of Extra Parameters](https://cwe.mitre.org/data/definitions/235.html)

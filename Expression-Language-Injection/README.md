# Expression Language Injection (OGNL, SpEL, EL, MVEL)

## Description
Many Java frameworks evaluate expressions at runtime: OGNL (Struts, Confluence), Spring Expression Language (SpEL), Jakarta/Unified EL (JSP, JSF), MVEL and Groovy. When user input reaches an expression evaluator, the result is usually remote code execution. This category is for evaluator-level injection; for template engines such as Thymeleaf or Freemarker see `SSTI/`.

## Common Attack Vectors
- Struts parameter names, `Content-Type` headers and action URLs evaluated as OGNL
- Spring annotations, routing functions, `@Value`, `@PreAuthorize` and Spring Cloud Gateway or Function headers evaluated as SpEL
- JSP/JSF EL evaluated on error pages, message bundles and tag attributes
- Validation messages (`ConstraintViolation` interpolation) that evaluate `${...}`
- Error pages and log or message templates that echo input
- Configuration or workflow engines exposing expression fields to users

## Testing Approach
Send arithmetic probes first (`${7*7}`, `#{7*7}`, `%{7*7}`, `*{7*7}`) and look for `49` in the response, an error, or a timing difference. Try several delimiters because each framework uses different ones. Use a harmless side effect for confirmation: `${T(java.lang.System).getProperty('os.name')}` or a DNS callback to a host you control. Prefer reading a property over running commands. Check the framework version and map it to known advisories; many of these probes correspond to published CVEs that should already be patched.

## Remediation

### 1. **Never Let Untrusted Data Reach an Expression Evaluator**
- Expression Language (EL) injection happens when attacker-controlled data enters an EL interpreter. With method invocation in EL 2.2 and later, this can mean arbitrary code execution in the context of the application, and with older versions it can expose server-side information through implicit objects such as beans, session scope and application scope
- Keep expressions as fixed code that ships with the application. Pass user values only as data, in named variables or typed parameters, the same way a parameterized query keeps data out of SQL
- Do not build expression strings from request parameters, headers, stored user content or third-party files, and do not let untrusted data choose an expression, a message code or a template name

### 2. **Avoid Patterns That Evaluate Expressions Twice**
- Do not pass user-controlled values into JSP tag attributes that are themselves evaluated as EL, for example a Spring `message` tag whose `code` comes from a request parameter, because the tag can resolve the expression a second time
- Do not give the Spring `eval` tag, or any tag or API that evaluates Spring Expression Language (SpEL), a value derived from a request parameter
- Review error pages, validation and message bundles, and log and message templates that echo input, because they can pass input into an evaluator

### 3. **Do Not Rely on Filtering Syntax**
- Do not try to filter expression syntax out of input. Syntax and delimiters differ between OGNL, SpEL, Jakarta and Unified EL, and MVEL, so a denylist will miss variants

### 4. **Minimize What Expressions Can Reach**
- Pass only the values an expression needs. Do not expose secrets, configuration, service clients or objects whose methods have side effects. This limits what an injected expression can reach, but it does not stop code execution in an engine that is not sandboxed
- Choose the least powerful evaluator that meets the need, and keep frameworks and evaluators up to date

### 5. **Treat User-Authored Expressions as a Privileged Feature**
- Some products let administrators or users write expressions, for example in workflow and configuration engines. Treat this as running user-written code: limit it to authorized roles, log changes, and use the evaluator's restricted or sandboxed configuration
- Register only functions and objects that are safe to call with any arguments an author may choose. A sandbox does not limit what your own code does once it is called, or CPU and memory use, so also run evaluation in an isolated process with time and memory limits

### 6. **Find Evaluation Points in Your Code**
- Inventory every place the application evaluates expressions: framework annotations and configuration, message bundles, validation messages, templates, error pages and tag libraries
- For each call site, confirm that untrusted data reaches only variables and never expression source

**Related references:** [OWASP: Expression Language Injection](https://owasp.org/www-community/vulnerabilities/Expression_Language_Injection), [Server-Side Template Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Template_Injection_Prevention_Cheat_Sheet.html) (the same data-not-code principles apply to expression evaluators) and [CWE-917: Expression Language Injection](https://cwe.mitre.org/data/definitions/917.html).

## Payloads
See `expression-language-payloads.txt`. Replace `oast.example.test` with a controlled host.

## References
- [OWASP Top 10:2021 A03:2021 Injection](https://owasp.org/Top10/A03_2021-Injection/)
- [OWASP: Expression Language Injection](https://owasp.org/www-community/vulnerabilities/Expression_Language_Injection)
- [Spring Expression Language reference](https://docs.spring.io/spring-framework/reference/core/expressions.html)
- [Apache Struts security bulletins](https://cwiki.apache.org/confluence/display/WW/Security+Bulletins)

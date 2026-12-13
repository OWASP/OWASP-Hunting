# Information Disclosure

## Description
Information disclosure is the unintended exposure of source code, credentials, internal paths, configuration, version data, personal data or debugging output. By itself it is often low severity, but exposed secrets, source maps, VCS metadata and backups frequently lead directly to account or infrastructure compromise. This category collects the paths, headers and errors worth probing. For default paths and credentials also see `Security-Misconfiguration/`.

## Common Attack Vectors
- Exposed version-control metadata: `.git`, `.svn`, `.hg`
- Backup, temporary and editor files; archived source (`.zip`, `.tar.gz`, `.bak`, `~`, `.swp`)
- Environment and configuration files: `.env`, `config.php.bak`, `appsettings.json`, `web.config`
- JavaScript source maps and bundled secrets
- Debug endpoints, framework actuators, profilers and status pages
- API documentation, GraphQL introspection and schema files
- Verbose errors and stack traces; directory listing; user enumeration through messages and timing
- Response headers and HTML comments revealing versions and internal hosts
- Cloud storage and CI artifacts left public

## Testing Approach
Probe from a small, polite wordlist and read the status, size and content type of every hit. A real finding contains sensitive data, not just a 200 for a path that returns the home page (soft-404). Verify by checking that the content is what the path suggests: a `.git/HEAD` containing `ref:`, a `.env` with `KEY=value` lines. Report credentials as exposed without using them. Rate-limit your requests and stay within scope.

## Remediation

### 1. **Return Generic Errors and Keep Details in Logs**
- Install a global error handler so every unexpected error produces a generic response with a suitable status code, and no stack trace, exception text, SQL error, file path or technology version
- Record the full detail in server-side logs only
- Keep debug and verbose-error settings off in production, for example Django `DEBUG`, Laravel `APP_DEBUG` and PHP `display_errors`

### 2. **Remove Version and Technology Information from Responses**
- Remove the `X-Powered-By` header and version headers such as `X-AspNet-Version`, and remove the `Server` header or give it a non-informative value
- Treat this as a reduction of reconnaissance value, not a substitute for patching, because attackers have other ways to fingerprint a stack

### 3. **Keep Secrets, Source and Internal Data Out of Reach**
- Do not put credentials, tokens or keys in source code, configuration committed to repositories, build artifacts, client bundles or container images. See the Secrets-Exposure category
- Keep logs free of secrets, session identifiers, connection strings and sensitive personal data, and restrict who can read them

### 4. **Prevent User Enumeration**
- Respond to login, password reset, password recovery and registration with the same generic message and the same HTTP response whether or not the account exists, is locked or has a wrong password
- Make the processing path and response time similar for existing and non-existing accounts, so timing does not reveal which exist
- Add protection against automated attacks, such as rate limiting, so enumeration cannot be performed at scale

### 5. **Disable Introspection and Documentation Features in Production**
- Turn off GraphQL introspection and interactive consoles such as GraphiQL on production and public environments, and do not suggest field names in errors

### 6. **Keep Cloud Storage Private**
- Treat anything placed in public object storage as public. Use public storage only for resources meant for everyone

### 7. **Control Caching of Sensitive Responses**
- Send `Cache-Control: no-store` on responses that contain sensitive data, and do not rely on default caching behavior for protected content

### 8. **Test for Disclosure Regularly**
- Review error pages, response headers, client bundles and public storage as part of release checks
- Include disclosure checks in your testing, for example with the OWASP Web Security Testing Guide's error handling tests

**Related OWASP cheat sheets:** [Error Handling](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html), [HTTP Security Response Headers](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [GraphQL](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html), [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) and [Secure Cloud Architecture](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Cloud_Architecture_Cheat_Sheet.html). See also the [OWASP Web Security Testing Guide: Testing for Improper Error Handling](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/08-Testing_for_Error_Handling/01-Testing_For_Improper_Error_Handling/) and [CWE-200](https://cwe.mitre.org/data/definitions/200.html).

## Payloads
See `information-disclosure-payloads.txt`. Paths are relative to the application root and common sub-paths.

## References
- [OWASP WSTG: Information Gathering](https://owasp.org/www-project-web-security-testing-guide/)
- [OWASP A05:2021 Security Misconfiguration](https://owasp.org/Top10/A05_2021-Security_Misconfiguration/)
- [CWE-200: Exposure of Sensitive Information](https://cwe.mitre.org/data/definitions/200.html)

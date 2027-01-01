# Security Misconfiguration

## Description
Security misconfiguration vulnerabilities arise from insecure default configurations, incomplete or ad-hoc configurations, open cloud storage, misconfigured HTTP headers, and verbose error messages containing sensitive information. These are among the most common security issues.

## Common Issues
- Default credentials
- Unnecessary features enabled
- Directory listing enabled
- Detailed error messages
- Outdated software
- Misconfigured security headers
- Open cloud storage buckets

## Common Attack Vectors
- Default admin interfaces
- Configuration files exposed
- Backup files accessible
- Development/debug modes enabled
- Unnecessary services running

## Testing Approach
Test for common misconfigurations, default credentials, exposed configuration files, and security header weaknesses.

## Remediation

### 1. **Build Secure Defaults and Minimize the Attack Surface**
- Configure systems and software to be secure by default, with minimal manual setup. Document the hardened baseline and apply it to every environment
- Disable or remove services, features, accounts and components that are not needed
- Remove default accounts and databases, and replace default credentials, before a system is reachable
- Do not expose management or administration interfaces to the public internet. Put them behind authentication, preferably with multi-factor authentication, on a restricted network

### 2. **Turn Off Debug Modes and Verbose Errors in Production**
- Never run frameworks in debug mode in production, for example Django `DEBUG`, Laravel `APP_DEBUG`, or PHP `display_errors`
- Return generic error messages to users and keep stack traces and detailed errors in server-side logs
- Make debug settings opt-in through an explicit environment override so a missing setting fails safe

### 3. **Stop Disclosing Technology Details**
- Remove the `X-Powered-By` header and any version headers such as `X-AspNet-Version`
- Remove the `Server` header or set it to a non-informative value. Attackers have other ways to fingerprint a stack, so this reduces exposure and does not replace patching
- Turn off server settings that advertise the technology, such as PHP's `expose_php`

### 4. **Set Security Headers Deliberately**
- Send `X-Content-Type-Options: nosniff` and set the `Content-Type` header correctly, with a `charset` for HTML
- Restrict framing with the Content Security Policy `frame-ancestors` directive (or `X-Frame-Options`), and use a Content Security Policy as an additional layer
- Set `Referrer-Policy`, and `Strict-Transport-Security` once HTTPS works reliably, because a long HSTS lifetime with a broken certificate locks users out
- Use `Cache-Control: no-store` on sensitive responses
- Test each header change, because some change application behavior. Do not copy a header list without reviewing it

### 5. **Keep Software Patched**
- Keep operating systems, frameworks, libraries, containers and their base images up to date, and track the components you run so you know what to patch
- Remove software that is no longer maintained or needed. See the Vulnerable-Components category

### 6. **Keep Cloud Storage Private**
- Treat any data placed in publicly readable object storage as public. Use public storage only for non-sensitive resources meant for everyone
- Give applications access through workload identities and narrowly scoped roles with short-lived credentials, not embedded access keys
- Use signed URLs only where direct access to specific objects is needed, and set when they expire. Anyone who holds a signed URL can use it

### 7. **Manage Configuration as Code**
- Define infrastructure and configuration as code, keep it in version control, and require review for changes
- Scan infrastructure code and container images for misconfigurations in the pipeline, so problems are caught before deployment
- Prefer immutable infrastructure: change the specification and redeploy instead of editing running systems, to avoid drift
- Tag and inventory resources, and delete the configuration and data of decommissioned resources completely
- Keep secrets out of configuration files and repositories. See the Secrets-Exposure category

### 8. **Monitor and Verify**
- Enable security and audit logging and monitoring when infrastructure is provisioned, so misconfigurations and abuse can be detected
- Use continuous monitoring to detect security and compliance violations, and alert on them

**Related OWASP cheat sheets:** [HTTP Security Response Headers](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html), [Error Handling](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html), [Secure Product Design](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Product_Design_Cheat_Sheet.html), [Infrastructure as Code Security](https://cheatsheetseries.owasp.org/cheatsheets/Infrastructure_as_Code_Security_Cheat_Sheet.html), [Secure Cloud Architecture](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Cloud_Architecture_Cheat_Sheet.html), [Database Security](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html), [Django Security](https://cheatsheetseries.owasp.org/cheatsheets/Django_Security_Cheat_Sheet.html), [Laravel](https://cheatsheetseries.owasp.org/cheatsheets/Laravel_Cheat_Sheet.html) and [PHP Configuration](https://cheatsheetseries.owasp.org/cheatsheets/PHP_Configuration_Cheat_Sheet.html). See also [CWE-16: Configuration](https://cwe.mitre.org/data/definitions/16.html).

## Payloads
See `default-credentials-payloads.txt` and `misconfiguration-paths-payloads.txt` for comprehensive lists of security misconfiguration tests.

## References
- [OWASP Top 10:2021 A05:2021 Security Misconfiguration](https://top10.owasp.org/2021/A05_2021-Security_Misconfiguration/)
- [OWASP Web Security Testing Guide WSTG-CONF-02: Test Application Platform Configuration](https://wstg.owasp.org/latest/06-Configuration_and_Deployment_Management/02-Application_Platform_Configuration/)
- [CWE-1392: Use of Default Credentials](https://cwe.mitre.org/data/definitions/1392.html)
- [CWE-209: Generation of Error Message Containing Sensitive Information](https://cwe.mitre.org/data/definitions/209.html)
- [CWE-548: Exposure of Information Through Directory Listing](https://cwe.mitre.org/data/definitions/548.html)
- [OWASP HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)

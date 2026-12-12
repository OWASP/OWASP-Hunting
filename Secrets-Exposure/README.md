# Secrets and API-Key Exposure

## Description
Credentials, tokens and keys leak through client-side JavaScript and source maps, public repositories and their history, build artifacts, container layers, mobile app packages, logs and error pages. A leaked secret often gives direct access to a cloud account, a database, a payment or messaging provider, or an internal API, so exposure is high impact even when the bug itself is simple. This category lists detection patterns and search commands, not credentials.

## Common Attack Vectors
- Secrets embedded in bundled JavaScript, source maps and HTML comments
- Configuration and environment files, backups and VCS history exposed on the web
- Committed keys in repositories, forks, gists, issues and CI logs
- Keys in mobile apps, desktop installers and container image layers
- Verbose errors and debug pages that print connection strings and tokens
- Pre-signed URLs and tokens with excessive lifetime or scope
- Third-party secrets in public API documentation and Postman collections

## Testing Approach
Collect JavaScript, source maps and public repository content within your scope, then search with the patterns here. Treat every match as a lead and confirm the format and context by reading the code around it. Do not use a discovered credential beyond the minimum your program allows to show that it is live (many programs prohibit any use); never access customer data, never copy secrets into reports in full, and redact all but the first few characters. Report the location, the type, the exposure period if known, and the rotation advice. Rotate a secret as soon as it has been found.

## Payloads
See `secrets-exposure-patterns.txt` for regular expressions, search commands and exposure locations. The file contains patterns and formats only; it must not contain real or realistic-looking credentials.

## Remediation

### 1. **Keep Secrets Out of Code, Configuration and Client Applications**
- Do not hardcode credentials in source code, configuration committed to version control, or mobile apps
- Do not ship secrets in anything delivered to a client, such as JavaScript bundles, mobile packages or desktop installers. Have a server you control call the third-party service and keep the credential there
- Review what each release publishes (bundles, source maps, packages, installers, documentation and shared API collections) before it ships

### 2. **Store Secrets in a Dedicated Secrets Manager**
- Centralize secrets in a secrets management system instead of scattering them across files and variables, and prefer a dedicated secrets service over a general configuration store
- Scope access to individual secrets or paths with least-privilege policies, and give each workload its own credentials
- Separate the roles that administer the secrets platform from the roles that read secrets, and audit access

### 3. **Deliver Secrets at Runtime, Not at Build Time**
- Inject secrets into workloads at deployment time through the orchestrator or a secrets manager, never into images
- Do not hardcode secrets with Docker `ENV` or `ARG` instructions, because they leak through the image and container definition
- Avoid passing secrets through environment variables where feasible. Prefer mounted files or direct retrieval from the secrets manager
- Do not place secrets in volumes or other mechanisms shared between deployments

### 4. **Stop Secrets Before They Are Committed**
- Run secret detection in the developer's workflow, for example in the IDE or a pre-commit hook, and enable push protection on the repository host so pushes that contain supported secret types are blocked
- Use more than one detection tool and compare their results to find gaps
- Include signatures for each type of secret you use: API keys, connection strings, private keys, session tokens, passwords and platform-specific credentials
- Treat secrets as part of the attack surface in threat modeling

### 5. **Scan Everything That Is Built, Stored or Published**
- Scan repository history and not only the current files, and scan container images and build artifacts
- Scan logs, CI output and documentation that is shared outside the team
- Keep a standard test secret for each secret type so scan findings are easy to tell apart from real secrets

### 6. **Prefer Short-Lived, Narrowly Scoped Credentials**
- Use dynamic or ephemeral credentials with short lifetimes where the backing service supports them
- Enforce expiry in the service that accepts the credential, because a lease that expires only in the secrets manager does not by itself make the credential invalid
- Give tokens and pre-signed URLs the shortest lifetime and narrowest scope that the task needs
- Use short-lived identity federation for pipelines instead of static keys

### 7. **Rotate and Revoke**
- Automate rotation of static credentials and keys, with a frequency based on the credential's privilege and exposure
- Rotate immediately when compromise is suspected, and revoke secrets that are no longer needed or whose workloads are decommissioned
- Design systems so a secret can be revoked and replaced quickly, and so revocation status can be checked

### 8. **Keep Secrets Out of Logs and Error Output**
- Do not log secrets in plaintext. Remove, mask, hash or encrypt access tokens, passwords, session identifiers, database connection strings, encryption keys and sensitive URL query values before they are recorded
- Return generic error messages to users and keep detailed errors, stack traces and connection details in server-side logs
- Turn off debug pages and verbose errors in production

### 9. **Respond Quickly to an Exposure**
- Revoke the exposed secret, issue a replacement, and remove the secret from the exposed location, including code and logs
- Do not treat deleting a file or commit as enough: assume that anyone who could read the secret has a copy, and review usage logs to see who accessed it and when
- Rewriting repository history can remove a secret from later views, but it breaks links to commits and does not undo the exposure. Weigh the consequences before doing it
- Know in advance whom to alert, how to contain the exposure and what information to log

### 10. **Document, Monitor and Test**
- Record for each secret who has access, how it is rotated, what depends on it and who to contact in an incident, so rotation does not break unknown consumers
- Log attempts to use revoked secrets, and send secret-access logs to one place that incident responders can reach
- Practice detection and response regularly, and update the documentation after each incident

**Related OWASP cheat sheets:** [Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html), [Cloud Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Cloud_Secrets_Management_Cheat_Sheet.html), [Docker Security](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html), [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [Error Handling](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) and [Mobile Application Security](https://cheatsheetseries.owasp.org/cheatsheets/Mobile_Application_Security_Cheat_Sheet.html). For repository-host protection, see [GitHub: About push protection](https://docs.github.com/en/code-security/secret-scanning/introduction/about-push-protection).

## References
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP A07:2021 Identification and Authentication Failures](https://owasp.org/Top10/A07_2021-Identification_and_Authentication_Failures/)
- [CWE-798: Use of Hard-coded Credentials](https://cwe.mitre.org/data/definitions/798.html)

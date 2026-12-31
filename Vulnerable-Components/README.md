# Vulnerable Components

## Description
Using components with known vulnerabilities can lead to serious security breaches. This includes libraries, frameworks, and other software modules that run with the same privileges as the application. Vulnerable components can be exploited to achieve various attacks ranging from data theft to server takeover.

## Common Issues
- Outdated libraries
- Unpatched frameworks
- Deprecated components
- Components with known CVEs
- Unnecessary dependencies

## Common Attack Vectors
- Third-party libraries
- JavaScript frameworks
- Server-side frameworks
- CMS platforms
- Plugins and extensions
- Operating system packages

## Testing Approach
Identify the versions of components used by the application and check them against vulnerability databases for known security issues.

## Remediation

### 1. **Keep an Inventory of Every Component**
- Generate a software bill of materials (SBOM) for each release in a standard machine-readable format, listing direct and transitive dependencies
- Reconcile the inventory with the final package or container image, and include bundled libraries and operating system packages, because manifests alone can misrepresent what ships
- Record gaps explicitly: a component missing from an SBOM is not evidence that it is absent
- Map each release's inventory to the systems it is deployed on, so a new advisory can be traced to the affected systems

### 2. **Scan Continuously**
- Run dependency scanning (software composition analysis) in CI from the start of a project, and rescan released and deployed software as new advisories appear
- Choose tools that use several reliable vulnerability sources, because a publicly disclosed flaw does not always have a CVE
- Suppress a false positive per CVE, never for the whole component, so other vulnerabilities in it still alert

### 3. **Prioritize by Risk, Not Only by Severity Score**
- A CVSS score measures severity, not the likelihood of exploitation. Handle vulnerabilities in the CISA Known Exploited Vulnerabilities catalog first
- Use the EPSS exploit probability to order issues of similar severity. A low score means later, not never
- Consider whether the vulnerable function is reachable from untrusted input, and record that analysis
- Check a supplier's "not affected" (VEX) statement against your exact version and deployment before relying on it

### 4. **Update to the Fixed Version**
- Test the fixed version in a non-production environment, update code that depended on changed behavior, and release once the tests pass
- When the vulnerable component is transitive, act on the direct dependency that brings it in
- Use automated update pull requests (for example Renovate) so updates arrive in small, reviewable steps
- Keep automated tests for the features that use each important component, so updates can be validated quickly

### 5. **Apply Temporary Mitigations While No Fix Is Available**
- Follow the provider's workaround or list of affected functions when one exists
- Disable or isolate the affected functionality where possible. Use an input-validation wrapper or a WAF rule only if it blocks the exploitation conditions on every reachable call path, and treat it as temporary
- Record the CVE and the mitigation in the project, and track the upgrade or replacement that removes the vulnerable component

### 6. **Backport When the Fix Cannot Be Adopted**
- Confirm the upgrade is really blocked (breaking major version, transitive pin, unsupported runtime) and record the blocker so it can be re-tested later
- For operating system packages, take the distribution's patched build rather than maintaining a private patch
- When patching in-house, carry over only the security change. Verify that a test reproducing the flaw fails on the unpatched component and passes on the patched one, and that the component's own tests still pass
- Publish the patched artifact through the registry or proxy the build already trusts, record its provenance, and drop it as soon as the fixed upstream version can be adopted

### 7. **Replace Unmaintained and Unfixable Components**
- Report the issue to the provider, and contribute a fix upstream where the component is open source
- If the provider will not fix it or does not respond, start evaluating a better-maintained replacement
- Before adopting a component, check that it is actively maintained, has a documented process for reporting vulnerabilities, and keeps its own dependencies updated
- Remove dependencies, plug-ins and extensions that are not used or no longer needed

### 8. **Do Not Trust Version Numbers Alone**
- Scanners can keep flagging a backported fix because they match on version numbers. Handle this with a scoped suppression, not by editing a version string to silence the alert
- Where the version is the only evidence, confirm against the vendor advisory whether the fix is present

### 9. **Lock and Verify What You Install**
- Install from lockfiles so the build uses only versions that were previously reviewed
- Obtain components from a controlled source such as a private repository or proxy, and verify package integrity with hashes or checksums where the tooling supports it

**Related OWASP cheat sheets:** [Vulnerable Dependency Management](https://cheatsheetseries.owasp.org/cheatsheets/Vulnerable_Dependency_Management_Cheat_Sheet.html), [Dependency Graph and SBOM](https://cheatsheetseries.owasp.org/cheatsheets/Dependency_Graph_SBOM_Cheat_Sheet.html), [Software Supply Chain Security](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html) and [Virtual Patching](https://cheatsheetseries.owasp.org/cheatsheets/Virtual_Patching_Cheat_Sheet.html). Prioritization sources: [CISA Known Exploited Vulnerabilities catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) and [FIRST EPSS](https://www.first.org/epss/).

## Resources
See `vulnerable-components-list.txt` for a list of commonly vulnerable components and their indicators.

## Additional Payloads
See `cve-reference-list.txt` for A CVE-keyed list (about 100 entries) of widely exploited component flaws across Java, JavaScript, Python, PHP, servers, appliances and media libraries, with affected versions and a safe detection hint. Triage leads only; confirm against the vendor advisory.

## References
- [OWASP Top 10:2021 A06:2021 Vulnerable and Outdated Components](https://top10.owasp.org/A06_2021-Vulnerable_and_Outdated_Components/)
- [CWE-1104: Use of Unmaintained Third Party Components](https://cwe.mitre.org/data/definitions/1104.html)
- [CWE-1395: Dependency on Vulnerable Third-Party Component](https://cwe.mitre.org/data/definitions/1395.html)

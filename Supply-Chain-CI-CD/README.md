# Supply Chain and CI/CD Security

## Description
Software supply-chain and CI/CD weaknesses let an attacker run code in a build, publish or deploy pipeline without touching the production application. This category covers dependency confusion and typosquatting, malicious install scripts, GitHub Actions and other CI workflow injection, secrets in repositories and artifacts, over-permissive CI tokens and exposed build infrastructure. Pipelines often hold cloud and registry credentials, so one injection can reach production.

## Common Attack Vectors
- Internal package names that are unclaimed on public registries (npm, PyPI, RubyGems, Maven, NuGet)
- Typosquatted or lookalike package names, and install-time scripts (`preinstall`, `postinstall`, `setup.py`)
- GitHub Actions workflows that put untrusted input (issue titles, PR titles, branch names, comment bodies) into `run:` steps
- `pull_request_target` and `workflow_run` workflows that check out and execute untrusted code
- Self-hosted runners shared with public repositories
- Secrets in commit history, build logs, artifacts, container image layers and CI variables
- Unpinned third-party actions and base images; mutable tags; lockfile tampering
- Exposed CI servers (Jenkins, GitLab Runner, TeamCity), unauthenticated dashboards and script consoles

## Testing Approach
Test only repositories and registries you own or are explicitly authorised to test. For dependency confusion, list package names from manifests and lockfiles of an in-scope target, then check whether each name is claimed publicly. Prove it with an inert package that only makes a DNS callback, never with code that reads environment or files. For Actions injection, read workflows for `${{ github.event.* }}` used inside `run:` blocks and review trigger types and permissions. Report the vulnerable pattern and a minimal proof on a fork or test repository.

## Payloads
See `supply-chain-ci-payloads.txt` for detection commands, vulnerable workflow patterns and inert callback packages. Use unique tokens and your own callback host.

## Local lockfile consistency check

Use the same `npm ci` command used by the website build to check a synthetic package. This example uses two local tarballs, runs offline, and disables lifecycle scripts.

```bash
(
  set -eu
  fixture_dir=$(mktemp -d)
  trap 'rm -rf "$fixture_dir"' EXIT
  cd "$fixture_dir"

  mkdir dependency
  for version in 1.0.0 2.0.0; do
    printf '{"name":"fixture-dep","version":"%s","private":true}\n' "$version" > dependency/package.json
    npm pack ./dependency --offline --ignore-scripts
  done

  cat > package.json <<'JSON'
{"name":"lockfile-check","version":"1.0.0","private":true,"dependencies":{"fixture-dep":"file:fixture-dep-1.0.0.tgz"}}
JSON

  npm install --package-lock-only --offline --ignore-scripts --no-audit --no-fund
  npm ci --offline --ignore-scripts --no-audit --no-fund

  npm pkg set dependencies.fixture-dep=file:fixture-dep-2.0.0.tgz
  if npm ci --offline --ignore-scripts --no-audit --no-fund > mismatch.log 2>&1; then
    echo "Expected npm ci to reject the mismatched lockfile." >&2
    exit 1
  fi
  cat mismatch.log
  grep -Fq 'EUSAGE' mismatch.log
  grep -Fq 'fixture-dep@1.0.0 does not satisfy fixture-dep@2.0.0' mismatch.log
)
```

The first `npm ci` succeeds because the manifest and lockfile agree on version 1.0.0. The second reports `EUSAGE` because the manifest requests version 2.0.0 while the lockfile still records 1.0.0.

## Remediation

### 1. **Resolve Dependencies from Controlled Sources**
- Configure package managers to use a single private feed or proxy rather than querying several registries and picking the highest version
- Use scoped names or reserved ID prefixes for internal packages (for example scoped npm packages or NuGet ID prefixes), and map each scope to the private registry explicitly
- Reserve internal package names on public registries where the ecosystem allows it
- Review new dependencies before adding them: check the exact name against the project you intended, and check maintenance and ownership

### 2. **Pin and Verify Dependencies**
- Commit lockfiles and install from them in CI so the build fails if the lockfile and manifest disagree (for example `npm ci`)
- Verify package hashes where the tooling supports it (for example pip hash-checking mode with `--require-hashes`)
- Commit the package-manager configuration that controls registries and scopes (such as `.npmrc`) so CI uses the same settings as developers
- Pin container base images to an immutable digest rather than a mutable tag, and update the digest through reviewed changes

### 3. **Limit Install-Time Code Execution**
- Disable lifecycle scripts by default where the package manager allows it (for example `ignore-scripts=true` for npm), and allow them only for packages that need them
- Where the ecosystem allows it, prefer prebuilt binary distributions over source distributions that run build code at install time (for example pip `--only-binary :all:`)

### 4. **Never Put Untrusted Input Directly into Scripts**
Issue titles, PR titles, branch names and comment bodies are attacker-controlled. Pass them to a step through an intermediate environment variable, or to an action as an argument, instead of expanding them inside the script text:
```yaml
# Vulnerable: the expression is expanded into the shell script
- run: echo "${{ github.event.pull_request.title }}"

# Safer: the value is passed as data through an environment variable
- env:
    TITLE: ${{ github.event.pull_request.title }}
  run: echo "$TITLE"
```
Quote shell variables, and have code scanning check workflow files for this pattern.

### 5. **Handle Privileged Triggers Carefully**
- Avoid `pull_request_target` and `workflow_run` unless the workflow needs the privileged context
- Never check out or execute code from a fork or other untrusted pull request in a workflow that has secrets or write access
- Treat artifacts produced by other workflows as untrusted input
- Split work into an unprivileged workflow that builds and tests untrusted code and a separate privileged workflow that only consumes its vetted output

### 6. **Apply Least Privilege to Pipeline Credentials**
- Set the default CI token permissions to read-only and grant extra permissions per job
- Prefer short-lived credentials issued through OIDC federation over long-lived cloud keys stored as CI variables
- Scope each secret to the environment and job that needs it, and use required reviewers on environments that hold deployment secrets
- Give deployment identities only the operations and resources they need

### 7. **Pin and Audit Third-Party Actions and Plug-Ins**
- Pin third-party actions to a full-length commit SHA, not a tag or branch, and pin tags only for creators you trust
- Read the source of an action before adopting it, and keep pinned versions current through reviewed update pull requests (for example Dependabot version updates)
- Vet CI server plug-ins like any other software, keep them patched, and remove ones that are no longer needed

### 8. **Harden Runners and Build Environments**
- Do not use self-hosted runners for public repositories, because anyone who can open a pull request can run code on them
- Run builds in ephemeral, isolated environments (for example just-in-time runners or fresh VMs and containers) and do not share build caches across trust levels
- Keep secrets and sensitive network access off runner machines
- Segregate build infrastructure from other networks and remove unused services

### 9. **Keep Secrets Out of Repositories, Logs and Artifacts**
- Do not hardcode secrets in source or pipeline configuration, and scan commits, build logs, artifacts and image layers for them
- Do not print secrets or pass them on command lines
- If a secret reaches a log, repository or artifact, delete the exposed copy and rotate the secret, because log redaction is not guaranteed
- Rotate pipeline secrets on a schedule and keep an inventory of what is stored and who owns it

### 10. **Protect the Source Repository and CI Server**
- Require reviewed pull requests, protected branches and signed commits, and do not enable auto-merge on code that deploys
- Require review of workflow and pipeline files (for example with `CODEOWNERS`), and keep pipeline configuration under version control
- Require MFA and authenticated access to the CI server, restrict network access to it, and keep the server and its operating system patched
- Require manual approval before production deployment

### 11. **Verify Artifacts Before Deployment**
- Generate provenance for builds (for example SLSA provenance) and verify it before deploying
- Sign release artifacts and verify signatures at the point of consumption
- Publish through a private artifact repository that cannot be bypassed, and scan the final build output for secrets and unexpected components

### 12. **Monitor and Respond**
- Keep an inventory of dependencies and build tools, and monitor them for known vulnerabilities
- Send CI, SCM and artifact-repository logs to a central system and alert on anomalies such as unexpected outbound connections or changes to workflow files
- Use tools that flag risky pipeline practices, such as code scanning of workflows or OpenSSF Scorecard

**Related OWASP cheat sheets:** [Software Supply Chain Security](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html), [CI/CD Security](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html), [NPM Security](https://cheatsheetseries.owasp.org/cheatsheets/NPM_Security_Cheat_Sheet.html) and [Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

## References
- [OWASP Software Supply Chain Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html)
- [GitHub: Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions)
- [OWASP Top 10 CI/CD Security Risks](https://owasp.org/www-project-top-10-ci-cd-security-risks/)
- [CWE-494: Download of Code Without Integrity Check](https://cwe.mitre.org/data/definitions/494.html)
- [CWE-1357: Reliance on Insufficiently Trustworthy Component](https://cwe.mitre.org/data/definitions/1357.html)

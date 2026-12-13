# Cloud and Container Security

## Description
Cloud and container weaknesses are mostly misconfiguration: public storage, over-privileged identities, exposed management interfaces, reachable metadata services, and containers or clusters with unsafe defaults. This category covers storage buckets, metadata services, IAM misconfiguration indicators, Kubernetes and Docker API exposure, container breakout preconditions and secrets in images and environment. For metadata access through SSRF see `SSRF/`.

## Common Attack Vectors
- Publicly listable or writable buckets and blob containers; exposed pre-signed URLs and SAS tokens
- Metadata services (169.254.169.254 and equivalents) reachable from application code
- Over-permissive IAM roles, wildcard policies and credentials in environment variables or images
- Exposed Docker daemon (2375/2376), Kubernetes API (6443/8080), kubelet (10250/10255), etcd (2379) and dashboards
- Privileged containers, mounted Docker socket, host namespaces and dangerous capabilities
- Serverless and CI roles with trust-policy gaps; cross-account `AssumeRole` misconfiguration
- Public container registries and images containing secrets

## Testing Approach
Test only accounts, clusters and buckets you own or are authorised to assess. Start unauthenticated and read-only: list a bucket, query an exposed API for its version, read the identity of the current credentials (`sts get-caller-identity`, `kubectl auth whoami`). Use `can-i` style checks to enumerate permissions instead of exercising them. Do not read, copy or delete data from storage you do not own. Stop at proof of access and document the least-privilege fix.

## Remediation

### 1. **Never Expose Container and Cluster Management Interfaces**
- Do not enable the Docker daemon on a TCP socket without authentication and encryption, and do not mount `/var/run/docker.sock` into containers. Read-only mounting does not make the API read-only
- Block network access to the Kubernetes API server, kubelets and etcd except from trusted networks, and require authentication and authorization on all of them
- Protect etcd with strong credentials such as mutual TLS client certificates, and isolate it behind a firewall that only the API servers can reach
- Do not expose cluster web UIs to the public. Remove unmaintained dashboards, and run any UI with limited privileges behind authentication, with multi-factor authentication where possible

### 2. **Use Least-Privilege Identities and Access**
- Give workloads their own identities with narrowly scoped roles and short-lived credentials, not embedded long-lived access keys
- Avoid broad built-in roles such as `*FullAccess`, `Contributor`, `Owner` and `Editor`. Add explicit deny guardrails for high-impact actions such as deleting data stores, backups, audit logs or encryption keys
- Enable Kubernetes role-based access control and review role bindings for unnecessary `cluster-admin`

### 3. **Keep Storage Private**
- Treat any data placed in public object storage as public. Use it only for non-sensitive resources meant for everyone
- Give applications access through workload identities and IAM policies, and use signed URLs only where direct access to a specific object is needed, with an expiry

### 4. **Protect Metadata Services**
- Treat instance metadata services as sensitive, because SSRF is often used to steal credentials and tokens from them
- On AWS, migrate to IMDSv2 and disable IMDSv1, as defense in depth that mitigates some SSRF cases
- Block pod access to the node's metadata endpoint, because a pod that can reach it can use the node's cloud credentials
- See the SSRF category for application-level destination controls

### 5. **Harden Containers**
- Run containers as a non-root user, drop capabilities and add back only the ones that are needed, and prevent privilege escalation inside the container
- Do not run containers with the `--privileged` flag, which grants all Linux capabilities. Enforce the Kubernetes Pod Security Standards with the built-in Pod Security Admission to stop risky pods from being deployed
- Use a Linux security module such as seccomp, AppArmor or SELinux, limit resources, and set root filesystems and volumes to read-only where possible
- Use minimal base images, such as distroless or empty images, to reduce what an attacker can use

### 6. **Segment the Network**
- Scope security groups and firewall rules by workload role and exposure, not just by subnet, and override platform defaults that let internal hosts talk freely to each other
- Keep internet-facing tiers separate from databases and administrative hosts
- Use Kubernetes network policies to control traffic between pods and namespaces
- Be careful when mapping container ports to the host, because host firewall tools may not filter published ports as expected

### 7. **Keep Secrets Out of Images and Environment**
- Do not put secrets in images, build arguments or `ENV` instructions, or in version control. Use the orchestrator's or a secrets manager's injection instead
- Encrypt Kubernetes secrets at rest, and consider an external secrets manager
- Scan images and repositories for exposed secrets

### 8. **Control the Image Supply Chain and Patch**
- Pull images only from authorized registries, scan them in the CI pipeline and continuously afterwards, and enforce image provenance at admission
- Keep the host, the container runtime and Kubernetes up to date. Rebuild and redeploy images to patch what is inside them, because running containers are not updated in place

### 9. **Log, Monitor and Detect**
- Enable Kubernetes audit logging and cloud audit logs, and log at `Metadata` level for secrets and config maps so secret values do not enter the log
- Monitor runtime activity and network traffic for unexpected behavior
- Rotate infrastructure credentials frequently

**Related OWASP cheat sheets:** [Docker Security](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html), [Kubernetes Security](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html), [Secure Cloud Architecture](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Cloud_Architecture_Cheat_Sheet.html), [Infrastructure as Code Security](https://cheatsheetseries.owasp.org/cheatsheets/Infrastructure_as_Code_Security_Cheat_Sheet.html), [Network Segmentation](https://cheatsheetseries.owasp.org/cheatsheets/Network_Segmentation_Cheat_Sheet.html) and [Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

## Payloads
See `cloud-container-payloads.txt` for read-only enumeration commands, exposure checks, metadata endpoints and indicators of risky configuration.

## References
- [OWASP Cloud-Native Application Security Top 10](https://owasp.org/www-project-cloud-native-application-security-top-10/)
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html)
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html)

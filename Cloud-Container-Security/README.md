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

## Local Container Runtime Identity Check

Before testing container breakout preconditions, confirm the baseline: the service runs as its configured non-root user, and that user can read the service's working directory. The script below builds a small project-owned sample image from a Dockerfile it passes on stdin, so no build context is sent. The image creates a non-root user `app` (UID 10001), sets it with `USER`, and holds one synthetic file in `/srv/app`. The script then records the configured user, the effective user ID, the working directory and the file content, and removes the image. It needs a local Docker engine and the Python standard library. It starts nothing that listens on a port and mounts nothing from the host. The base image `alpine:3.20` is pulled on first use.

```python
import subprocess

IMAGE = "owasp-hunting-identity-check:local"
DOCKERFILE = """\
FROM alpine:3.20
RUN addgroup -g 10001 -S app && adduser -u 10001 -S -G app app \\
 && mkdir /srv/app && echo "synthetic fixture" > /srv/app/fixture.txt \\
 && chown -R app:app /srv/app
USER app
WORKDIR /srv/app
CMD ["cat", "fixture.txt"]
"""  # project-owned sample image, built from stdin so no build context is sent


def docker(*args, stdin=None):
    done = subprocess.run(["docker", *args], input=stdin, capture_output=True, text=True, check=True)
    return done.stdout.strip()


try:
    docker("build", "--quiet", "--tag", IMAGE, "-", stdin=DOCKERFILE)
    configured = docker("image", "inspect", "--format", "{{.Config.User}}", IMAGE)
    uid = docker("run", "--rm", IMAGE, "id", "-u")
    workdir = docker("run", "--rm", IMAGE, "pwd")
    fixture = docker("run", "--rm", IMAGE)  # runs the default command: cat fixture.txt
    override = docker("run", "--rm", "--user", "root", IMAGE, "id", "-u")  # negative control
finally:
    subprocess.run(["docker", "rmi", "--force", IMAGE], capture_output=True)

print(f"configured user : {configured}")
print(f"effective uid   : {uid}")
print(f"working dir     : {workdir}")
print(f"fixture content : {fixture}")
print(f"root override   : uid {override}")
assert configured == "app", f"configured user is {configured!r}, expected 'app'"
assert uid == "10001", f"service runs as uid {uid}, expected 10001"
assert workdir == "/srv/app", f"working directory is {workdir}"
assert fixture == "synthetic fixture", f"fixture unreadable: {fixture!r}"
assert override == "0", "negative control failed: --user root did not give uid 0"
```

A passing run prints the following and exits with status 0:

```text
configured user : app
effective uid   : 10001
working dir     : /srv/app
fixture content : synthetic fixture
root override   : uid 0
```

Any other result raises an `AssertionError`, for example `configured user is '', expected 'app'` if the `USER app` line is removed from the Dockerfile, in which case the container runs as root. The last line is a negative control: it shows that the check can tell root from the configured user. To check your own image, replace `IMAGE` with its tag, skip the build step, and compare `docker image inspect --format '{{.Config.User}}'` and `docker run --rm <image> id -u` with the values you expect. For a Kubernetes workload, compare the pod's `securityContext.runAsUser` with the output of `id -u` inside the container.

## References
- [OWASP Top 10:2021 A05:2021 Security Misconfiguration](https://owasp.org/Top10/A05_2021-Security_Misconfiguration/)
- [CWE-16: Configuration](https://cwe.mitre.org/data/definitions/16.html)
- [CWE-269: Improper Privilege Management](https://cwe.mitre.org/data/definitions/269.html)
- [OWASP Cloud-Native Application Security Top 10](https://owasp.org/www-project-cloud-native-application-security-top-10/)
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html)
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html)

# OAuth and OpenID Connect (OIDC)

## Description
OAuth/OIDC vulnerabilities arise when authorization responses, tokens or linked identities are not bound to the correct client, issuer, user session and redirect destination. OAuth authorization and OIDC authentication have different token and validation requirements.

## Common Attack Vectors
- State and nonce binding
- PKCE enforcement and downgrade behavior
- Authorization-code reuse and client binding
- Redirect URI validation
- Issuer mix-up and ID-token audience validation
- Account linking and identity collisions
- Refresh-token rotation and revocation

## Testing Approach
Provision two test users, two clients and a controlled authorization server. Capture a working authorization-code flow and mutate one parameter at a time. Query strings below are fragments for the authorization endpoint; token bodies are form-encoded replacements. Substitute registered lab identifiers and freshly issued test values. Omission of state is not itself proof of a flaw when another correct CSRF defense binds the flow.

Verify the logged-in subject, issuer, client and granted scope after each operation. Reusing an authorization code should fail. A verifier mismatch must fail for a PKCE-bound code. Account-link tests require explicit confirmation and a recent session according to application policy. Use JWT-Vulnerabilities for claim-level token fixtures and Session-Management for lifecycle sequences.

## Remediation

### 1. **Use the Authorization Code Grant with PKCE**
- Use the authorization code grant with PKCE (`response_type=code`) for all client types, including single-page and native applications
- Do not use the implicit grant, which exposes access tokens in the URL, and do not use the resource owner password credentials grant, which exposes user credentials to the client
- Use the hybrid `code id_token` response type only when an ID token is needed at the authorization endpoint, and always obtain access tokens from the token endpoint

### 2. **Implement and Enforce PKCE Correctly**
- Make the PKCE challenge, or the OIDC `nonce`, specific to one transaction and bound to the client and the user agent that started it
- Use a challenge method that does not expose the verifier in the authorization request
- Authorization servers must enforce the `code_verifier` at the token endpoint whenever the authorization request carried a `code_challenge`, and must accept a `code_verifier` only if a `code_challenge` was present in the authorization request, to prevent downgrade

### 3. **Bind the Response to the Request (State and Nonce)**
- Protect the authorization response against CSRF with PKCE when the authorization server supports it, with the OIDC `nonce`, or with a one-time `state` value that is securely bound to the user agent
- A missing `state` is not a flaw by itself when another correct CSRF defense binds the flow

### 4. **Validate Redirect URIs Strictly**
- Compare redirect URIs against the pre-registered values by exact string matching. The only exception is the port number of loopback redirect URIs for native apps
- Do not accept wildcard or partial matches, and do not allow the `http` scheme except for loopback redirects by native clients
- Do not expose open redirectors on the client or the authorization server, because they allow authorization codes and tokens to leak
- Have the authorization server store the complete redirect URI used in the authorization request and compare it with the `redirect_uri` sent at the token endpoint

### 5. **Make Authorization Codes Single-Use and Client-Bound**
- Issue each authorization code for one client and one redirect URI, and accept it only once
- Reject a code that was issued to another client or that was already redeemed

### 6. **Defend Against Mix-Up When Using Several Authorization Servers**
- Use the issuer (`iss`) parameter in the authorization response, or the `iss` claim in the ID token, to confirm which server answered
- If those options are not available, use a distinct redirect URI for each authorization server

### 7. **Validate ID Tokens Completely**
- Require the ID token's `iss` to match the issuer identifier exactly, and its `aud` to contain your own `client_id`. Reject tokens that list additional audiences you do not trust
- Verify the signature using the issuer's keys and the expected algorithm, check that the current time is before `exp`, and check that the `nonce` matches the value sent in the request
- Treat ID tokens and access tokens separately: they serve different purposes and have different validation rules. For claim-level token checks, see the JWT-Vulnerabilities category

### 8. **Identify Users by Issuer and Subject, and Confirm Account Linking**
- Use the combination of `iss` and `sub` as the stable identifier of an end user. Other claims, such as email, are not guaranteed to be unique or stable
- Require explicit confirmation and a recent session before linking an external identity to an existing local account, according to your policy
- Do not let clients choose their own `client_id`, `sub` or any claim that could be confused with a genuine resource owner

### 9. **Restrict and Constrain Access Tokens**
- Limit access token privileges to the minimum the use case needs, and restrict tokens to a specific resource server (audience), preferably one
- Have each resource server verify, on every request, that the token was meant for it and for the requested resource and action, and refuse the request if not
- Where replay of a leaked token is a concern, use sender-constrained tokens through DPoP or mutual TLS

### 10. **Protect Refresh Tokens**
- Sender-constrain refresh tokens with DPoP or mutual TLS, or use refresh token rotation, where each use issues a new refresh token and invalidates the old one so replay can be detected
- Expire refresh tokens for clients that have been inactive, and support revocation

### 11. **Authenticate Clients and Protect the Transport**
- Authenticate confidential clients to the token endpoint, preferring asymmetric methods such as mutual TLS or `private_key_jwt`, so the authorization server does not store shared secrets
- Never send authorization responses over unencrypted connections, and use TLS end to end

### 12. **Harden the Device Authorization Grant If You Offer It**
- Enable it only for clients that are actually input-constrained, and assess the risk of phishing before offering any cross-device flow
- Use short-lived, rate-limited, high-entropy user codes that can be used only once, or a few times at most, and show the user the client and device being authorized
- Limit the scopes and lifetimes of tokens issued through these flows

**Related OWASP cheat sheets:** [OAuth 2.0 Protocol](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html), [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) and [Unvalidated Redirects and Forwards](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html). Specifications: [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700) and [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html).

## Payloads
See `oauth-oidc-payloads.txt` for parameter variants and two-session sequences. Placeholder codes and tokens must be replaced only with locally issued lab values.

## Local State Lifecycle Check

Before testing flow binding, confirm the baseline: the client accepts the `state` it stored for the session exactly once, and rejects a missing or stale value without signing the user in. The script below uses a mock authorization server and a local callback handler. The client stores a random `state` with its creation time in a test session; the callback removes it on first use and rejects values older than `STATE_TTL`. It uses only the Python standard library and never contacts the network.

```python
import hmac
import secrets
import time
import urllib.parse

STATE_TTL = 300  # seconds a stored state value stays valid


class MockAuthorizationServer:
    """Issues one-time codes for a synthetic user; never contacts the network."""

    def __init__(self):
        self.codes = {}

    def authorize(self, url):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        code = secrets.token_urlsafe(16)
        self.codes[code] = "demo-user"
        return f"{q['redirect_uri']}?" + urllib.parse.urlencode({"code": code, "state": q["state"]})

    def token(self, code):
        return self.codes.pop(code)


class Client:
    def __init__(self, auth_server, clock=time.monotonic):
        self.auth, self.clock = auth_server, clock

    def start_login(self, session):
        session["oauth_state"] = (secrets.token_urlsafe(32), self.clock())
        params = {"response_type": "code", "client_id": "demo-client",
                  "redirect_uri": "http://127.0.0.1/callback", "state": session["oauth_state"][0]}
        return "http://127.0.0.1/authorize?" + urllib.parse.urlencode(params)

    def callback(self, session, url):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        expected, issued_at = session.pop("oauth_state", (None, 0))  # one use only
        if (not expected or not hmac.compare_digest(q.get("state", ""), expected)
                or self.clock() - issued_at > STATE_TTL):
            return 400, "invalid_state"
        session["user"] = self.auth.token(q["code"])
        return 200, "signed_in"


now = [1_000.0]
auth = MockAuthorizationServer()
client = Client(auth, clock=lambda: now[0])

# 1. Expected state is accepted once.
session = {}
login_url = client.start_login(session)
assert client.callback(session, auth.authorize(login_url)) == (200, "signed_in")
assert session["user"] == "demo-user"
del session["user"]
replay = auth.authorize(login_url)  # same state value, fresh code
assert client.callback(session, replay) == (400, "invalid_state") and "user" not in session, "state is single-use"

# 2. Missing state.
session = {}
redirect = auth.authorize(client.start_login(session))
no_state = redirect.split("&state=")[0]
assert client.callback(session, no_state) == (400, "invalid_state") and "user" not in session

# 3. Stale state.
session = {}
redirect = auth.authorize(client.start_login(session))
now[0] += STATE_TTL + 1
assert client.callback(session, redirect) == (400, "invalid_state") and "user" not in session

print("expected state: 200 signed_in, then the same state again: 400 invalid_state")
print("missing state: 400 invalid_state, no user in session")
print(f"stale state (> {STATE_TTL} s): 400 invalid_state, no user in session")
```

A passing run prints the following and exits with status 0:

```text
expected state: 200 signed_in, then the same state again: 400 invalid_state
missing state: 400 invalid_state, no user in session
stale state (> 300 s): 400 invalid_state, no user in session
```

Any other result raises an `AssertionError`, for example if the same `state` works twice or if a callback without `state` signs the user in. To check your own client, replay a completed callback URL, remove `state` from a fresh one, and wait past the state lifetime, then confirm the session has no signed-in user after each.

## References
- [OWASP Top 10:2021 A07:2021 Identification and Authentication Failures](https://owasp.org/Top10/A07_2021-Identification_and_Authentication_Failures/)
- [CWE-287: Improper Authentication](https://cwe.mitre.org/data/definitions/287.html)
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OAuth 2.0 Security Best Current Practice, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html)

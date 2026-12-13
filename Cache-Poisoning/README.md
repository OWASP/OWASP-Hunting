# Web Cache Poisoning

## Description
Web cache poisoning exploits the gap between what a cache treats as part of the cache key and what the origin server actually uses to generate a response. By sending a request with an unkeyed input (e.g. a header the cache ignores but the backend reflects or acts on), an attacker can get a malicious response stored and served to every subsequent visitor who hits that same cached URL.

## Common Issues
- Caches keying only on scheme/host/path while ignoring headers the backend trusts
- Backend reflecting unkeyed headers into responses, redirects, or asset URLs
- Fat GET: query parameters not included in the cache key but still processed by the backend
- Inconsistent normalization between the cache and the origin (parameter/path handling differences)

## Common Attack Vectors
- `X-Forwarded-Host`, `X-Forwarded-Scheme`, `X-Original-URL`, `X-Rewrite-URL` reflected into links/redirects
- `Host` header manipulation when the cache keys on path only
- Unkeyed cookies or query parameters that toggle backend behavior
- Cache deception: tricking the cache into storing a dynamic/authenticated response under a static-looking URL

## Local Cache Policy Check

Before testing poisoning or deception, confirm that the application sends the cache policy you configured. The script below runs a local app with a public help endpoint (`/help`) and a private account endpoint (`/account`). It puts a minimal shared cache in front of the app that keys only on the path, like a CDN. It checks that `/help` carries the configured `max-age` and is served from the cache on the second request. It also checks that `/account` is marked `no-store`, is never stored, and that each synthetic user gets their own page. It uses only the Python standard library (3.9 or later).

```python
import http.client
import http.server
import threading

CACHE_POLICY = {  # path -> Cache-Control the app sends
    "/help": "public, max-age=300",
    "/account": "private, no-store",
}
origin_hits = {path: 0 for path in CACHE_POLICY}


class App(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in CACHE_POLICY:
            return self.send_error(404)
        origin_hits[self.path] += 1
        user = self.headers.get("Cookie", "").removeprefix("session=")  # synthetic session
        text = "Help: reset your password from Settings." if self.path == "/help" else f"Account page for {user}"
        body = text.encode()
        self.send_response(200)
        self.send_header("Cache-Control", CACHE_POLICY[self.path])
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), App)
threading.Thread(target=server.serve_forever, daemon=True).start()


def directives(cache_control):
    return {part.strip().split("=")[0].lower(): part.strip() for part in cache_control.split(",")}


class SharedCache:
    """A minimal shared cache keyed by path only, like a CDN in front of the app."""

    def __init__(self):
        self.stored = {}

    def get(self, path, session):
        if path in self.stored:
            return (*self.stored[path], "HIT")
        conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
        conn.request("GET", path, headers={"Cookie": f"session={session}"})
        resp = conn.getresponse()
        result = (resp.getheader("Cache-Control", ""), resp.read().decode())
        conn.close()
        d = directives(result[0])
        if not {"no-store", "private"} & set(d) and {"max-age", "s-maxage"} & set(d):
            self.stored[path] = result  # storable in a shared cache (RFC 9111, section 3)
        return (*result, "MISS")


cache = SharedCache()

help_cc, _, first = cache.get("/help", "alice")
_, _, second = cache.get("/help", "bob")
assert directives(help_cc).get("max-age") == "max-age=300", help_cc
assert (first, second, origin_hits["/help"]) == ("MISS", "HIT", 1), (first, second, origin_hits)

account_cc, alice_page, first = cache.get("/account", "alice")
_, bob_page, second = cache.get("/account", "bob")
assert "no-store" in directives(account_cc), account_cc
assert (first, second, origin_hits["/account"]) == ("MISS", "MISS", 2), (first, second, origin_hits)
assert (alice_page, bob_page) == ("Account page for alice", "Account page for bob"), bob_page
server.shutdown()

print(f"/help     Cache-Control: {help_cc:<20} -> MISS, HIT  (origin hits: 1)")
print(f"/account  Cache-Control: {account_cc:<20} -> MISS, MISS (origin hits: 2)")
print("bob received the account page for bob, not the one for alice")
```

A passing run prints the following and exits with status 0:

```text
/help     Cache-Control: public, max-age=300  -> MISS, HIT  (origin hits: 1)
/account  Cache-Control: private, no-store    -> MISS, MISS (origin hits: 2)
bob received the account page for bob, not the one for alice
```

Any other result raises an `AssertionError`, for example if `/account` is sent with `public, max-age=60`, which would let the shared cache serve one user's account page to another. To check your own app, request the same paths through your CDN or reverse proxy with two test accounts, and compare `Cache-Control`, the cache status header and the response body.

## Testing Approach
1. Identify caching behavior via response headers (`Cache-Control`, `Age`, `X-Cache`, `CF-Cache-Status`, `Vary`).
2. Find unkeyed inputs: add a header/parameter with a unique marker value and see if it's reflected in the response while the cache still serves a cached hit for the base URL.
3. Confirm actual poisoning by requesting the same URL from a second, unauthenticated client/session and checking whether the malicious value persists.
4. For cache deception, request a path that looks static (e.g. `/account/settings/nonexistent.css`) while authenticated, then check if an unauthenticated request to the same path returns cached private data.

## Remediation

### 1. **Decide What May Be Cached, Route by Route**
- Define an explicit cache policy for every route, and cache only routes that are meant to be shared
- Send `Cache-Control: no-store` for responses that must not be stored, and `private` for responses that only the user's own browser may store
- Do not assume a `Set-Cookie` header or an `Authorization` request header keeps a response out of shared caches

### 2. **Key Everything That Changes the Response**
- Include every input that can change a cacheable response in the cache key, or reject that input for the route
- Use `Vary` for headers that select a representation, such as `Accept-Encoding`, but do not use `Vary: Cookie` as an authorization boundary

### 3. **Do Not Reflect Unkeyed Input Into Cached Responses**
- Trust `Forwarded` and `X-Forwarded-*` headers only when a trusted proxy added or replaced them, and strip them at the edge otherwise
- Build links, redirects and asset URLs from a configured canonical host and scheme, not from request headers
- Do not let a body on a GET request, unkeyed query parameters or unkeyed cookies change a cacheable response

### 4. **Prevent Cache Deception**
- Base cache eligibility on an allowlist of routes and response types, not only on a file extension
- Make dynamic routes reject unexpected path segments and static-looking suffixes, so `/account/settings/x.css` does not reach the account handler
- Check that the URL extension and the response `Content-Type` agree before caching a static asset

### 5. **Keep the Cache and the Origin in Agreement**
- Apply the same URL normalization, path decoding and parameter handling at the CDN, reverse proxy and origin
- Reject ambiguous requests such as conflicting host information, duplicate parameters with different meanings and malformed encodings
- Review CDN rules that override origin `Cache-Control` headers, and give error pages and redirects explicit cache policies

### 6. **Protect Application-Level Caches**
- Include the tenant and every authorization-relevant value in application cache keys, and still check authorization before returning a cached object
- Keep secrets such as session tokens and API keys out of cache keys, since keys often appear in logs

### 7. **Test and Purge**
- Test through the same CDN and proxy path used in production, with two users and an anonymous client requesting the same URL
- Keep a tested purge mechanism, and purge every affected cache layer after fixing a poisoning issue

**Related OWASP references:** [Web Cache Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Cache_Security_Cheat_Sheet.html). See also [PortSwigger: Web cache poisoning](https://portswigger.net/web-security/web-cache-poisoning), [PortSwigger: Web cache deception](https://portswigger.net/web-security/web-cache-deception) and [RFC 9111 (HTTP Caching)](https://www.rfc-editor.org/rfc/rfc9111).

## Payloads
See `cache-poisoning-payloads.txt` for header-based probes and example cache-busting/keying tests.

## Additional Payloads
See `cache-normalization-payloads.txt` for query/path normalization, header/cookie variants, cache-deception paths and escaped GET-body requests. Select the section matching the target input context. Use an isolated cache fixture, preserve request bytes and compare cache keys and responses with a clean control request.

## Additional Payloads
See `web-cache-deception-payloads.txt` for Web cache deception: static-extension suffixes, delimiter and normalisation discrepancies, static-directory prefixes, well-known cached files, cache-header checks and a two-account verification sequence.

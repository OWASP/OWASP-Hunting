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

## Payloads
See `cache-poisoning-payloads.txt` for header-based probes and example cache-busting/keying tests.

## Additional Payloads
See `cache-normalization-payloads.txt` for query/path normalization, header/cookie variants, cache-deception paths and escaped GET-body requests. Select the section matching the target input context. Use an isolated cache fixture, preserve request bytes and compare cache keys and responses with a clean control request.

## Additional Payloads
See `web-cache-deception-payloads.txt` for Web cache deception: static-extension suffixes, delimiter and normalisation discrepancies, static-directory prefixes, well-known cached files, cache-header checks and a two-account verification sequence.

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

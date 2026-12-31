# Mobile Deep Links, App Links and WebView Bridges

## Description
Mobile apps expose entry points through custom URL schemes, Android intent filters, App Links and Universal Links, and they embed WebViews that can reach native code through JavaScript bridges. If these entry points trust their input, an attacker can open internal screens, bypass authentication, steal OAuth codes, load attacker content in a privileged WebView or trigger native actions. This category lists URL and intent patterns for authorised testing of apps you own or are in scope for.

## Common Attack Vectors
- Custom scheme handlers (`myapp://`) that accept unvalidated parameters and URLs
- Android exported activities, services and broadcast receivers
- Intent redirection and implicit intent hijacking
- Unverified App Links (`assetlinks.json`) and Universal Links (`apple-app-site-association`)
- OAuth redirect URIs that use a hijackable custom scheme
- WebViews with `setJavaScriptEnabled`, `addJavascriptInterface`, file access and loadable `javascript:` or `file:` URLs
- Deep links that load a URL into a WebView without allow-listing the host
- Push notification and QR code payloads handled as deep links

## Testing Approach
Extract manifests and URL-scheme registrations (`AndroidManifest.xml`, `Info.plist`), list exported components, then send each deep link with benign values from a test device or emulator. Look for screens that skip authentication, URL parameters loaded into a WebView, and tokens placed in URLs. Verify App Link association files on the web domain. Use `adb` and a proxy against your own build; do not test other users' devices.

## Remediation

### 1. **Prefer Verified App Links and Universal Links Over Custom Schemes**
- Use HTTPS-based Android App Links (`android:autoVerify="true"` with `/.well-known/assetlinks.json`) and iOS Universal Links (`/.well-known/apple-app-site-association`) instead of custom URL schemes (`myapp://`), which any installed app can register and hijack
- Never use a custom URL scheme as an OAuth 2.0 / OIDC redirect URI on mobile when verified App Links, Universal Links, or PKCE with a verified HTTPS redirect are available

### 2. **Restrict Exported Components and Prevent Intent Redirection**
- Set `android:exported="false"` on every Android `Activity`, `Service`, `BroadcastReceiver`, and `ContentProvider` that does not need to be invoked by other apps
- Require explicit signature-level or custom permissions on components that must remain exported, and use explicit intents for internal app navigation
- Never pass an untrusted incoming `Intent` (or nested `Intent` extra) directly to `startActivity()`, `startService()`, or `sendBroadcast()` without validating the target component and stripping sensitive flags such as `FLAG_GRANT_READ_URI_PERMISSION`

### 3. **Validate and Allowlist Every Deep Link URI and Parameter**
- Treat the incoming URI scheme, host, path, and query parameters as untrusted input on both Android (`getIntent().getData()`) and iOS (`application(_:open:options:)` / `NSUserActivity.webpageURL`)
- Allowlist expected hosts, paths, and parameter formats before routing, and reject or fall back safely to the home screen on unexpected values

### 4. **Enforce Authentication and Authorization at the Destination**
- Check that the user has a valid, active session and is authorized for the requested resource before opening sensitive screens or executing actions triggered by a deep link
- Do not place session tokens, passwords, or sensitive identifiers in deep link URLs, as they can be logged or leaked to other apps

### 5. **Harden Embedded WebViews and JavaScript Bridges**
- Keep `setJavaScriptEnabled(false)`, `setAllowFileAccess(false)`, `setAllowFileAccessFromFileURLs(false)`, and `setAllowUniversalAccessFromFileURLs(false)` unless explicitly required
- Allowlist `https://` origins before loading any deep-link-supplied URL into a WebView, and block `javascript:`, `file:`, and `content:` schemes
- Avoid exposing native methods via `addJavascriptInterface` (or `WKScriptMessageHandler`) to pages loaded from untrusted or third-party origins; verify the current origin before executing any bridged native action

### 6. **Apply the Same Validation to Push and QR Deep Links**
- Route URLs received from push notifications and QR code scanners through the same strict URI allowlist and authorization checks as external deep links

**Related references:** [OWASP MASTG: Testing Deep Links](https://mas.owasp.org/MASTG/), [OWASP MASVS](https://mas.owasp.org/MASVS/), [Android Developers: Verify App Links](https://developer.android.com/training/app-links/verify-android-applinks), [Apple: Supporting Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app) and [CWE-939: Improper Authorization in Handler for Custom URL Scheme](https://cwe.mitre.org/data/definitions/939.html).

## Payloads
See `mobile-deeplinks-payloads.txt` for `adb` and URL patterns. Replace package names, schemes and hosts with the target's.

## Local Deep-Link Route Check

Before testing parameter injection or WebView loading, confirm the baseline: the app opens only the routes it registers, each with its intended screen, and anything else lands on one documented fallback. The script below models the link router of a demo app with two registered routes, `demoapp://product/<id>` and `demoapp://settings`, and the fallback `HomeScreen` with the notice "Link not supported". It uses only the Python standard library and synthetic links.

```python
import re
from urllib.parse import urlsplit

SCHEME = "demoapp"
ROUTES = {  # registered routes: host -> (path pattern, screen)
    "product": (r"/(?P<product_id>[0-9]{1,9})", "ProductScreen"),
    "settings": (r"/?", "SettingsScreen"),
}
FALLBACK = ("HomeScreen", {"notice": "Link not supported"})  # documented fallback


def open_link(link):
    url = urlsplit(link)
    route = ROUTES.get(url.netloc) if url.scheme == SCHEME else None
    if route:
        match = re.fullmatch(route[0], url.path)
        if match:
            return route[1], match.groupdict()
    return FALLBACK


CASES = [  # link -> expected (screen, parameters)
    ("demoapp://product/42", ("ProductScreen", {"product_id": "42"})),
    ("demoapp://settings", ("SettingsScreen", {})),
    ("demoapp://product/latest", FALLBACK),  # parameter does not match the route
    ("demoapp://orders/7", FALLBACK),  # route not registered
    ("otherapp://settings", FALLBACK),  # scheme not registered
]
for link, expected in CASES:
    got = open_link(link)
    assert got == expected, (link, got)
    print(f"{link:<26} -> {got[0]} {got[1]}")
```

A passing run prints the following and exits with status 0:

```text
demoapp://product/42       -> ProductScreen {'product_id': '42'}
demoapp://settings         -> SettingsScreen {}
demoapp://product/latest   -> HomeScreen {'notice': 'Link not supported'}
demoapp://orders/7         -> HomeScreen {'notice': 'Link not supported'}
otherapp://settings        -> HomeScreen {'notice': 'Link not supported'}
```

Any other result raises an `AssertionError`, for example if an unregistered host is mapped to a screen of the same name. To check your own debug build, send the same links to an emulator or simulator, for example `adb shell am start -W -a android.intent.action.VIEW -d "demoapp://product/42" <your.debug.package>` on Android or `xcrun simctl openurl booted "demoapp://product/42"` on iOS, and confirm the screen that opens for each one.

## References
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/)
- [OWASP MASVS](https://mas.owasp.org/MASVS/)
- [Android developers: App Links](https://developer.android.com/training/app-links)
- [OWASP Mobile Application Security Cheat Sheet: Deep Link Security](https://cheatsheetseries.owasp.org/cheatsheets/Mobile_Application_Security_Cheat_Sheet.html#deep-link-security)

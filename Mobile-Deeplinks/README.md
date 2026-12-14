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

# Clickjacking (UI Redressing)

## Description
Clickjacking tricks a user into clicking a control in a framed, transparent or disguised page. The user believes they are interacting with the attacker's page, while the click lands on a state-changing action in an authenticated application. Variants include cursor, drag-and-drop, keystroke and likejacking techniques. Defences are `X-Frame-Options`, the CSP `frame-ancestors` directive, and SameSite cookies.

## Common Attack Vectors
- Missing or weak `X-Frame-Options` and `frame-ancestors`
- State-changing pages (delete account, change settings, approve, transfer) that can be framed
- Pages whose framing protection applies only to some routes or only to GET
- Frame-busting JavaScript that can be defeated with `sandbox`, `204` responses or double framing
- Drag-and-drop and text-injection (prefilled forms and URL-fragment prefilling)
- OAuth consent and authorisation screens
- Mobile, browser extension and desktop-embedded web views

## Testing Approach
First check the response headers on the framed page for both `X-Frame-Options` and `Content-Security-Policy: frame-ancestors`. A page is only a finding if it is both frameable and contains a harmful single-click action for an authenticated user. Build a local fixture that frames the target with reduced opacity, click a harmless action using a test account, and confirm the state change. Test authenticated and unauthenticated pages separately and check cookies for `SameSite`, because modern browsers default to `Lax`, which stops credentialed cross-site framing in many cases.

## Remediation

### 1. **Block Framing with CSP `frame-ancestors`**
- Send `Content-Security-Policy: frame-ancestors 'none'` on every HTML response unless a specific need to be framed has been identified. Use `'self'` or an explicit list of trusted origins where framing is required
- Apply the header to every response that contains HTML content, not only to the most sensitive pages
- Deliver the policy as an HTTP response header. `<meta>` tags do not work for `frame-ancestors` or `X-Frame-Options`

### 2. **Add `X-Frame-Options` for Older Browsers**
- Send `X-Frame-Options: DENY`, or `SAMEORIGIN` if the site frames its own pages, as well. If both are present, browsers that support `frame-ancestors` ignore `X-Frame-Options`
- Do not use `ALLOW-FROM`. It is obsolete and fails open in modern browsers, leaving no protection
- Remember that `X-Frame-Options` allows only one value and cannot name several origins. Use `frame-ancestors` when more than one site must frame the page
- Check that proxies and CDNs do not strip the header

### 3. **Use SameSite Cookies as a Second Layer**
- Mark session cookies `SameSite=Lax` or `Strict` so they are withheld from cross-site iframe requests. This helps only where the attack needs an authenticated user, and does not block framing itself
- Do not rely on `SameSite` alone: a same-site sibling subdomain can still frame a page, and some browsers lack support

### 4. **Protect Sensitive Actions Beyond Framing**
- For consent screens, payments and account security settings, require the user to review the action's details and complete transaction authorization, enforced on the server. An extra confirm button alone is not a complete defense
- Consider disabling sensitive controls until the user has interacted with the page. Make sure the controls still work with mouse, keyboard, touch and assistive technology
- Framing headers do not stop DoubleClickjacking, which uses separate top-level windows, so these server-side checks matter

### 5. **Treat Frame-Busting Scripts as a Last Resort**
- If legacy browsers must be supported, use the "best-for-now" frame-breaking approach from the cheat sheet, which hides the page by default and shows it only when it is the top window
- Do not use the simple frame-busting scripts listed as insecure, because attackers can defeat them


**Related OWASP cheat sheets:** [Clickjacking Defense](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html), [Content Security Policy](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html), [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) and [HTTP Security Response Headers](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html). See also [CWE-1021: Improper Restriction of Rendered UI Layers](https://cwe.mitre.org/data/definitions/1021.html).

## Payloads
See `clickjacking-payloads.txt` for header checks, HTML fixtures, frame-busting bypasses and prefill patterns. Replace `app.example.test` with the controlled target.

## References
- [OWASP Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html)
- [MDN: X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Frame-Options)
- [MDN: CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy/frame-ancestors)

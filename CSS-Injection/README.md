# CSS Injection

## Description
CSS injection occurs when untrusted input becomes stylesheet syntax, a declaration, selector or style attribute. Impact depends on the sink, browser, CSP and accessible DOM data; stylesheet control does not automatically execute JavaScript.

## Common Attack Vectors
- Inline style attributes and declaration values
- Stylesheet rule and selector construction
- External imports and URL-bearing properties
- Attribute-selector conditional resource loads
- Custom properties used in security-sensitive styling
- CSS sanitization and HTML style-element boundaries

## Testing Approach
Identify the exact sink first. Use a visible outline/color marker and inspect the computed style. For conditional loads, build a local page with a synthetic `data-css-lab` attribute and a controlled same-lab collector. Test only one known marker, not real passwords, tokens or hidden account data. A selector can only match attributes actually present in the DOM; it does not generally read live input properties or arbitrary application memory.

Use browser network logs to verify requests. CSP style-src and img-src, rendering conditions, blocked mixed content and unsupported CSS affect whether examples work. Imports must appear in a valid stylesheet position. An HTML breakout belongs to XSS only when the actual HTML sink permits it and execution is demonstrated.

## Remediation

### 1. **Avoid Untrusted Input in Stylesheets and Style Attributes**
- Never interpolate user-controlled input directly into `<style>` blocks, external stylesheets, or inline `style` attributes
- Map user preferences (such as themes, colors, or layouts) to predefined server-side CSS class names or design tokens rather than accepting raw CSS syntax

### 2. **Strictly Validate and Allowlist Dynamic Styling Values**
- When limited customization (such as a hex color or numeric size) is required, enforce a strict allowlist pattern (for example `^#[0-9a-fA-F]{6}$` or a bounded integer with a fixed unit) instead of blocklisting strings like `url(` or `expression(`
- Reject unexpected characters such as `;`, `{`, `}`, `(`, `)`, quotes, and backslashes that could break out of a property value

### 3. **Sanitize Rich HTML Content Safely**
- Strip `<style>` elements and `style` attributes by default when processing user-supplied HTML
- Where rich styling is necessary, use a maintained, context-aware sanitizer (such as DOMPurify with a restrictive CSS allowlist) rather than custom regular expressions

### 4. **Enforce a Strict Content Security Policy (CSP)**
- Set `style-src` without `'unsafe-inline'`, using cryptographic nonces or hashes for legitimate stylesheets
- Restrict `img-src`, `font-src`, and `connect-src` to trusted origins so injected `url()` or `@import` rules cannot exfiltrate data to attacker-controlled servers

### 5. **Keep Sensitive Data Out of DOM Attributes**
- Avoid placing secrets, CSRF tokens, or sensitive identifiers inside HTML attributes (`value`, `data-*`, `href`) on pages that may render user-influenced styles, reducing the impact of CSS attribute-selector exfiltration

### 6. **Serve Stylesheets with Strict MIME Types**
- Serve CSS assets with `Content-Type: text/css` and `X-Content-Type-Options: nosniff`, and avoid reflecting request paths or input in stylesheet or error responses to prevent Relative Path Overwrite (RPO)

**Related references:** [OWASP Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html), [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) and [CWE-79](https://cwe.mitre.org/data/definitions/79.html).

## Payloads
See `css-injection-payloads.txt` for independent stylesheet, declaration and HTML-boundary fixtures. Select the section matching the insertion context. The `.example.test` URLs require locally configured DNS and a collector under the tester's control.

## References
- [OWASP Top 10:2021 A03:2021 Injection](https://owasp.org/Top10/A03_2021-Injection/)
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
- [CSS Syntax Specification](https://www.w3.org/TR/css-syntax-3/)
- [Content Security Policy Specification](https://www.w3.org/TR/CSP3/)

# Cross-Site Scripting (XSS)

## Description
Cross-Site Scripting (XSS) attacks are a type of injection in which malicious scripts are injected into otherwise benign and trusted websites. XSS attacks occur when an attacker uses a web application to send malicious code, generally in the form of a browser side script, to a different end user.

## Types of XSS
- **Reflected XSS**: Script is reflected off the web server
- **Stored XSS**: Script is permanently stored on the target server
- **DOM-based XSS**: Vulnerability exists in client-side code

## Common Attack Vectors
- Input fields
- URL parameters
- HTTP headers
- File uploads
- Comment sections

## Testing Approach
Submit JavaScript code in various input points and observe if the code gets executed in the browser.

## Remediation

No single technique solves XSS. Combine the controls below, and make sure every place where untrusted data enters a page is covered, because a single missed place is enough.

### 1. **Use Framework Protections and Know Their Gaps**
- Use a framework or templating engine that escapes every value it renders by default, whether the value is trusted or not
- Treat the framework's escape hatches as dangerous, such as raw-HTML properties (React's `dangerouslySetInnerHTML`), Angular's `bypassSecurityTrust*` functions and Lit's `unsafeHTML`. Use them only with sanitized input
- Validate URL values in application code even where the framework blocks some URL schemes
- Keep frameworks, plug-ins and components updated

### 2. **Encode Output for the Context It Lands In**
- Untrusted data is anything your application did not create: form fields, URL parameters, HTTP headers, stored user content, uploaded file metadata and responses from other services
- **HTML body:** HTML entity encoding
- **HTML attributes:** quote the value and use attribute encoding from a framework or library, with fixed attribute names. URL, CSS, HTML and JavaScript values inside attributes need their own controls
- **URLs:** percent-encode parameter values, then attribute-encode the whole URL where it goes into an attribute
- **JavaScript:** put string data only inside a quoted string, using a maintained encoder that also protects the enclosing HTML script. Do not escape quotes by hand
- **CSS:** do not interpolate untrusted data into CSS source. Use the CSSOM (for example `element.style.setProperty()`) with a fixed property name and a value checked against an allowlist
- Use the wrong encoding for a context and you can introduce weaknesses or break the page, so use a library that matches the context

### 3. **Keep Untrusted Data out of Dangerous Contexts**
- Do not place untrusted data in inline event-handler code, callback functions, or functions that run text as code such as `eval()`, `setTimeout()` and `setInterval()`. Output encoding does not fully protect these
- Register event handlers with `addEventListener()` and pass user values as data

### 4. **Validate URLs**
- For untrusted URLs placed in `href` or `src`, canonicalize and validate them and allow only `http` and `https`. Avoid the `javascript:` scheme

### 5. **Sanitize User-Authored HTML**
- When users must supply HTML, for example from a rich-text editor, encoding would break the content, so use a maintained HTML sanitizer. OWASP recommends DOMPurify
- Do not modify sanitized content afterwards, and check that any library you pass it to does not change it
- Patch the sanitizer regularly, because browsers change and bypasses are found

### 6. **Use Safe DOM APIs on the Client**
- Prefer sinks that treat data as text: `textContent`, `insertAdjacentText()`, `createTextNode()`, `setAttribute()` with a fixed safe attribute name, and `value`
- Avoid `innerHTML` and `document.write()` with untrusted data. If HTML must be inserted, sanitize it first
- Use constants or an allowlist for element names passed to `document.createElement()`, and keep attribute names fixed
- Treat data that client-side code reads from the URL or other sources as untrusted before it reaches a sink

### 7. **Serve Data with the Right Content Type**
- Serve JSON with `Content-Type: application/json`, not `text/html`

### 8. **Add a Content Security Policy as a Second Layer**
- Use a strict CSP based on per-response nonces or hashes to block inline and unauthorized scripts. Generate nonces with a real templating engine and a fresh value for every response, not with a filter that adds them to every script tag
- Introduce a policy with `Content-Security-Policy-Report-Only` first to find breakage
- Where supported, enforce Trusted Types with `require-trusted-types-for 'script'`. Policies must still validate or sanitize their input
- CSP is easy to get wrong and browsers differ in support, so do not use it as the only defense

### 9. **Limit the Impact, Without Relying on It**
- Set restrictive cookie attributes. They reduce what a script can do but do not stop it from running
- A web application firewall can add a layer but cannot reliably stop all XSS, especially DOM-based XSS that happens entirely in the browser
- Do not rely on a filter that encodes responses globally: it cannot choose the right encoding for every context, can double-encode, and does not protect against DOM-based XSS or data from outside your application

### 10. **Validate Input as a Complement**
- Enforce expected formats and lengths on input, but do not treat validation as a replacement for output encoding, sanitization or safe DOM APIs

### 11. **Review and Test**
- Review every place where untrusted data is added to a page, including client-side code that reads from the URL, storage or messages
- Test each insertion context with harmless data in an isolated environment, and re-test after framework, sanitizer or CSP changes

**Related OWASP cheat sheets:** [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [DOM based XSS Prevention](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html), [Content Security Policy](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html) and [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html). See also [CWE-79](https://cwe.mitre.org/data/definitions/79.html).

## Payloads
See `xss-payloads.txt` for a comprehensive list of XSS payloads.

## Additional Payloads
See `context-sanitizer-payloads.txt` for HTML, attribute, JavaScript and URL contexts; sanitizer, DOM clobbering, CSP and Trusted Types inputs. Select the section matching the target input context. Match the browser insertion context and sanitizer configuration, and verify script execution in an isolated browser fixture.

See `advanced-xss-payloads.txt` for Blind XSS loaders, JSONP callback abuse, Markdown-renderer XSS, CSP bypass patterns, mutation XSS, sanitiser probes and modern execution contexts. See also `DOM-Based-Attacks/` for source-to-sink and `postMessage` cases.

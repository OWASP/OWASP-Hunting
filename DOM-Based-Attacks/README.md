# DOM-Based and Client-Side Attacks

## Description
Client-side flaws occur entirely in the browser: JavaScript reads attacker-controllable sources (`location`, `document.referrer`, `window.name`, `postMessage`, storage) and writes them to dangerous sinks (`innerHTML`, `eval`, `location`, `document.write`). This category covers DOM XSS source-to-sink patterns, `postMessage` abuse, DOM clobbering, client-side template injection (AngularJS and Vue), client-side prototype pollution gadgets, open-redirect-to-XSS sinks, tabnabbing and `window.opener` abuse. For classic HTML-context XSS strings see `XSS/`.

## Common Attack Vectors
- `location.hash`, `location.search`, `document.referrer`, `window.name` flowing into sinks
- `message` event listeners that skip `event.origin` checks or trust `event.data` structure
- HTML elements with `id` or `name` attributes that overwrite global variables or `document` properties
- AngularJS (1.x) and Vue template expressions evaluated from user input
- Client-side prototype pollution gadgets reaching script loaders or sanitiser configuration
- Links with `target="_blank"` and no `rel="noopener"`, and `window.open` references
- Sinks: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `setTimeout(string)`, `new Function`, jQuery `$()` and `.html()`, `location` assignment, `postMessage` with `*`

## Testing Approach
Find sources and sinks with browser developer tools, the DOM Invader extension or a static scan of bundled JavaScript. Place a unique marker in each source and search the live DOM and JavaScript execution traces for where it lands. Confirm execution in the actual browser; the sink and its context decide which payload works. For `postMessage`, write a listener-aware test page on a separate origin and check whether the receiver validates `event.origin` and the message shape. Never test against users other than accounts you own.

## Remediation

### 1. **Write to Safe Sinks and Avoid Dangerous Ones**
- Populate the DOM with untrusted data through sinks that treat it as text, such as `textContent`, instead of `innerHTML`, `outerHTML` and `document.write()`. This is the preferred way to fix DOM-based XSS
- Do not pass user-controlled input to code-evaluating functions such as `eval()`, `setTimeout()` or `setInterval()` with a string, or to `new Function`. Remove the use instead of trying to sanitize the input
- If HTML must be inserted, sanitize it with a maintained sanitizer such as DOMPurify or the browser Sanitizer API, and do not modify the HTML afterwards
- See the XSS category for output encoding by context

### 2. **Treat Every Client-Side Source as Untrusted**
- Values from `location` (including the hash and query string), `document.referrer`, `window.name`, `postMessage` and storage are attacker-influenced. Check them before they reach a sink, and treat them as displayable text
- Do not render untrusted input as a client-side template. Template injection is one of the ways a modern framework can be used insecurely

### 3. **Secure `postMessage` on Both Sides**
- When sending, give the exact target origin as the second argument and never `*`, so a message cannot reach an unknown origin after a redirect
- When receiving, check `event.origin` for an exact match against the full origin you expect. Partial matches, such as searching for a domain name inside the string, are insecure, and so is accepting an origin of `"null"`
- Interpret received messages only as data. Never evaluate them as code or insert them into the page with `innerHTML`

### 4. **Prevent DOM Clobbering**
- Sanitize `id` and `name` attributes in any untrusted markup before it is inserted, with DOMPurify (enable `SANITIZE_NAMED_PROPS` to protect custom variables) or the browser Sanitizer API with `id` and `name` removed
- Declare variables explicitly with `var`, `let` or `const`, and do not store global state on `window` or `document`, because named elements take precedence over those lookups
- Do not trust `document` and `window` properties before validating them. Check their type, for example with `instanceof`, before sensitive operations
- Use strict mode. Use `Object.freeze()` only as an additional control for application-owned configuration objects, not on `window` or `document`

### 5. **Reduce Prototype Pollution Gadgets**
- Use `Map` and `Set` instead of plain objects for data keyed by user-controlled names
- Where plain objects are needed, create them with `Object.create(null)` so they do not inherit from `Object.prototype`
- Freeze built-in prototypes where practical, remembering that freezing is shallow. Sealing does not prevent property values from changing

### 6. **Add a Content Security Policy and Trusted Types as Extra Layers**
- Use a Content Security Policy to restrict where scripts can load from. It mitigates only some DOM clobbering variants and cannot stop code that is already present from being abused
- Where supported, enforce Trusted Types with `require-trusted-types-for 'script'`, with policies that validate or sanitize

### 7. **Review and Test**
- Keep the sanitizer and framework patched, and re-test after updates, because browsers change and bypasses are found regularly

**Related OWASP cheat sheets:** [DOM based XSS Prevention](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html), [DOM Clobbering Prevention](https://cheatsheetseries.owasp.org/cheatsheets/DOM_Clobbering_Prevention_Cheat_Sheet.html), [HTML5 Security](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html), [Prototype Pollution Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Prototype_Pollution_Prevention_Cheat_Sheet.html), [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) and [Content Security Policy](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html). See also [CWE-79](https://cwe.mitre.org/data/definitions/79.html) and [CWE-1321: Prototype Pollution](https://cwe.mitre.org/data/definitions/1321.html).

## Payloads
See `dom-based-payloads.txt`. Each section names the source, sink or technique. Match the payload to the context.

## Local Text Rendering Check

Before testing DOM sinks, confirm the baseline: text written through a DOM text API keeps its exact content and never becomes markup. The script below renders three ordinary strings, one with an ampersand and one with accented characters, into `<p>` elements with `createTextNode`, the same DOM Level 1 call a browser uses for `textContent`. It checks that each element holds exactly the original string as a single text node and has no child elements. It uses only the Python standard library (`xml.dom.minidom`).

```python
from xml.dom.minidom import getDOMImplementation

FIXTURES = ["Order summary", "Fish & Chips", "Café crème brûlée"]  # synthetic strings

doc = getDOMImplementation().createDocument(None, "body", None)


def render(text):
    p = doc.createElement("p")
    p.appendChild(doc.createTextNode(text))  # text API: the string is never parsed as markup
    doc.documentElement.appendChild(p)
    return p


for text in FIXTURES:
    p = render(text)
    content = "".join(node.data for node in p.childNodes if node.nodeType == node.TEXT_NODE)
    assert content == text, f"text changed: {content!r} != {text!r}"
    elements = [node.tagName for node in p.childNodes if node.nodeType == node.ELEMENT_NODE]
    assert not elements, f"{text!r} produced child elements {elements}"
    print(f"{text!r:<22} text OK, child elements: 0, serialized: {p.toxml()}")
```

A passing run prints the following and exits with status 0. The ampersand is escaped only when the element is serialized; the text itself is unchanged:

```text
'Order summary'        text OK, child elements: 0, serialized: <p>Order summary</p>
'Fish & Chips'         text OK, child elements: 0, serialized: <p>Fish &amp; Chips</p>
'Café crème brûlée'    text OK, child elements: 0, serialized: <p>Café crème brûlée</p>
```

Any other result raises an `AssertionError`, for example if `render` builds markup from the string and adds a child element, or if the text is re-encoded on the way in. To run the same check in a browser, open the developer console on a local page and, for each fixture, set `p.textContent = text`, then confirm `p.textContent === text` and `p.children.length === 0`.

## References
- [OWASP DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html)
- [PortSwigger: DOM-based vulnerabilities](https://portswigger.net/web-security/dom-based)
- [MDN: Window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage)
- [OWASP Top 10:2021 A03 Injection](https://owasp.org/Top10/2021/A03_2021-Injection/)

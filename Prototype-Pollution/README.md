# Prototype Pollution

## Description
Prototype pollution is a JavaScript vulnerability that occurs when an attacker is able to inject properties into `Object.prototype` (or another object's prototype chain) via untrusted input. Because nearly every object in JavaScript inherits from `Object.prototype`, a polluted property can alter application behavior globally — enabling denial of service, property injection, authentication/authorization bypass, and in some cases remote code execution when the polluted property is later used in a dangerous sink (e.g. `eval`, `child_process`, template rendering, or `require` paths).

## Common Attack Vectors
- JSON/query bodies parsed with unsafe merge or clone utilities (`extend`, `merge`, `deepMerge`, `lodash.merge`, `jQuery.extend`)
- URL/query string parsers that decode `__proto__`, `constructor`, or `prototype` keys
- YAML/JSON parsers that honor object keys verbatim
- `Object.assign` / spread against attacker-controlled keys
- Nested object assignment handled by custom recursive setters

## Common Techniques
- `__proto__` key injection in JSON bodies
- `constructor.prototype` climbing to reach `Object.prototype`
- `prototype` key pollution in nested merge operations
- DOM/clientside pollution that propagates into `Object.prototype`
- Chained pollution that reaches a dangerous application sink

## Testing Approach
Send crafted JSON/query parameters containing `__proto__`, `constructor`, and `prototype` keys at various nesting depths. Observe whether injected properties appear on plain `{}` objects created afterward (e.g. `({}).polluted === true`). Then map which polluted property the application later consumes in a security-sensitive decision (ACL flags, admin checks, template names).

## Remediation

### 1. **Block Prototype Keys in Merge, Clone and Path-Setting Code**
- In recursive merge, deep clone, `extend` and set-by-path helpers, skip or reject the keys `__proto__`, `constructor` and `prototype` at every nesting level
- Copy only own enumerable properties of the source object, and never follow a key into an inherited object
- Keep merge, clone and query-parsing libraries up to date, since many prototype pollution fixes ship as library patches

### 2. **Validate Input Against a Schema Before Using It**
- Validate JSON bodies, query strings and YAML against a schema that allowlists the expected keys and rejects unknown ones before any merge
- Copy only the fields you need into a new object instead of merging the whole request body into application state
- Keep query-string parser options that refuse prototype keys, and avoid parsers that turn `a[__proto__][x]=1` into nested objects unless needed

### 3. **Use Maps, Sets and Null-Prototype Objects for Untrusted Keys**
- Store key-value data that comes from users in a `Map` or `Set` instead of a plain object
- When a plain object is needed, create it with `Object.create(null)` so it has no prototype to pollute. Use the `{ __proto__: null }` literal only as a last resort

### 4. **Read Security-Relevant Properties as Own Properties**
- Check flags such as `isAdmin`, permissions, template names or command options with `Object.hasOwn()` (or `Object.prototype.hasOwnProperty.call()`), so an inherited polluted value is never used
- Give options explicit defaults instead of relying on a missing property being `undefined`, and avoid passing user-influenced option objects into sinks such as `child_process`, `eval`, template engines or `require`

### 5. **Freeze Built-in Prototypes as Defense in Depth**
- Call `Object.freeze(Object.prototype)` (and other built-in prototypes the application uses) at startup, after testing that your libraries still work
- Freezing is shallow, and `Object.seal()` does not stop existing values from changing, so do not rely on sealing
- In Node.js, run with `--disable-proto=delete` to remove the `__proto__` accessor. Pollution through `constructor.prototype` is still possible, so keep the fixes above in place

### 6. **Apply the Same Rules in the Browser**
- Treat URL query strings, hash fragments, `postMessage` data and `localStorage` values as untrusted when parsing them into objects in client-side code
- Avoid client-side gadgets that read configuration from plain objects, such as script URLs, HTML templates or sanitizer options, without an own-property check

**Related OWASP cheat sheets:** [Prototype Pollution Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Prototype_Pollution_Prevention_Cheat_Sheet.html) and [Mass Assignment](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html). See also [PortSwigger: Preventing prototype pollution vulnerabilities](https://portswigger.net/web-security/prototype-pollution/preventing) and the Node.js [`--disable-proto`](https://nodejs.org/api/cli.html#--disable-protomode) option.

## References
- [OWASP Top 10:2021 A08:2021 Software and Data Integrity Failures](https://owasp.org/Top10/2021/A08_2021-Software_and_Data_Integrity_Failures/)
- [OWASP Web Security Testing Guide WSTG-INJT-15: Prototype Pollution](https://wstg.owasp.org/latest/11-Injection/15-Prototype_Pollution/)
- [CWE-1321: Improperly Controlled Modification of Object Prototype Attributes ('Prototype Pollution')](https://cwe.mitre.org/data/definitions/1321.html)
- [CWE-915: Improperly Controlled Modification of Dynamically-Determined Object Attributes](https://cwe.mitre.org/data/definitions/915.html)
- [OWASP Prototype Pollution Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Prototype_Pollution_Prevention_Cheat_Sheet.html)

## Payloads
See `prototype-pollution-payloads.txt` for a comprehensive list of prototype pollution payloads.

# Deserialization

## Description
Insecure deserialization vulnerabilities occur when untrusted data is used to abuse the logic of an application, inflict a denial of service attack, or execute arbitrary code upon deserialization. This is particularly dangerous in applications that serialize and deserialize objects.

## Common Attack Vectors
- Cookie values
- API requests (JSON, XML, YAML)
- Session data
- Cached data
- Message queues
- File uploads

## Testing Approach
Submit serialized objects with malicious payloads to test if the application deserializes untrusted data without proper validation.

## Remediation

### 1. **Do Not Deserialize Untrusted Data with Native Formats**
- Avoid native object serialization formats for data that crosses a trust boundary, including cookies, session data, cache entries, message queue messages, uploaded files and API requests
- Use a plain data format such as JSON or XML with a fixed schema, and map it onto purpose-built data transfer objects rather than rebuilding arbitrary application objects
- Parsing a plain data format is not a guarantee. Validate the parsed data afterward as you would any other untrusted input

### 2. **Never Let the Data Choose the Type**
- Do not allow the data stream to define which class is instantiated. Disable polymorphic and "auto type" features of serialization libraries, or restrict them to a short allowlist of expected types
- Do not build the type to deserialize into from a value that a user or a database field can influence
- Allowlist the expected types. A denylist of known dangerous classes is not enough as a primary defense, because any class on the classpath whose deserialization has side effects can become a new gadget

### 3. **Only Deserialize Authenticated Data**
- If the application knows in advance which messages it will process, sign or authenticate them when they are serialized, and refuse to deserialize anything without a valid signature
- Verify the signature before any deserialization takes place

### 4. **Use Language-Specific Safe Options**
- **Java:** configure serialization filters (`ObjectInputFilter`, JEP 290) with an application-specific class allowlist and limits on depth, references, array length and stream size. On Java 17 and later, use context-specific filter factories (JEP 415) when several components or libraries create their own streams. Filtering does not make deserializing arbitrary untrusted data safe, so it supplements the controls above
- **Python:** never unpickle data that could come from an untrusted source or that could have been tampered with. Use `yaml.safe_load()` instead of unsafe YAML loaders for untrusted YAML, and do not decode untrusted input with `jsonpickle`
- **.NET:** do not use `BinaryFormatter`, which Microsoft states cannot be secured. Keep `TypeNameHandling` at `None` in Json.NET, do not use `JavaScriptSerializer` with a type resolver, and prefer serializers that fix the type in advance
- **PHP:** do not call `unserialize()` on user-controlled input. Exchange data with users as JSON
- **Java object mappers and other libraries:** review each library's documented security configuration before using it on untrusted data (for example fastjson's safe mode, Kryo class registration, XStream's allowlist, and Jackson polymorphic typing)

### 5. **Limit What Can Be Set and Created**
- Mark fields that users must never control, or that must not be exposed, so they are excluded from serialization (for example Java `transient`)
- For classes that are serializable only because of their hierarchy, block deserialization of them explicitly
- Keep classes with dangerous side effects out of components that handle untrusted data, for example by keeping gadget-prone libraries out of internet-facing services

### 6. **Bound the Input**
- Limit the size of serialized input separately, because class filters are not applied to every kind of value and deserialization can also be used for denial of service
- Run the code that deserializes with only the privileges it needs

### 7. **Keep Dependencies Updated and Review Usage**
- Keep serialization libraries and frameworks patched, because many deserialization issues are fixed in newer versions or by safer defaults
- Review code for deserialization APIs (for example `readObject`, `unserialize`, `pickle.loads`, `BinaryFormatter`) and check each use for untrusted input

**Related OWASP cheat sheet:** [Deserialization](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html). Platform references: [Java serialization filtering (JEP 290)](https://openjdk.org/jeps/290), [context-specific filters (JEP 415)](https://openjdk.org/jeps/415), [Microsoft BinaryFormatter security guide](https://learn.microsoft.com/en-us/dotnet/standard/serialization/binaryformatter-security-guide), [Python pickle documentation](https://docs.python.org/3/library/pickle.html) and [CWE-502](https://cwe.mitre.org/data/definitions/502.html).

## Payloads
See `deserialization-payloads.txt` for a comprehensive list of deserialization attack payloads.

## Additional Payloads
See `additional-library-payloads.txt` for Inert detection probes and library-specific forms for Java (URLDNS, XStream, SnakeYAML, Jackson, Fastjson, Hessian, XMLDecoder), .NET (Json.NET, ViewState), PHP (phpggc, Phar), Python, Ruby and Node.js, plus format signatures. Prefer the DNS-only probes first.

## References
- [OWASP Top 10:2021 A08 Software and Data Integrity Failures](https://owasp.org/Top10/A08_2021-Software_and_Data_Integrity_Failures/)

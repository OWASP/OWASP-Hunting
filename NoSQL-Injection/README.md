# NoSQL Injection

## Description
NoSQL injection is a vulnerability where an attacker can inject or manipulate NoSQL queries to bypass authentication, extract data, or perform unauthorized operations. This affects databases like MongoDB, CouchDB, Redis, Cassandra, and others that don't use traditional SQL syntax.

## Common Attack Vectors
- Authentication bypass in login forms
- Data extraction through query manipulation
- MongoDB operator injection ($ne, $gt, $regex, etc.)
- JSON/BSON injection in APIs
- Redis command injection
- CouchDB view manipulation
- Elasticsearch query injection

## Testing Approach
Submit NoSQL operators, special characters, and query manipulation attempts in:
- Login forms (username/password fields)
- Search parameters
- API endpoints accepting JSON
- Query string parameters
- Cookie values
- HTTP headers

## Common Vulnerable Patterns
- Direct user input in `find()`, `findOne()` queries
- Unvalidated JSON parsing in authentication
- Improper input sanitization in MongoDB queries
- Exposed NoSQL query interfaces

## Remediation

### 1. **Enforce Types Before Building Queries**
- Check that each value is the type the query expects (for example a string for `username`) and reject objects or arrays, so JSON such as `{"$ne": null}` or query strings such as `password[$ne]=x` cannot become operators
- Validate request bodies against a schema that sets types and rejects unknown fields

### 2. **Never Let Input Supply Operators or Field Names**
- Reject keys that start with `$` or contain `.` in user input, or use a sanitizer such as `express-mongo-sanitize` or Mongoose's `sanitizeFilter`
- Do not use user input as a field name, collection name or sort key without mapping it from an allowlist

### 3. **Do Not Run Server-Side JavaScript With User Input**
- Avoid `$where`, `$function`, `$accumulator` and `mapReduce` with user data, and disable server-side JavaScript (`security.javascriptEnabled: false`) where the application does not need it

### 4. **Escape or Bound Regular Expressions**
- Escape user input before it becomes part of a `$regex`, anchor patterns, and limit query time so a crafted pattern cannot cause a ReDoS or match everything

### 5. **Use Safe APIs for Other Stores**
- Use parameterized client APIs for Redis, Elasticsearch, CouchDB and others instead of building command strings or query DSL from text; for Elasticsearch, put user text in a `match` or `term` value, not in `query_string` syntax or scripts

### 6. **Limit What a Query Can Reach**
- Run the application with a database user that only has the roles it needs, and turn on authentication on every database
- Compare password hashes in application code rather than matching the password inside the query

**Related references:** [OWASP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html), [OWASP WSTG: Testing for NoSQL Injection](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/05.6-Testing_for_NoSQL_Injection), [MongoDB security checklist](https://www.mongodb.com/docs/manual/administration/security-checklist/) and [Mongoose sanitizeFilter](https://mongoosejs.com/docs/api/mongoose.html#Mongoose.prototype.sanitizeFilter()).

## Payloads
See `nosql-injection-payloads.txt` for a comprehensive list of NoSQL injection payloads covering:
- MongoDB injection
- CouchDB injection
- Redis injection
- Cassandra injection
- Elasticsearch injection
- Authentication bypass techniques
- Data extraction methods

## References
- [OWASP Top 10:2021 A03:2021 Injection](https://top10.owasp.org/2021/A03_2021-Injection/)
- [OWASP Web Security Testing Guide WSTG-INJT-02: Testing for NoSQL Injection](https://wstg.owasp.org/latest/11-Injection/02-NoSQL_Injection/)
- [CWE-943: Improper Neutralization of Special Elements in Data Query Logic](https://cwe.mitre.org/data/definitions/943.html)
- [OWASP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html)

# SQL Injection

## Description
SQL injection is a web security vulnerability that allows an attacker to interfere with the queries that an application makes to its database. This can allow an attacker to view, modify, or delete data that they are not normally able to retrieve.

## Common Attack Vectors
- Login forms
- Search fields
- URL parameters
- HTTP headers
- Cookie values

## Testing Approach
Submit malicious SQL syntax in input fields and observe application behavior, error messages, and response times to identify SQL injection vulnerabilities.

## Remediation

### 1. **Use Parameterized Queries for Every Data Value**
- Write the SQL structure separately and bind every value (login fields, search terms, URL parameters, header and cookie values) through the database API instead of concatenating it into the query text
- Concatenating an untrusted value into the query before it is prepared defeats the protection
- Do the parameterization on the server. Some client-side libraries only build the query text by string concatenation before sending it
- Apply the same rule to ORM query languages such as HQL, which can suffer from the same injection problems. Use bound parameters or the framework's query-builder methods instead of building query strings

### 2. **Allowlist the Parts of a Query That Cannot Be Parameterized**
- Parameter markers stand for data values, not table names, column names or keywords such as `ASC` and `DESC`
- Keep these structural choices fixed in code where possible. When users must choose, map their selection to a small set of application-owned values and reject anything else
- Map a requested sort direction to the literal `ASC` or `DESC` instead of appending the text that was supplied

### 3. **Secure Stored Procedures and Dynamic SQL**
- Binding the arguments of a procedure call protects the call, not dynamic SQL that the procedure builds internally
- Inside procedures and functions, use static SQL with parameters, or bind data values separately in dynamic queries, instead of concatenating them
- Choose identifiers from fixed application-owned mappings. Quoting an identifier protects the SQL syntax but does not limit which tables the application can select

### 4. **Do Not Rely on Escaping or Blocklists**
- Manually escaping values is error-prone: escaping rules differ between database dialects and can change with database configuration
- Rejecting characters such as apostrophes does not make a query safe and rejects legitimate input, such as names
- Use allowlist validation of type, length and format as an extra layer. It complements parameter binding and does not replace it: keep binding every value even after it passes validation

### 5. **Apply Least Privilege to Database Accounts**
- Give each application its own database account, and separate accounts and databases for development, testing and production
- Grant only the access each account needs, such as read-only access for code that only reads, and never DBA or administrator rights
- Limit access with views where an account needs only some columns. Restrict accounts to the stored procedures they need if you use procedures for all data access
- Rarely, if ever, grant create or delete rights to application accounts
- Run the database server under a low-privilege operating system account, not root or SYSTEM, and disable database features and extended procedures that the application does not need

### 6. **Do Not Expose Database Errors**
- Return generic error messages to users, and keep SQL errors, query text and stack traces in server-side logs

### 7. **Review and Test Query Construction**
- Review application code and stored procedures to confirm that untrusted values are bound and not concatenated, and that dynamic identifiers and sort directions come from a fixed mapping
- Do not treat a prepared outer call as evidence that the SQL inside a procedure is safe
- Test for injection in every input source the application reads, including headers and cookies, with the OWASP Web Security Testing Guide's SQL injection tests

**Related OWASP cheat sheets:** [SQL Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html), [Query Parameterization](https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html), [Database Security](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html), [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) and [Error Handling](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html). See also the [OWASP Web Security Testing Guide: Testing for SQL Injection](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/07-Input_Validation_Testing/05-Testing_for_SQL_Injection/), [Microsoft: writing secure dynamic SQL](https://learn.microsoft.com/en-us/sql/connect/ado-net/sql/writing-secure-dynamic-sql?view=sql-server-ver17) and [CWE-89](https://cwe.mitre.org/data/definitions/89.html).

## Payloads
See `sql-injection-payloads.txt` for a comprehensive list of SQL injection payloads.

## Additional Payloads
See `orm-and-context-payloads.txt` for Injection in ORDER BY, LIMIT, INSERT and UPDATE contexts, engine fingerprinting, JSON and ORM/HQL contexts, headers and cookies, out-of-band exfiltration by engine and WAF evasion variants.

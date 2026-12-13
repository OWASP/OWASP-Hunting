# LDAP Injection

## Description
LDAP Injection is an attack used to exploit web applications that construct LDAP statements based on user input. When an application fails to properly sanitize user input, it's possible to modify LDAP statements through techniques similar to SQL injection.

## Common Attack Vectors
- Login forms
- Search fields
- User directory lookups
- Authentication systems

## Testing Approach
Submit LDAP metacharacters and operators in input fields to test if the application is vulnerable to LDAP injection.

## Remediation

### 1. **Escape Input for Filters and DNs Separately**
- Escape values placed in search filters with the RFC 4515 rules, which encode `*`, `(`, `)`, `\` and NUL as `\2a`, `\28`, `\29`, `\5c` and `\00`
- Escape values placed in distinguished names with the RFC 4514 rules, which cover `,`, `+`, `"`, `\`, `<`, `>`, `;`, NUL, a leading `#` or space, and a trailing space
- Use the escaping functions of a maintained LDAP library, such as `ldap3.utils.conv.escape_filter_chars` or Spring LDAP's query builder, instead of writing your own

### 2. **Build Filters With a Query Builder**
- Use a library API that builds filters from structured parts, so user input is always a value and never filter syntax
- Do not concatenate input into filter strings such as `(uid=` + input + `)`

### 3. **Validate Input Against What It Should Be**
- Validate usernames and search terms against an allowlist pattern before they reach the directory, and reject unexpected characters
- Limit search scope, size and time on the server, and do not let users choose the base DN or attributes

### 4. **Authenticate by Binding, and Reject Empty Passwords**
- Authenticate users by binding as the user's DN with the supplied password, after locating the DN with an escaped filter
- Reject empty passwords before binding: LDAP treats a simple bind with a DN and an empty password as an unauthenticated bind, which succeeds on servers that allow anonymous access (RFC 4513 section 5.1.2)

### 5. **Use a Least-Privilege Service Account**
- Give the application's bind account read access only to the attributes and subtrees it needs, and no write access unless required
- Disable anonymous binds on the directory where the application does not need them, and use LDAPS or StartTLS

**Related OWASP references:** [LDAP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LDAP_Injection_Prevention_Cheat_Sheet.html). Specifications: [RFC 4515 (search filters)](https://www.rfc-editor.org/rfc/rfc4515), [RFC 4514 (distinguished names)](https://www.rfc-editor.org/rfc/rfc4514) and [RFC 4513 section 5.1.2 (unauthenticated bind)](https://www.rfc-editor.org/rfc/rfc4513#section-5.1.2).

## Payloads
See `ldap-injection-payloads.txt` for a comprehensive list of LDAP injection payloads.

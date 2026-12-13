# API Authorization

## Description
API authorization must protect objects, individual properties and privileged functions. An authenticated client must not be able to assign protected fields, obtain another tenant's data, or invoke functions outside its role. This category complements IDOR with property-level and function-level cases.

## Common Attack Vectors
- Mass assignment and nested input binding
- Broken object property level authorization (BOPLA)
- Broken function level authorization (BFLA)
- Tenant context derived from client input
- Bulk operations with mixed ownership
- Inconsistent methods, versions and alternate routes
- Excessive protected-field exposure

## Testing Approach
Create users A and B in separate test tenants plus a separate administrator control. Establish allowed reads and reversible writes for A, then replay with B's fixture identifiers. Follow each mutation with an authenticated read to distinguish ignored fields from persisted changes. Compare response serializers for protected properties as well as writes. Field visibility must be judged against application policy, not field names alone.

Route examples require matching lab endpoints; a 404 or 200 does not establish authorization behavior. Use two-item bulk requests to check that every item is authorized and that rejection does not leave partial unauthorized effects. Use lab-only role or tenant changes and restore the fixtures after testing.

## Remediation

### 1. **Bind Only Allowlisted Fields on Writes**
- Map each request to an explicit input model (DTO) that lists the fields the caller may set, and never bind the request body directly onto a stored object
- Keep protected fields such as `role`, `tenantId`, `ownerId`, `balance` or `isVerified` out of client input models, including nested objects and arrays
- Reject unknown fields rather than silently ignoring them, so tests and clients notice the mismatch

### 2. **Authorize Each Property, Not Just the Object**
- Decide per field and per role which properties a caller may read and write, and enforce it in the serializer or response model
- Return a purpose-built response object instead of serializing the whole stored record, so new internal fields are not exposed by default
- Apply the same property rules to every representation of the object, including list, search, export and nested responses

### 3. **Enforce Function-Level Authorization on the Server**
- Check the caller's role or permission on every privileged operation, in a shared policy layer rather than in each handler
- Deny by default: routes without an explicit policy should be rejected
- Apply the same checks to every HTTP method, API version, alternate route and internal endpoint that reaches the same function

### 4. **Derive Tenant and Ownership Context From the Session**
- Take the tenant and user identity from the authenticated session or token, not from a header, query parameter or body field the client controls
- Scope every query by that tenant on the server, and check object ownership after loading it

### 5. **Authorize Every Item in Bulk Operations**
- Check authorization for each item in a batch, not only the first one or the request as a whole
- Make bulk changes atomic where possible, or return per-item results, so a rejected item never leaves partial unauthorized changes behind

### 6. **Test Authorization Rules Automatically**
- Keep a matrix of roles, tenants and operations, and run automated tests that check both allowed and denied cases for each
- Re-run those tests whenever routes, serializers or the permission model change

**Related OWASP references:** [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html), [API3:2023 Broken Object Property Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/) and [API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/).

## Payloads
See `api-authorization-payloads.txt` for JSON bodies, request lines and query/header fragments. Preserve the original request's other headers and authenticated test session.

## References
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

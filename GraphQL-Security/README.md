# GraphQL Security

## Description
GraphQL endpoints expose resolver, field and subscription boundaries that require authorization independently of schema discovery and HTTP routing. Query batching, aliases and nested relationships can exercise different authorization paths.

## Common Attack Vectors
- Root, nested and node resolver authorization
- Field-level reads and input-object mass assignment
- Aliases and JSON array batching
- Persisted-query enforcement
- Query depth and cost limits
- Subscription ownership and session invalidation
- GET versus POST transport handling

## Testing Approach
Use a small lab schema with User, Project and Document types and two owned accounts in separate tenants. Adapt field names to the actual schema; unknown-field errors are not vulnerabilities. Introspection may be intentionally enabled. Compare access to the same object through root, node and nested resolvers, including mixed authorized/unauthorized results in one query.

Keep batching to two operations and depth tests to the small examples provided. Cost tests should use configured lab limits rather than large resource-exhaustion queries. For subscriptions, verify actual messages and post-logout authorization, not just connection establishment. A persisted-query deployment may intentionally support arbitrary query registration; assess its documented mode.

## Remediation

### 1. **Authorize Every Resolver, Not Just the Entry Point**
- Check authorization for each object a resolver returns, whether it is reached through a root field, a `node`/`nodes` lookup or a nested relationship
- Apply the same tenant and ownership checks to every path that can return the same type, and drop or restrict the global `node` lookup if it bypasses them
- Enforce field-level rules for sensitive fields, and return only the authorized items when a query mixes authorized and unauthorized objects

### 2. **Restrict Mutation Inputs to Explicit Input Types**
- Define a dedicated input type for each mutation with only the fields the caller may set, and never bind input objects directly onto stored models
- Validate arguments against allowlists, specific scalars and enums, and reject invalid input without echoing validation internals
- Pass arguments to data stores through parameterized or safe APIs

### 3. **Limit Aliases and Batching**
- Count the operations and object lookups a single request performs, including repeated aliases of the same field and JSON array batches, and enforce a maximum
- Disable batching, or allow only one operation per request, for sensitive operations such as login, password reset and one-time codes
- Apply rate limits in GraphQL-aware logic as well as at the HTTP layer, because one HTTP request can carry many operations

### 4. **Enforce Depth, Cost and Time Limits**
- Set a maximum query depth and a maximum number of fields, and require pagination with an upper bound on page size for list fields
- Assign costs to fields and reject queries whose total cost exceeds the configured limit before execution
- Set timeouts for query execution and resolvers, and limit CPU and memory available to the server process

### 5. **Use Persisted Queries in Enforcing Mode Where Possible**
- For first-party clients, accept only registered persisted queries in production, and reject arbitrary query text
- If query registration is open to clients, document that mode and keep depth, cost and authorization checks in place, since registration alone is not a control

### 6. **Authorize Subscriptions for Their Whole Lifetime**
- Authenticate the subscription connection and authorize each subscription against the subscribed object's owner or tenant
- Re-check authorization for every event delivered, not only when the subscription starts
- Close subscriptions when the user logs out, the session is revoked or the user loses access to the object

### 7. **Restrict GET Requests and Require JSON for State Changes**
- Never execute mutations over GET; respond with `405 Method Not Allowed` and an `Allow: POST` header
- Require `Content-Type: application/json` for POST requests and reject form or `text/plain` bodies, so a cross-site form cannot send a query
- Use the same CSRF defenses as the rest of the application for cookie-authenticated endpoints

### 8. **Harden Production Configuration**
- Disable introspection, field suggestions and GraphiQL or other IDEs in production, or restrict them to authorized users. Treat this as reducing exposure, not as access control
- Do not return stack traces or debug details in `errors`; log them server-side and return a generic message

**Related OWASP cheat sheets:** [GraphQL](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html), [Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [Mass Assignment](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html) and [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html). Specification: [GraphQL over HTTP](https://graphql.github.io/graphql-over-http/draft/).

## Payloads
See `graphql-security-payloads.txt` for JSON HTTP bodies and subscription messages. Examples use application-specific fields and require the matching lab schema. They are independent records, not a single JSON file.

## Local Variable Validation Check

Before testing authorization or batching, confirm the baseline: variables are validated against the operation's declared types before any resolver runs. The script below uses a toy product schema and one read-only query with a required `Int!` variable. A GraphQL server library is not part of the standard library, so the script implements the variable coercion step from the GraphQL specification (CoerceVariableValues, Int input coercion) and counts resolver calls. Error messages follow the wording used by graphql-js. It uses only the Python standard library and synthetic data.

```python
import json

SCHEMA = "type Product { id: Int!  name: String! }  type Query { product(id: Int!): Product }"
QUERY = "query GetProduct($id: Int!) { product(id: $id) { id name } }"
VARIABLE_TYPES = {"id": "Int!"}  # the variable definitions of QUERY
PRODUCTS = {1: {"id": 1, "name": "Demo mug"}}  # synthetic data
resolver_calls = []


def resolve_product(product_id):
    resolver_calls.append(product_id)
    return PRODUCTS.get(product_id)


def coerce_variables(variables):
    errors = []
    for name, type_name in VARIABLE_TYPES.items():
        if name not in variables or variables[name] is None:
            errors.append(f'Variable "${name}" of required type "{type_name}" was not provided.')
            continue
        value = variables[name]  # Int: a whole number in the signed 32-bit range, not a boolean
        if isinstance(value, bool) or not isinstance(value, int) or not -2**31 <= value < 2**31:
            errors.append(f'Variable "${name}" got invalid value {json.dumps(value)}; '
                          f'Int cannot represent non-integer value: {json.dumps(value)}')
    return errors


def execute(variables):
    errors = coerce_variables(variables)
    if errors:  # validation failed: no resolver runs
        return {"errors": [{"message": message} for message in errors]}
    return {"data": {"product": resolve_product(variables["id"])}}


CASES = [("integer", {"id": 1}, "data"), ("missing", {}, "errors"),
         ("string", {"id": "1"}, "errors"), ("float", {"id": 1.5}, "errors"), ("boolean", {"id": True}, "errors")]
for label, variables, expected in CASES:
    result = execute(variables)
    assert list(result) == [expected], (label, result)
    detail = result["data"]["product"] if expected == "data" else result["errors"][0]["message"]
    print(f"{label:<8} {json.dumps(variables):<14} {expected:<7} {detail}")
assert resolver_calls == [1], f"resolver ran {len(resolver_calls)} times: {resolver_calls}"
print("resolver ran once, for the valid variable only")
```

A passing run prints the following and exits with status 0:

```text
integer  {"id": 1}      data    {'id': 1, 'name': 'Demo mug'}
missing  {}             errors  Variable "$id" of required type "Int!" was not provided.
string   {"id": "1"}    errors  Variable "$id" got invalid value "1"; Int cannot represent non-integer value: "1"
float    {"id": 1.5}    errors  Variable "$id" got invalid value 1.5; Int cannot represent non-integer value: 1.5
boolean  {"id": true}   errors  Variable "$id" got invalid value true; Int cannot represent non-integer value: true
resolver ran once, for the valid variable only
```

Any other result raises an `AssertionError`, for example if `"1"` is converted to `1` or the resolver runs before validation fails. To check your own server, send `QUERY` with the same five `variables` objects to a local instance and confirm that the invalid ones return errors without `data.product` and without reaching the resolver (a log line or breakpoint in the resolver shows this).

## References
- [OWASP GraphQL Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html)
- [GraphQL Specification](https://spec.graphql.org/)
- [GraphQL over HTTP](https://graphql.github.io/graphql-over-http/draft/)
- [OWASP WSTG-APIT-01: Testing GraphQL](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/12-API_Testing/01-Testing_GraphQL/)
- [CWE-862: Missing Authorization](https://cwe.mitre.org/data/definitions/862.html)
- [CWE-770: Allocation of Resources Without Limits or Throttling](https://cwe.mitre.org/data/definitions/770.html)

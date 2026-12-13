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

## References
- [OWASP GraphQL Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html)
- [GraphQL Specification](https://spec.graphql.org/)
- [GraphQL over HTTP](https://graphql.github.io/graphql-over-http/draft/)

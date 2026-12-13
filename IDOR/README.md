# IDOR (Insecure Direct Object References)

## Description
Insecure Direct Object References (IDOR) occur when an application provides direct access to objects based on user-supplied input. As a result, attackers can bypass authorization and access resources directly by modifying the value of a parameter used to point to an object.

## Common Attack Vectors
- URL parameters (IDs, usernames)
- API endpoints
- File references
- Database keys
- Session tokens

## Testing Approach
Manipulate object references (IDs, filenames, keys) to access unauthorized resources belonging to other users.

## Remediation

### 1. **Check Access for Every Object, on Every Request**
- After loading an object by its identifier, check that the current user may perform the requested action on it, using a central authorization function
- Apply the check to reads, updates, deletes, downloads and exports alike, and to every route and API version that reaches the object

### 2. **Scope Queries to the Current User**
- Look objects up through the user's own scope, for example `WHERE id = ? AND owner_id = ?` or `currentUser.getOrders().find(id)`, instead of a global lookup by ID
- Take the user and tenant identity from the authenticated session, never from a request parameter

### 3. **Do Not Rely on Hard-to-Guess Identifiers**
- Random identifiers such as UUIDs make enumeration harder, but they leak through URLs, logs and shared links; they do not replace an access check
- Where possible, use indirect references that map a per-user value to the real identifier on the server

### 4. **Protect File and Nested References**
- Serve files through a handler that checks access, instead of exposing storage paths or predictable file names
- Check access for nested and related objects too, such as `/users/{id}/invoices/{invoiceId}`, where the child must belong to the parent and the parent to the user

### 5. **Return Consistent Errors and Log Denials**
- Return the same response for "does not exist" and "not yours" where the existence of an object is itself sensitive
- Log access-control failures and alert on patterns such as one user requesting many sequential identifiers

### 6. **Test With Two Accounts**
- Add automated tests that request each object as its owner and as another user, and expect the second request to be denied

**Related OWASP references:** [Insecure Direct Object Reference Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html), [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) and [API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/).

## Payloads
See `idor-payloads.txt` for a comprehensive list of IDOR testing techniques and payloads.

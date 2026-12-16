# Business Logic Vulnerabilities

## Description
Business logic vulnerabilities are flaws in the design and implementation of an application that allow an attacker to elicit unintended behavior. These vulnerabilities occur when the application's legitimate processing flow can be used in a way that results in a negative consequence to the organization.

## Common Issues
- Insufficient workflow validation
- Price manipulation
- Quantity manipulation
- Race conditions
- Bypassing business rules
- Abuse of functionality
- Lack of rate limiting

## Common Attack Vectors
- Payment processing
- Discount/coupon systems
- Account creation/management
- Transaction processing
- File upload limits
- Resource allocation

## Testing Approach
Understand the application's business logic and test for ways to manipulate or bypass intended workflows and rules.

## Remediation

### 1. **Recompute Security-Relevant Values on the Server**
- If a value in the request influences price, access, ownership or state, assume the client made it up and recompute it from trusted data
- Accept only product identifiers and quantities, and calculate prices, subtotals, taxes and totals on the server. Accept a coupon code, validate it and apply the discount on the server, never a discount amount from the client
- Never take a user ID, tenant ID or role from the request body. The identity of the acting user comes from the server-side session or token

### 2. **Enforce Workflows as Server-Side State Machines**
- Store the state of every multi-step process on the server, keyed to the user or session, and validate each transition against the current state. Reject a request for a step that does not match
- Run terminal actions such as submitting an order, approving or transferring funds only when the state is exactly what the action requires
- Do not use hidden form fields or client-readable cookies as workflow state, because the client can set them to any value
- Mark one-time operations such as coupon redemption, signup bonuses and referral rewards as complete in persistent storage, and reject replays of completed steps
- Give partially completed workflows a deadline and invalidate them when it passes

### 3. **Prevent Race Conditions on Check-Then-Act Operations**
- Identify operations that check a condition and then act on it, such as checking a balance then debiting, checking that a coupon is unused then recording its use, or checking availability then booking
- Make the check and the action one atomic operation: a transaction with the right isolation level (for example `SERIALIZABLE`), an explicit row lock, or a conditional update that succeeds only if the condition still holds, checking the number of rows affected
- For external actions such as charging a card, use idempotency keys: scope them to the caller and operation, bind them to the original request parameters, reject reuse with different parameters, and authorize the request before returning a cached result
- Do not assume a race window is too small to exploit, because attackers can send many requests so that they arrive at the same moment

### 4. **Write Down and Enforce Invariants**
- For every feature that handles value, ownership or state, write the rules in plain English, for example that a user cannot approve their own request, that a transfer cannot leave an account below zero, or that a coupon is valid for one redemption per user
- For each invariant, identify exactly which code enforces it. If the answer is "the UI" or "the user won't try that", it is not enforced
- Threat model from the business process, and ask how a dishonest user could abuse each step

### 5. **Authorize in Context**
- Check not only whether a user can do an action, but whether they can do it on this object, in this state, right now, and re-check ownership on every request
- Map every sensitive operation to every entry point that can trigger it, including new API versions, internal tools and webhooks, and verify that each one enforces the same rules

### 6. **Validate Inputs for Business Meaning**
- Validate ranges, such as quantity within stock, dates in a sensible window and amounts within account and regulatory limits
- Validate combinations of fields that are valid alone but invalid together, such as a check-out before check-in, and enforce them on the server
- Treat every field in a request as an input, including hidden and disabled fields and values you sent earlier in a response

### 7. **Protect Features That Dispense Value**
- Features such as referral bonuses, promo codes, signup credits, free trials and password reset attract abuse. Design against multi-accounting, self-referral, coupon stacking, trial resets and resource exhaustion
- Apply per-feature rate limits (a global edge limit is not enough), and use identity signals beyond email, such as phone or payment method verification
- Set maximums at several layers, per action, per account and per source, and make value-giving actions harder than ordinary ones, for example with a delay or a challenge
- Keep audit trails of every credit issued, promo applied or bonus granted, with the user, target, IP address and time

### 8. **Log, Alert and Test**
- Log value, permission and money operations with the user, target, action, outcome and business context, in tamper-evident logs separate from general application logs, and alert on abuse patterns such as many signups from one device or payment instrument
- Test the rules and not only the implementation. Include concurrency tests, ordering tests that skip or repeat steps, and adversarial tests

**Related OWASP cheat sheets:** [Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html), [Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [Access Control](https://cheatsheetseries.owasp.org/cheatsheets/Access_Control_Cheat_Sheet.html), [Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html), [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) and [Abuse Case](https://cheatsheetseries.owasp.org/cheatsheets/Abuse_Case_Cheat_Sheet.html). See also [CWE-840: Business Logic Errors](https://cwe.mitre.org/data/definitions/840.html).

## Payloads
See `business-logic-payloads.txt` for a comprehensive list of business logic testing scenarios and payloads.

## Additional Payloads
See `workflow-race-payloads.txt` for idempotency, price/quote/workflow bodies and a bounded two-request local race snippet. Select the section matching the target input context. Use the documented workflow fixtures and compare the resulting order, balance or workflow state after each bounded test.

## References
- [OWASP Top 10:2021 A04:2021 Insecure Design](https://owasp.org/Top10/A04_2021-Insecure_Design/)
- [OWASP Web Security Testing Guide WSTG-BUSL-01: Test Business Logic Data Validation](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/10-Business_Logic_Testing/01-Test_Business_Logic_Data_Validation)
- [CWE-840: Business Logic Errors](https://cwe.mitre.org/data/definitions/840.html)

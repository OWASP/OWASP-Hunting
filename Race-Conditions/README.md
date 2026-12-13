# Race Conditions

## Description
A race condition occurs when the outcome of an operation depends on the timing of concurrent requests. In web applications the common form is limit overrun: a check ("has this coupon been used?") and the update that enforces it ("mark as used") are not atomic, so many parallel requests pass the check before any of them updates the state. Related flaws include time-of-check to time-of-use on files and tokens, multi-step state confusion, and partial construction of objects. See also `Business-Logic/workflow-race-payloads.txt`.

## Common Attack Vectors
- Redeeming a coupon, gift card or single-use token more than once
- Withdrawing, transferring or spending beyond a balance or limit
- Voting, liking, rating and invite acceptance beyond the intended count
- Bypassing rate limits, lockouts and MFA attempt counters
- Email-change and password-reset confirmation races (a token bound to the wrong account)
- Registration races that create duplicate accounts or claim the same username
- Race between an upload and its validation or deletion
- Session, cart and checkout state changes between price calculation and payment

## Testing Approach
Identify an operation that must happen at most once and has a visible counter or balance. Send a baseline request, then send many identical requests as simultaneously as possible and check the final state, not the individual responses. HTTP/2 single-packet delivery and HTTP/1.1 last-byte synchronisation remove network jitter. Warm up connections first and, where possible, use sessions that are cheap to create. Use test accounts, small values and reversible actions; stop once a duplicate effect is shown.

## Remediation

### 1. **Make the Check and the Update One Atomic Step**
- Enforce limits in a single conditional write, such as `UPDATE coupons SET used = true WHERE id = ? AND used = false` or `UPDATE accounts SET balance = balance - ? WHERE id = ? AND balance >= ?`, and treat zero affected rows as a failure
- Do not read a value, check it in application code, and then write it back in a separate step

### 2. **Let the Database Enforce Uniqueness**
- Add unique constraints for things that must happen once (one redemption per coupon, one account per email), and handle the constraint error instead of checking first

### 3. **Lock or Version Shared Records**
- Use row locks (`SELECT ... FOR UPDATE`) inside a transaction, or optimistic locking with a version column, for multi-step changes to the same record
- Use a serializable transaction where several rows must stay consistent together

### 4. **Make Requests Idempotent**
- Require an idempotency key on payments, transfers and other one-time actions, and store it with a unique constraint so retries and parallel copies do not repeat the action

### 5. **Keep Counters and Tokens Server-Side and Atomic**
- Use atomic increments (for example Redis `INCR` or a single SQL update) for rate limits, lockouts and MFA attempt counters
- Mark single-use tokens as consumed in the same atomic step that validates them, and bind them to the account they were issued for

### 6. **Test Concurrency Directly**
- Add tests that send many identical requests at the same time and assert the final state, not just each response

**Related references:** [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html), [PortSwigger: Race conditions](https://portswigger.net/web-security/race-conditions), [CWE-362](https://cwe.mitre.org/data/definitions/362.html) and [CWE-367](https://cwe.mitre.org/data/definitions/367.html).

## Payloads
See `race-conditions-payloads.txt` for concurrent-request commands, tool scripts and scenario fixtures. Replace endpoints and parameters with the target's.

## References
- [PortSwigger: Race conditions](https://portswigger.net/web-security/race-conditions)
- [OWASP WSTG: Testing for Race Conditions](https://owasp.org/www-project-web-security-testing-guide/)
- [CWE-362: Concurrent Execution using Shared Resource with Improper Synchronization](https://cwe.mitre.org/data/definitions/362.html)

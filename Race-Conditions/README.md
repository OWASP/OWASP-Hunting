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

## Local Idempotency Check

Before testing limit overruns, confirm the baseline: a create operation that carries an idempotency key runs once, even when the same request arrives twice at the same moment. The script below starts a demo reservation service on `127.0.0.1` that takes an `Idempotency-Key` header and keeps a synthetic reservation counter in memory. It sends two identical requests in parallel, released together by a barrier, and checks that both get the same reservation identifier and that the counter went up once. A short delay between the key lookup and the insert widens the race window, as a slow database would. It uses only the Python standard library.

```python
import http.client
import http.server
import json
import threading
import time

state = {"counter": 0, "by_key": {}}  # idempotency key -> reservation id, held only in this process
lock = threading.Lock()


class Reservations(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        key = self.headers.get("Idempotency-Key")
        if self.path != "/reservations" or not key:
            self.send_error(400)
            return
        with lock:  # the lookup and the insert happen as one step
            if key not in state["by_key"]:
                time.sleep(0.05)  # widen the race window
                state["counter"] += 1
                state["by_key"][key] = f"rsv-{state['counter']:04d}"
            reservation_id = state["by_key"][key]
        body = json.dumps({"reservation_id": reservation_id}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Reservations)
threading.Thread(target=server.serve_forever, daemon=True).start()
barrier, results = threading.Barrier(2), []


def reserve(key):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port)
    barrier.wait()  # both requests leave together
    conn.request("POST", "/reservations", body="{}", headers={"Idempotency-Key": key})
    results.append(json.loads(conn.getresponse().read())["reservation_id"])


threads = [threading.Thread(target=reserve, args=("demo-key-0001",)) for _ in range(2)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
server.shutdown()
assert len(set(results)) == 1, f"identical requests got different reservations: {results}"
assert state["counter"] == 1, f"counter went up {state['counter']} times"
print("reservation ids:", results)
print("counter:", state["counter"])
```

A passing run prints the following and exits with status 0:

```text
reservation ids: ['rsv-0001', 'rsv-0001']
counter: 1
```

Any other result raises an `AssertionError`. Remove the `with lock:` line (and dedent its block) and both requests pass the lookup before either inserts, so they get two reservations and the counter goes up twice. To check your own service, send two identical requests with the same idempotency key from a local test account, released together as above, and compare the returned identifiers and the stored count.

## References
- [PortSwigger: Race conditions](https://portswigger.net/web-security/race-conditions)
- [OWASP WSTG: Testing for Race Conditions](https://owasp.org/www-project-web-security-testing-guide/)
- [CWE-362: Concurrent Execution using Shared Resource with Improper Synchronization](https://cwe.mitre.org/data/definitions/362.html)
- [OWASP WSTG-BUSL-05: Test Number of Times a Function Can Be Used Limits](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/10-Business_Logic_Testing/05-Test_Number_of_Times_a_Function_Can_Be_Used_Limits/)

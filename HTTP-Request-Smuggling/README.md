# HTTP Request Smuggling

## Description
HTTP Request Smuggling occurs when the front-end and back-end servers disagree about where one request ends and the next begins. This vulnerability allows attackers to bypass security controls, gain unauthorized access, and poison web caches.

## Vulnerability Types
- **CL.TE** - Content-Length vs Transfer-Encoding
- **TE.CL** - Transfer-Encoding vs Content-Length
- **TE.TE** - Transfer-Encoding obfuscation
- **CL.CL** - Duplicate Content-Length headers

## Common Attack Vectors
- Front-end/Back-end server desynchronization
- Load balancer misconfigurations
- Reverse proxy issues
- CDN edge servers
- WAF bypass

## Impact
- Bypass security controls
- Web cache poisoning
- Cross-site scripting
- Request hijacking
- Credential theft
- Access other users' requests

## Testing Approach
1. Send requests with conflicting Content-Length and Transfer-Encoding headers
2. Observe timing differences and response variations
3. Test with different header obfuscation techniques
4. Verify if smuggled requests affect subsequent requests

## Common Vulnerable Configurations
- HAProxy + Apache
- Nginx + Apache
- AWS ALB + various backends
- Akamai + various backends
- Cloudflare + various backends

## Remediation

### 1. **Use HTTP/2 End to End Where Possible**
- Speak HTTP/2 (or HTTP/3) from the front end to the back end, so request boundaries come from frames instead of `Content-Length` and `Transfer-Encoding`
- Avoid downgrading HTTP/2 requests to HTTP/1.1. If a downgrade is unavoidable, validate the rewritten request: reject CR or LF in header names and values, colons in header names, and spaces in the method
- In HTTP/2, treat a request as malformed if its `content-length` does not match the total length of its DATA frames, or if it carries connection-specific headers. The only `TE` value allowed is `trailers`

### 2. **Reject Requests That Carry Both Content-Length and Transfer-Encoding**
- Reject a request that has both headers with `400 Bad Request`, or, if it must be accepted, process it by `Transfer-Encoding` alone
- Close the connection after responding to such a request, either way
- An intermediary that forwards such a message must first remove `Content-Length` and decode the `Transfer-Encoding`

### 3. **Parse Content-Length Strictly**
- Treat an invalid `Content-Length` as an unrecoverable framing error: respond `400 Bad Request` and close the connection
- Accept repeated `Content-Length` values only when every value is valid and identical, and then use that single value. Reject differing values
- A proxy that receives a response with invalid framing from a back end must close that connection, discard the response and return `502 Bad Gateway`

### 4. **Parse Transfer-Encoding Strictly**
- If `chunked` is not the final transfer coding of a request, respond `400 Bad Request` and close the connection
- Answer unknown transfer codings with `501 Not Implemented`. Treat `Transfer-Encoding` in an HTTP/1.0 message as faulty framing, even if `Content-Length` is present, and close the connection after processing it
- Reject requests with whitespace between a header name and the colon, and reject or normalize obsolete line folding (`obs-fold`), so a variant like `Transfer-Encoding : chunked` cannot be read differently by two servers

### 5. **Make the Front End and Back End Agree on Every Request**
- Normalize ambiguous requests at the front end, and have the back end reject any that are still ambiguous and close the connection
- Configure every hop (CDN, WAF, load balancer, reverse proxy, application server) to the strict parsing rules above, and keep them patched, because desync fixes usually ship as parser updates
- Re-test request boundaries in an isolated lab after changing any component in the chain

### 6. **Handle Bodies and Connections Defensively**
- Never assume a request has no body: honor `Content-Length` on every endpoint, including ones that do not expect a body, such as static files and redirects
- Close the back-end connection after a server-level error or a framing error instead of reusing it
- Disabling back-end connection reuse reduces some attacks but does not stop request tunnelling, so treat it as defense in depth only

**Related references:** [OWASP Web Security Testing Guide: Testing for HTTP Splitting and Smuggling](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/15-Testing_for_HTTP_Splitting_Smuggling) and [PortSwigger: HTTP request smuggling](https://portswigger.net/web-security/request-smuggling). Specifications: [RFC 9112 (HTTP/1.1)](https://www.rfc-editor.org/rfc/rfc9112) sections 5.1, 6.1 and 6.3, and [RFC 9113 (HTTP/2)](https://www.rfc-editor.org/rfc/rfc9113) section 8.

## Payloads
See `http-request-smuggling-payloads.txt` for a comprehensive list of HTTP Request Smuggling payloads.

## Additional Payloads
See `modern-desync-payloads.txt` for HTTP/2 header/DATA descriptors, escaped HTTP/1 bytes, CL.0/TE.0 and local pause-based socket inputs. Select the section matching the target input context. Preserve the documented byte framing and use an isolated front-end/back-end lab to verify request boundaries.

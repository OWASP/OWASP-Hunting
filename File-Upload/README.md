# File Upload Vulnerabilities

## Description
File upload vulnerabilities occur when a web application allows users to upload files without properly validating the file type, content, or destination. Attackers can exploit these vulnerabilities to upload malicious files, leading to remote code execution (RCE), arbitrary file read/write, cross-site scripting (XSS), and other attacks.

## Common Attack Vectors
- Profile picture upload
- Document upload features
- Resume/CV upload
- Image galleries
- File sharing functionality
- Import/export features
- Backup/restore functionality
- Plugin/theme upload (CMS)
- Attachment features

## Testing Approach
Test various file upload bypasses:
- Extension bypasses (double extensions, case variations, null bytes)
- Content-Type manipulation
- Magic byte manipulation
- Polyglot files (valid image + valid code)
- Archive file manipulation (zip, tar)
- Path traversal in filenames
- File overwrite attacks
- XXE via SVG/XML files

## Risk Impact
- **Remote Code Execution (RCE)** - Upload and execute web shells
- **Cross-Site Scripting (XSS)** - Upload HTML/SVG files with JavaScript
- **Path Traversal** - Overwrite critical files
- **Denial of Service** - Upload large files, zip bombs
- **Information Disclosure** - Read sensitive files
- **Defacement** - Overwrite web pages
- **Malware Distribution** - Host malicious files

## Common Vulnerable Patterns
- Blacklist-based file type validation (instead of whitelist)
- Client-side only validation
- Inadequate Content-Type checking
- Missing magic byte validation
- Predictable upload paths
- Executable permissions on upload directories
- Lack of file size limits
- No antivirus scanning

## File Extensions to Test
**Web Shells & RCE:**
- PHP: `.php`, `.php3`, `.php4`, `.php5`, `.php7`, `.phtml`, `.phar`, `.phpt`, `.pgif`, `.pht`
- ASP: `.asp`, `.aspx`, `.asa`, `.asax`, `.ascx`, `.ashx`, `.asmx`, `.cer`, `.config`
- JSP: `.jsp`, `.jspx`, `.jsw`, `.jsv`, `.jspf`
- Perl: `.pl`, `.pm`, `.cgi`, `.lib`
- Python: `.py`, `.pyc`, `.pyw`
- Ruby: `.rb`, `.rbw`
- Other: `.shtml`, `.shtm`, `.phar`, `.inc`

**Script Files:**
- `.js`, `.vbs`, `.bat`, `.cmd`, `.ps1`, `.sh`

**Server Config:**
- `.htaccess`, `.htpasswd`, `.web.config`, `.conf`

## Display-Name Baseline Fixtures
Before testing bypasses, record how the application handles ordinary filenames. Create three small UTF-8 text files with identical content (for example `Upload fixture baseline.`) so only the filename differs:

| Fixture | What it exercises |
|---|---|
| `notes.txt` | Plain ASCII name |
| `meeting notes.txt` | Embedded space |
| `résumé.txt` | Non-ASCII (UTF-8) characters |

Upload each file to a local test application configured to accept `text/plain`, then verify:
- Compare each original filename with the name shown in the application listing or returned by its API. If you check the download header, decode the `Content-Disposition` filename before comparing it with the original.
- Verify that the server assigns a distinct storage identifier to each upload and uses it as the storage key.
- Download each file through the application using its identifier and compare the SHA-256 hash of the downloaded bytes with the hash of the original file.

Any deviation from this baseline, such as a mangled `résumé.txt`, a storage path that reuses the uploaded name, or changed bytes, is context for the bypass and path traversal tests above.

## Remediation

### 1. **Allow Only Required File Types**
- Allow a short list of extensions the feature needs, and reject everything else; never rely on a denylist
- Check the extension after decoding the filename, and handle double extensions, case variations and trailing dots or spaces
- Do not trust the client's `Content-Type`; check the file's actual content (magic bytes) and, for images or documents, parse or re-encode it with a maintained library

### 2. **Generate the Stored Filename**
- Store each upload under a random, server-generated name or identifier, and keep the original name only as metadata
- Never use the uploaded name to build a path, so `../`, absolute paths and reserved names cannot pick the destination or overwrite files

### 3. **Store Uploads Where They Cannot Run**
- Keep uploads outside the web root, or on a separate storage service or domain
- Make the storage location non-executable, and do not let uploads include server configuration files such as `.htaccess` or `web.config`
- Serve files through a handler that checks authorization and sets `Content-Type` from your allowlist, `Content-Disposition: attachment` where possible, and `X-Content-Type-Options: nosniff`

### 4. **Limit Size and Processing**
- Set limits on request size, file size, number of files, and image dimensions before processing
- Check archive contents before extracting them: limit total uncompressed size and file count, and reject entries with absolute paths or `..` (zip slip and zip bombs)
- Disable external entities when parsing SVG, XML or Office documents (see the XXE category)

### 5. **Scan and Sanitize Content**
- Scan uploads with anti-malware, and use content disarm and reconstruction (CDR) for document types where it is available
- Treat HTML and SVG as active content: block them, or serve them only from a sandboxed origin

### 6. **Restrict Who Can Upload**
- Require authentication and authorization for upload features, and add CSRF protection to upload forms
- Rate-limit uploads and log the uploader, file identifier and checks applied

**Related OWASP cheat sheets:** [File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) and [XML External Entity Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html). See also [OWASP Unrestricted File Upload](https://owasp.org/www-community/vulnerabilities/Unrestricted_File_Upload).

## Payloads
See `file-upload-payloads.txt` for comprehensive payloads including:
- Extension bypass techniques
- Content-Type bypasses
- Magic byte manipulation
- Polyglot file examples
- Web shell payloads (PHP, ASP, JSP)
- XSS via file upload
- Path traversal in filenames
- XXE via SVG/XML uploads
- Archive-based attacks

## Additional Payloads
See `processing-storage-payloads.txt` for filename/MIME variants, archive generators, processing inputs and storage authorization requests. Select the section matching the target input context. Use disposable files and storage fixtures; verify processing results and access controls with the documented test accounts.

## References
- [OWASP Top 10:2021 A04:2021 Insecure Design](https://top10.owasp.org/2021/A04_2021-Insecure_Design/)
- [OWASP Web Security Testing Guide WSTG-BUSL-08: Test Upload of Unexpected File Types](https://wstg.owasp.org/latest/14-Business_Logic/08-Upload_of_Unexpected_File_Types/)
- [OWASP Web Security Testing Guide WSTG-BUSL-09: Test Upload of Malicious Files](https://wstg.owasp.org/latest/14-Business_Logic/09-Upload_of_Malicious_Files/)
- [CWE-434: Unrestricted Upload of File with Dangerous Type](https://cwe.mitre.org/data/definitions/434.html)
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

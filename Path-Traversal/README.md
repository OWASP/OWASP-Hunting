# Path Traversal

## Description
Path traversal (also known as directory traversal) is a web security vulnerability that allows an attacker to read arbitrary files on the server that is running an application. This might include application code and data, credentials for back-end systems, and sensitive operating system files.

## Common Attack Vectors
- File download functionality
- File upload functionality
- Template inclusion
- Image/document display features
- Static resource serving

## Testing Approach
Submit path traversal sequences (../, ..\.., etc.) in file parameters to attempt to access files outside the intended directory.

## Remediation

### 1. **Do Not Build Paths From User Input**
- Accept an identifier (for example a database ID) and look up the stored file path on the server, instead of taking a file name or path from the request
- Store uploads under generated names so a request never needs to name a real file

### 2. **Resolve the Path and Check It Stays in the Base Directory**
- If a name must be used, join it to a fixed base directory, resolve it to a canonical path (`realpath`, `Path.resolve()`, `getCanonicalPath()`), and reject it unless it is still inside the base directory
- Compare whole path components, not string prefixes, so `/srv/files-old` does not pass a check for `/srv/files`
- Check after all decoding, and decode only once, so `%2e%2e%2f`, double encoding and overlong UTF-8 forms are caught

### 3. **Validate the Name Itself**
- Allow only expected characters and extensions in file names, and reject absolute paths, `..`, `\`, drive letters, NUL bytes and empty names

### 4. **Handle Symlinks and Archives**
- Resolve symbolic links before the containment check, or open files with flags that refuse to follow them
- Check every archive entry the same way before extracting it (zip slip)

### 5. **Limit What the Process Can Read**
- Run the application with an account that can only read the directories it serves, and keep secrets and configuration outside them
- Use a chroot, container or read-only mount for file-serving components where possible

**Related references:** [OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal), [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) and [CWE-22](https://cwe.mitre.org/data/definitions/22.html).

## Payloads
See `path-traversal-payloads.txt` for a comprehensive list of path traversal payloads.

## Additional Payloads
See `lfi-wrapper-payloads.txt` for Local and remote file inclusion: PHP wrappers and filters, php://filter chains, `data://`, `phar://` and `zip://`, extension-append bypasses, log and session poisoning, `/proc` vectors, pearcmd and non-PHP include sinks.

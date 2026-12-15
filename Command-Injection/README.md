# Command Injection

## Description
Command injection is a cyber attack that involves executing arbitrary commands on a host operating system. This vulnerability occurs when an application passes unsafe user-supplied data to a system shell.

## Common Attack Vectors
- System administration interfaces
- File upload functionality
- Network diagnostic tools (ping, traceroute)
- Backup/restore functions
- Any feature that executes system commands

## Testing Approach
Submit command separators and system commands in input fields to test if the application executes arbitrary commands.

## Remediation

### 1. **Avoid Calling OS Commands**
- Use a library or language API for the task instead of a shell command, for example a DNS or ICMP library instead of `ping`, or an archive library instead of `tar`
- Remove features that run arbitrary commands, such as diagnostic consoles, from production builds

### 2. **Never Pass User Input Through a Shell**
- When a command is unavoidable, start the program directly with an argument list, such as `subprocess.run([...], shell=False)`, `execFile`, `ProcessBuilder` or `Runtime.exec(String[])`
- Do not use `system()`, `shell=True`, `exec` with a single command string, backticks or `sh -c` with user input
- A shell-free call stops separators such as `;`, `|`, `&&` and `$()` from starting new commands, but the arguments still need validating

### 3. **Prevent Argument Injection**
- Validate each argument against an allowlist or a strict pattern, and reject values that start with `-` unless an option is intended
- Put `--` before user-supplied values when the program supports it, so they are read as operands, not options
- Fix the executable path and working directory in code, and never let input choose the program to run

### 4. **Escape Only as a Last Resort**
- If a shell is truly required, use the platform's escaping function for each argument (for example `escapeshellarg` in PHP or `shlex.quote` in Python for POSIX shells), and still validate the input first
- Escaping is specific to each shell and platform, so prefer the shell-free approaches above

### 5. **Limit the Damage**
- Run the process with the least privileges needed, in a restricted account or sandbox, with a minimal environment
- Set timeouts and resource limits, and log the command and arguments that were run

**Related OWASP cheat sheets:** [OS Command Injection Defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html) and [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html). See also [CWE-78](https://cwe.mitre.org/data/definitions/78.html) and [CWE-88 (Argument Injection)](https://cwe.mitre.org/data/definitions/88.html).

## Payloads
See `command-injection-payloads.txt` for a comprehensive list of command injection payloads.

## Additional Payloads
See `argument-injection-payloads.txt` for Argument and option injection against fixed commands (curl, wget, tar, rsync, ssh, git, find, media and document tools), environment-variable injection, Shellshock, CGI argument injection and Windows argument quoting. Use when shell metacharacters are blocked but a value still reaches a command line.

## References
- [OWASP Top 10:2021 A03:2021 Injection](https://top10.owasp.org/2021/A03_2021-Injection/)
- [OWASP Web Security Testing Guide WSTG-INJT-06: Testing for Command Injection](https://wstg.owasp.org/latest/11-Injection/06-Command_Injection/)
- [CWE-78: Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html)
- [CWE-77: Improper Neutralization of Special Elements used in a Command](https://cwe.mitre.org/data/definitions/77.html)
- [CWE-88: Improper Neutralization of Argument Delimiters in a Command](https://cwe.mitre.org/data/definitions/88.html)
- [OWASP OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html)

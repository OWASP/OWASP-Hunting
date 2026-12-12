# Server-Side Template Injection (SSTI)

## Description
Server-Side Template Injection occurs when user input is embedded in a template in an unsafe manner, allowing attackers to inject template directives and execute arbitrary code on the server. SSTI can lead to remote code execution, information disclosure, and complete server compromise.

## Common Vulnerable Template Engines
- **Jinja2** (Python - Flask, Django)
- **Twig** (PHP)
- **Freemarker** (Java)
- **Velocity** (Java)
- **Smarty** (PHP)
- **Pug/Jade** (Node.js)
- **ERB** (Ruby on Rails)
- **Thymeleaf** (Java)

## Common Attack Vectors
- User input in template rendering
- Email templates with user-controlled content
- Error messages with dynamic content
- Markdown/Wiki renderers
- PDF generators
- Report generators

## Testing Approach
1. Inject template syntax like `{{7*7}}` or `${7*7}` in input fields
2. Observe if mathematical expressions are evaluated
3. Identify the template engine through error messages or syntax
4. Escalate to code execution using engine-specific payloads

## Detection Methods
- Submit polyglot payloads: `${{<%[%'"}}%\`
- Test mathematical operations: `{{7*7}}`, `${7*7}`
- Check for template-specific syntax errors
- Analyze response differences

## Remediation

### 1. **Never Build Templates From User Input**
- Keep templates as fixed files and pass user input only as data in the render context, for example `render_template("hello.html", name=name)` instead of `render_template_string("Hello " + name)`
- Treat user-editable templates (email templates, CMS pages) as code: restrict who may edit them, and review them

### 2. **Use a Logic-Less or Sandboxed Engine Where Users Edit Templates**
- If users must write templates, use a logic-less engine such as Mustache, or the engine's sandbox (for example Jinja2 `SandboxedEnvironment` or Twig's sandbox extension) with a strict allowlist of tags, filters and attributes
- Keep the sandbox up to date; sandbox escapes are found regularly, so combine it with the steps below

### 3. **Limit What the Template Can Reach**
- Pass only plain data objects into the render context, not request objects, configuration, ORM models or helpers that expose the runtime
- Disable dangerous features of the engine, for example set Freemarker's `new_builtin_class_resolver` to `TemplateClassResolver.ALLOWS_NOTHING_RESOLVER` (blocks `?new`), and use Velocity's `SecureUberspector`

### 4. **Keep Autoescaping On**
- Enable autoescaping for HTML output so injected text is shown, not interpreted, in the browser; autoescaping protects the output, not the template, so it does not replace step 1

### 5. **Isolate the Rendering Process**
- Render untrusted templates in a low-privilege process or container with no access to secrets, and with time and memory limits

**Related references:** [OWASP WSTG: Testing for Server-side Template Injection](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/18-Testing_for_Server-side_Template_Injection), [PortSwigger: Server-side template injection](https://portswigger.net/web-security/server-side-template-injection), [Jinja2 sandbox](https://jinja.palletsprojects.com/en/stable/sandbox/) and [CWE-1336](https://cwe.mitre.org/data/definitions/1336.html).

## Payloads
See `ssti-payloads.txt` for a comprehensive list of SSTI payloads.

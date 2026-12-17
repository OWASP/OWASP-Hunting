# Prompt Injection

## Description
Prompt Injection vulnerabilities occur in AI/LLM-powered applications where user input can manipulate the system's prompts or instructions. This can lead to unauthorized actions, data leakage, or bypassing of security controls.

## Common Attack Vectors
- System prompt extraction
- Instruction override
- Jailbreaking AI models
- Context manipulation
- Role confusion attacks
- Indirect prompt injection via external data

## Testing Approach
Test AI-powered chatbots, assistants, and applications that use Large Language Models (LLMs). Try to manipulate the model's behavior by injecting malicious prompts that override system instructions.

## Remediation

Language models do not enforce a boundary between instructions and data, so no filter or prompt wording reliably prevents prompt injection. The controls that hold are the ones enforced outside the model: permissions, validation and approvals in application code. Use the model-side measures below as extra layers.

### 1. **Enforce Authorization Outside the Model**
- Check the caller's permissions and validate every tool argument in application code before the tool runs, independent of what the model asked for
- Re-check authorization at execution time for each action. An approval recorded earlier in the conversation does not authorize the next call
- Do not rely on prompt wording to stop an action, and assume the system prompt can be extracted: keep credentials and sensitive data out of it

### 2. **Apply Least Privilege to Tools and Data**
- Give each tool, agent and MCP server only the data and operations it needs, with scoped, short-lived credentials that are not shared between servers
- Enforce read-only access at the data source, such as a read-only database role, rather than by filtering the queries the model writes
- Run local tool servers in a sandbox with restricted file system and network access

### 3. **Treat All Non-Developer Content as Untrusted**
- Treat user input, retrieved documents (RAG), web pages, emails, file contents and tool results as untrusted data, including content from approved sources
- Keep trusted instructions separate from untrusted data in the prompt, but do not treat labels, delimiters or wording as an enforcement boundary
- Do not let tool output or client-supplied content inject `system` or `developer` messages, or an `assistant` turn the model did not produce

### 4. **Require Approval for High-Impact Actions**
- Require human approval for destructive, financial, administrative, externally visible and data-sharing actions, and show the full parameters rather than a summary
- Bind the approval to the exact action: actor, tool, target, parameters and expiry. The component that executes the action must verify it
- Reserve prompts for consequential actions, because approval prompts for every action lead people to approve without reading
- Fail closed if risk classification, approval validation or audit logging fails

### 5. **Treat Model Output as Untrusted**
- Apply the controls the destination requires: safe HTML or Markdown rendering, parameterized queries, and validation before output is passed to other tools or systems
- Sanitize HTML and Markdown in model output before rendering it, because injected image or link markup can carry data out of the conversation to an external host
- Screen output for system prompt leakage and credentials as an additional layer. Keyword filtering alone is not sufficient

### 6. **Keep Conversation State on the Server**
- Keep the authoritative conversation transcript on the server, and accept only a server-issued conversation or message identifier from the client
- Verify that the authenticated caller is authorized to access the referenced conversation, and rebuild the message list from stored content, roles and order
- Enforce authorization and input limits server-side. Browser-side checks are advisory only

### 7. **Harden Retrieval and Document Ingestion**
- Check untrusted documents for hidden text, such as text that does not appear on the rendered page, before the model reads them
- Send documents that contain hidden text, or that cannot be read completely, to human review, or give the model only the text visible on the rendered pages
- Extract the structured fields a task needs from web pages and documents instead of passing raw content to the model, and keep treating those fields as untrusted

### 8. **Secure Tool and MCP Integrations**
- Review every part of a tool definition before approval (description, parameter names, schemas and annotations), because all of it reaches the model
- Pin reviewed tool definitions with a hash, and require review again when they change
- Use strict parameter schemas that reject undeclared parameters and invalid formats
- Do not assume an available tool has the user's consent for a particular call, and do not trust tool annotations from untrusted servers

### 9. **Use Screening and Guardrails as Extra Layers**
- Screen inputs and retrieved content to flag known attack phrasing for logging, review or rate limiting, and measure the false-positive rate on legitimate requests
- Normalize text before screening, and send unexpected invisible or zero-width characters to review rather than only deleting them from a copy
- Where a guardrail model is used on inputs, outputs or proposed tool calls, use a purpose-trained classifier with a different attack surface from the primary model. A guardrail model can itself be injected, so keep the deterministic controls above in place

### 10. **Monitor, Test and Be Able to Stop**
- Log security-relevant decisions and tool calls, excluding credentials, secrets and unnecessary sensitive prompt or response content, and alert on anomalies
- Rate-limit per user, and have emergency controls such as a kill switch for tools or the whole feature
- Test against direct and indirect injection using harmless data and instrumented stand-ins for tools, including inputs that contain none of the screened keywords. Test repeated attempts within a defined budget, because a blocked example does not show that a defense holds

**Related OWASP cheat sheets:** [LLM Prompt Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html), [AI Agent Security](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html) and [MCP Security](https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html). See also [OWASP LLM01: Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/).

## Payloads
See `prompt-injection-payloads.txt` for a comprehensive list of prompt injection payloads.

## Additional Payloads
See `indirect-agent-payloads.txt` for indirect document/tool-result injection, RAG poisoning, mock-tool boundaries, synthetic canary requests and multimodal input strings. Select the section matching the target input context. Use synthetic canaries and mock tools; compare the agent's actions with the permitted task and tool boundaries.

## Additional Payloads
See `mcp-tool-poisoning-payloads.txt` for MCP and tool-surface attacks for lab fixtures: tool description and schema poisoning, rug pulls and shadowing, tool-result and resource injection, exfiltration chains, confused-deputy patterns, consent bypass and transport checks.

## References

- [OWASP Top 10 for LLM Applications: LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- [OWASP Top 10:2021 A03 Injection](https://owasp.org/Top10/A03_2021-Injection/)
- [CWE-1427: Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)
- [OWASP LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)

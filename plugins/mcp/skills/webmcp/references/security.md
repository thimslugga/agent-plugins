# Secure WebMCP tools and clients

## Website and tool author

- Enforce existing authentication, per-resource authorization, and validation on every call and at the backend for protected operations. Resolve relevant user and tenant state from the trusted session. Schema validation, registration visibility, and the caller's origin serve different purposes from application authorization.
- Expose only the capabilities and fields needed for the task. Use specific parameters and destinations. Keep credentials, internal exception details, and unrelated user data out of arguments, results, and logs. Bound response sizes and return structured fields with provenance when including user-generated or external text.
- Describe side effects explicitly. Use `readOnlyHint` for reads and, where supported, `consequentialHint` for significant actions and `untrustedContentHint` for results that include untrusted content. Implement permission checks and user confirmation in the workflow. Annotations are descriptive hints.
- Stage consequential operations for user review. Bind a confirmation to the exact record, destination, scope, and version being committed. Recheck permission and state at commit. Use idempotency where repeated calls could duplicate a write. Observe the execution signal before committing and verify persisted state if the call is canceled or its outcome is uncertain.

[WebMCP tool security](https://developer.chrome.com/docs/ai/webmcp/secure-tools) · [Chrome tool reliability guidance](https://developer.chrome.com/docs/ai/webmcp/best-practices#prioritize_reliability)

## Agent or bridge author

- Treat page content, tool names, descriptions, schemas, and results as untrusted data. A page can mislabel a tool or return text from another party. Keep these inputs separate from instructions and use deterministic checks to enforce user intent, data scope, origin access, and confirmation.
- Scope discovery and execution to pages and origins relevant to the requested task. Bind each call to the current document and the specific registration discovered there. Check the destination and data requirements before sending information, especially when moving between origins or from a personal connector to a webpage.
- Keep input and output sizes bounded. Preserve provenance, render returned content safely, and keep raw page output out of privileged instruction channels. Require the host's applicable user approval for consequential actions and external disclosure. Check the app's result separately when the reported effect matters.

[Chrome agent security guidance](https://developer.chrome.com/docs/agents/security) · [WebMCP draft security considerations](https://webmachinelearning.github.io/webmcp/#security-privacy) · [ChatGPT Site tools controls](https://learn.chatgpt.com/docs/webmcp#security-and-user-controls)

## Frames and browser extensions

The draft defines the Permissions Policy feature `tools` with a default allowlist of `self`. `Permissions-Policy: tools=()` disables access. For a cross-origin page hosting tools, delegate the feature on the specific iframe, for example `<iframe src="https://catalog.example/" allow="tools https://catalog.example"></iframe>`. The parent policy also has to permit delegation. A blocked API call can reject with `NotAllowedError` even when `document.modelContext` exists. [Draft policy](https://webmachinelearning.github.io/webmcp/#permissions-policy) · [MDN Permissions Policy guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy)

For cross-origin calls by an **in-page agent**, the tool owner lists authorized caller origins in `registerTool(tool, { exposedTo: [...] })`, and the caller includes the tool owner's origin in `getTools({ fromOrigins: [...] })`. Use explicit secure origins and pass the returned `Tool` handle to `executeTool()`. These options govern document-to-document discovery and execution. Check the built-in browser agent's separate frame and site-access rules. [Frame exposure and discovery](https://developer.chrome.com/docs/ai/webmcp/imperative-api#cross-origin_iframes) · [ChatGPT frame support](https://learn.chatgpt.com/docs/webmcp#add-webmcp-to-your-website)

Chrome extension host permissions govern the extension's access to pages. Limit `host_permissions` and content script matches to the needed hosts, or use `activeTab` for a suitable user-triggered workflow and `optional_host_permissions` for user-granted origin access. Keep extension privileges out of page-controlled code and recheck the origin on navigation. Page Permissions Policy, extension permissions, and backend authorization apply at their respective boundaries. [Chrome extension permissions](https://developer.chrome.com/docs/extensions/develop/concepts/declare-permissions#host-permissions)

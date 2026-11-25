# Implement WebMCP tools

## Design the tool surface

- Name tools for an operation the user recognizes, such as `get_product_summary` or `preview_invoice`. Describe preconditions, UI changes, and durable effects. Give each tool a clear purpose and avoid overlapping tools.
- Use a JSON Schema object for `inputSchema`. Document required fields, units, formats, allowed values, and limits. Explicitly validate arguments in the handler and enforce authorization at the application or API boundary. Follow the host's supported schema keywords.
- Return a compact, JSON-serializable value that reflects the current result. An optional `outputSchema` can document fields used by later calls where the target runtime supports it. Use clear error codes and safe, actionable messages for expected failures. An exception thrown by the callback can surface as a generic `OperationError`.
- Keep the app state, visible UI, and result consistent. Report pending work as pending and provide a way to check it. For related tools that form one workflow, roll back partial registration on failure. For async registration, use `waitForToolsUntil()` only when the target runtime supports it.

[Community Group best practices](https://github.com/webmachinelearning/webmcp#best-practices) · [Chrome best practices](https://developer.chrome.com/docs/ai/webmcp/best-practices) · [Draft API](https://webmachinelearning.github.io/webmcp/#api)

## Register an imperative tool

Run this from a client-side module in a secure context such as HTTPS or `localhost`. Pass the catalog's existing public lookup function, which accepts a SKU and an options object with an execution signal. It should return the matching product or `null`. Use an `AbortController` for the registration lifetime and call `abort()` when leaving the route or unmounting the owning component.

```js
export async function registerCatalogTool(lookupPublicProduct, registrationSignal) {
  const context = document.modelContext;
  if (typeof context?.registerTool !== "function") return;

  await context.registerTool({
    name: "get_product_summary",
    description: "Look up a public catalog product by SKU and return its name.",
    inputSchema: {
      type: "object",
      properties: {
        sku: { type: "string", pattern: "^[A-Z0-9-]{1,32}$" },
      },
      required: ["sku"],
      additionalProperties: false,
    },
    annotations: { readOnlyHint: true },
    async execute(input, { signal }) {
      const { sku } = input;
      if (Object.keys(input).length !== 1 || typeof sku !== "string" ||
          !/^[A-Z0-9-]{1,32}$/.test(sku)) {
        return { ok: false, code: "INVALID_SKU", message: "Provide one valid SKU." };
      }
      const product = await lookupPublicProduct(sku, { signal });
      if (!product) return { ok: false, code: "PRODUCT_NOT_FOUND" };
      return { ok: true, sku, name: product.name };
    },
  }, { signal: registrationSignal });
}
```

Keep the registration signal and the callback's per-call signal distinct. Handle registration rejections at the integration boundary so a disabled policy, duplicate name, or invalid schema leaves the UI usable. Register tools only while their prerequisites hold and check those prerequisites again at execution time. Use the same application service as the UI for permissions, validation, and side effects. [Chrome imperative API](https://developer.chrome.com/docs/ai/webmcp/imperative-api)

## TypeScript, React, and polyfill

- Install ambient TypeScript definitions with `npm install --save-dev webmcp-types`. Add `webmcp-types` to the applicable `compilerOptions.types` list while retaining other entries, or use `/// <reference types="webmcp-types" />` in a declaration file. Types and schema inference give compile-time checks. [npm package](https://www.npmjs.com/package/webmcp-types) · [Type definitions and setup](https://github.com/webmachinelearning/webmcp-types)
- For React 18+, `npm install use-webmcp-tool` adds the Chrome-maintained `useWebMCP` hook. It ties registration to component lifetime, supports conditional registration with `enabled`, and reports `supported`, `registered`, and `error`. It normalizes handler results into content blocks. Check that output format when declaring an `outputSchema` or writing consumers. [npm package](https://www.npmjs.com/package/use-webmcp-tool) · [Hook source and usage](https://github.com/GoogleChromeLabs/use-webmcp-tool)
- For development or an in-page consumer, run `npm install @w3c/webmcp-polyfill` and import `"@w3c/webmcp-polyfill/auto"` before tool registration, or call `installWebMCP()` explicitly. It supplies `document.modelContext` in a secure context when the native object is absent, and participating frames each need to load it. Browser-integrated agents require a compatible native implementation. Check the polyfill's known limits for declarative forms, permissions policy, and native interoperability. [npm package](https://www.npmjs.com/package/@w3c/webmcp-polyfill) · [Usage](https://github.com/w3c-oss/webmcp-polyfill) · [Compatibility notes](https://github.com/w3c-oss/webmcp-polyfill/blob/main/TESTING.md)

## Test discovery and invocation

Run this on the local test page after registration. Use the specific `Tool` returned by discovery and require a unique match, since a name can be shared across frames or reused after unregistration.

```js
const context = document.modelContext;
if (typeof context?.getTools === "function" &&
    typeof context.executeTool === "function") {
  const matches = (await context.getTools()).filter(({ name, origin }) =>
    name === "get_product_summary" && origin === location.origin
  );
  if (matches.length !== 1) {
    throw new Error("Expected one catalog tool on the local test page.");
  }
  const [tool] = matches;
  const result = await context.executeTool(tool, { sku: "DEMO-01" });
  console.log(result);
}
```

The draft's in-page API returns a serialized result. Confirm the actual shape before parsing because browser bridges and React wrappers can expose their own result formats. Handle `toolchange` or rediscover when tools change. A handle from an earlier registration can fail after navigation or unregistration. [Discovery and execution](https://webmachinelearning.github.io/webmcp/#model-context-container)

Verify discovery, a valid call, invalid inputs, permission and account changes, route cleanup, and the expected result and UI state. For writes, test cancellation and repeated calls around the commit point. Test in the actual agent separately from direct calls so you can catch integration and tool-selection issues. See [Browser and agent support](support.md) for manual and agent test paths. [Chrome WebMCP demos](https://github.com/GoogleChromeLabs/webmcp-tools/tree/main/demos)

## Experimental declarative forms

The Community Group explores exposing native HTML forms as tools separately from the imperative draft. Chrome and ChatGPT document implementations of this experiment. In a supported runtime, `toolname` and `tooldescription` expose a semantic form. Named controls, their labels, and optional `toolparamdescription` describe its input. Leave `toolautosubmit` off when the user should review and submit the filled form. Chrome documents `SubmitEvent.agentInvoked` and `respondWith()` for agent-aware handling. Check these features and navigation behavior in the target version before using them, and keep ordinary form validation and submission working. [Proposal](https://github.com/webmachinelearning/webmcp/blob/main/declarative-api-explainer.md) · [Chrome implementation](https://developer.chrome.com/docs/ai/webmcp/declarative-api) · [ChatGPT site tools](https://learn.chatgpt.com/docs/webmcp)

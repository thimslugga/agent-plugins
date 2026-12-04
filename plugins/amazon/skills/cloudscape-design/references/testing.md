# Testing

Cloudscape ships test utilities in the components package. They are part of the public API, unlike class names and DOM structure. Always find components through these wrappers, never through
`.awsui_*` class names.

Docs: <https://cloudscape.design/get-started/testing/introduction/>

## Two kinds of wrappers

| Import | Returns | Use for |
| --- | --- | --- |
| `@cloudscape-design/components/test-utils/dom` | Wrappers around real DOM elements, with actions (`click()`, `setInputValue()`, `openDropdown()`, ...) | Unit tests in jsdom (Jest, Vitest + React Testing Library) |
| `@cloudscape-design/components/test-utils/selectors` | CSS selector strings via `.toSelector()` | End-to-end and integration tests (Playwright, WebdriverIO, Cypress) |

Each component has a finder: `findButton`, `findInput`, `findSelect`, `findTable`, `findModal`, `findFlashbar`, `findFormField`, and so on. Finders take an optional CSS selector to narrow the match.
`findAllButtons` returns every match.

## Unit test (React Testing Library)

```tsx
import { render } from '@testing-library/react';
import createWrapper from '@cloudscape-design/components/test-utils/dom';
import Button from '@cloudscape-design/components/button';
import Input from '@cloudscape-design/components/input';

it('submits the name', () => {
  const onSubmit = jest.fn();
  const { container } = render(<MyForm onSubmit={onSubmit} />);
  const wrapper = createWrapper(container);

  wrapper.findInput('[data-testid="name"]')!.setInputValue('web-1');
  wrapper.findButton('[data-testid="submit"]')!.click();

  expect(onSubmit).toHaveBeenCalledWith({ name: 'web-1' });
});

it('shows table rows', () => {
  const { container } = render(<InstancesTable instances={data} loading={false} />);
  const table = createWrapper(container).findTable()!;
  expect(table.findRows()).toHaveLength(data.length);
  expect(table.findBodyCell(1, 2)!.getElement()).toHaveTextContent('web-1');
});
```

- Select components with `data-testid` attributes, not class names.
- Use the non-null assertion (`!`) or an explicit `expect(...).not.toBeNull()`. Avoid optional chaining (`?.`): it hides a missing element and lets the test pass.
- Portaled content (dropdowns, modals with `expandToViewport`) renders outside `container`. Use `createWrapper()` with no argument (whole document) to find it.

## End-to-end test (Playwright)

```ts
import createWrapper from '@cloudscape-design/components/test-utils/selectors';

const wrapper = createWrapper();
await page.click(wrapper.findButton('[data-testid="submit"]').toSelector());
await expect(page.locator(wrapper.findFlashbar().findItems().toSelector())).toHaveCount(1);
```

## Jest setup

Use `@cloudscape-design/jest-preset` so Jest can transform the ES module and CSS imports. See [installation.md](installation.md#jest). Vitest handles them without a preset.

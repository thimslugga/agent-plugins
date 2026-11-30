# Components

Import path for every core component: `@cloudscape-design/components/<directory>`. The default export is the component. Its props type is exported as `<Name>Props`.

```tsx
import Select, { SelectProps } from '@cloudscape-design/components/select';
```

Docs for each component: `https://cloudscape.design/components/<directory>/`. Each page lists properties, slots, events, functions, test-utils selectors, and usage guidelines.

## API conventions

| Concept | How it works |
| --- | --- |
| **Properties** | Configure the component (`variant`, `disabled`, `items`, ...). |
| **Slots** | Props that take any JSX (`header`, `footer`, `description`, `actions`, `empty`). |
| **Default slot** | `children`. Only one per component. |
| **Events** | `on` + PascalCase name. Handlers receive a `CustomEvent`; data is in `event.detail`. Some events (for example `onFollow`) can call `event.preventDefault()`, used for client-side routing. |
| **Functions** | Exposed via `ref` (for example `inputRef.current.focus()`, `tableRef.current.scrollToTop()`). |
| **Controlled state** | Value props (`value`, `checked`, `selectedOption`, `selectedItems`, `activeTabId`, `visible`) are owned by you. Update them in the change handler. |
| **Native attributes** | `data-*` attributes go on the root element. `id` and `className` work but are deprecated. Some components accept `nativeAttributes`, which is not for styling. |
| **i18n props** | `i18nStrings`, `ariaLabels` and similar. Fill them, or use `I18nProvider`. |
| **Custom form controls** | `useFormFieldContext` from `@cloudscape-design/components/contexts/form-field` passes `FormField` label and error ids to your own input. |

```tsx
const [value, setValue] = useState('');
<Input value={value} onChange={({ detail }) => setValue(detail.value)} />;
```

## Catalog by category

The directory names below are the import paths.

### Layout and page structure

| Directory            | Purpose                                                                                                                    |
| -------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| `app-layout`         | Page shell: navigation drawer, content, tools/help panel, split panel, notifications, breadcrumbs, drawers                 |
| `app-layout-toolbar` | AppLayout variant with toolbar layout                                                                                      |
| `content-layout`     | Page header + content area, optional high-contrast header                                                                  |
| `container`          | Card-like content section with `header` and `footer` slots                                                                 |
| `header`             | Section and page headers with `variant` (`h1`, `h2`, `h3`, `awsui-h1-sticky`), `counter`, `actions`, `description`, `info` |
| `space-between`      | Even spacing between children (`size`: `xxxs` to `xxl`; `direction`: `vertical` / `horizontal`)                            |
| `column-layout`      | Equal columns, optional borders (`columns`, `variant="text-grid"`)                                                         |
| `grid`               | 12-column responsive grid (`gridDefinition`)                                                                               |
| `box`                | Typography, spacing, color and display for single elements                                                                 |
| `split-panel`        | Resizable detail panel inside AppLayout                                                                                    |
| `panel-layout`       | Side-by-side resizable panels                                                                                              |
| `drawer`             | Drawer content for AppLayout                                                                                               |
| `help-panel`         | Help content for the AppLayout tools area                                                                                  |
| `divider`            | Horizontal separator                                                                                                       |
| `expandable-section` | Collapsible section                                                                                                        |
| `tabs`               | Tabbed content                                                                                                             |

### Navigation

`top-navigation`, `side-navigation`, `breadcrumb-group`, `anchor-navigation`, `link`, `pagination`, `tabs`, `steps`, `navigable-group`.

### Actions

`button`, `button-dropdown`, `button-group`, `toggle-button`, `copy-to-clipboard`, `segmented-control`, `action-card`.

### Forms and input

| Directory                                                                  | Purpose                                                                    |
| -------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| `form`                                                                     | Form wrapper with `header`, `actions`, `errorText`                         |
| `form-field`                                                               | Label, description, constraint text, error text, info link for one control |
| `input`, `textarea`                                                        | Text entry                                                                 |
| `select`, `multiselect`, `autosuggest`                                     | Option selection                                                           |
| `checkbox`, `radio-group`, `radio-button`, `toggle`, `tiles`               | Choices                                                                    |
| `date-input`, `date-picker`, `date-range-picker`, `calendar`, `time-input` | Dates and times                                                            |
| `file-upload`, `file-input`, `file-dropzone`, `file-token-group`           | Files                                                                      |
| `attribute-editor`, `tag-editor`                                           | Key/value rows and AWS tags                                                |
| `slider`                                                                   | Numeric range                                                              |
| `code-editor`                                                              | Ace-based code editor (needs the `ace-builds` package passed in as `ace`)  |
| `prompt-input`                                                             | Gen-AI prompt input with actions                                           |
| `s3-resource-selector`                                                     | Pick S3 buckets/objects                                                    |
| `control-group`                                                            | Groups related controls                                                    |

### Collections and data display

| Directory                                   | Purpose                                                                                                     |
| ------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `table`                                     | Data table: sorting, selection, resizable/sticky columns, inline edit, expandable rows, progressive loading |
| `cards`                                     | Collection as cards                                                                                         |
| `collection-preferences`                    | Page size, visible columns, wrap lines, density, sticky columns                                             |
| `text-filter`                               | Free-text filter                                                                                            |
| `property-filter`                           | Property/operator/value filtering with tokens                                                               |
| `pagination`                                | Page navigation                                                                                             |
| `key-value-pairs`                           | Labelled values (details pages)                                                                             |
| `list`                                      | Structured list items                                                                                       |
| `item-card`                                 | Single card item                                                                                            |
| `tree-view`                                 | Hierarchical tree                                                                                           |
| `token`, `token-group`                      | Removable tokens                                                                                            |
| `badge`, `status-indicator`, `progress-bar` | Status and progress                                                                                         |
| `truncated-text`                            | Text with truncation                                                                                        |
| `text-content`                              | Styles raw HTML (lists, links, paragraphs)                                                                  |

### Charts (in `@cloudscape-design/components`)

`line-chart`, `bar-chart`, `area-chart`, `mixed-line-bar-chart`, `pie-chart`. For new chart work, check `@cloudscape-design/chart-components` (Highcharts-based) too.

### Feedback, overlays and status

`alert`, `flashbar`, `modal`, `popover`, `tooltip`, `spinner`, `skeleton`, `live-region`, `dialog`, `error-boundary`.

### Onboarding

`annotation-context`, `hotspot`, `tutorial-panel`.

### Providers and utilities

| Directory             | Purpose                                                          |
| --------------------- | ---------------------------------------------------------------- |
| `i18n`                | `I18nProvider` and message bundles (`i18n/messages/all.en`, ...) |
| `icon`                | Icons. See [icons.md](icons.md)                                  |
| `icon-provider`       | Replace built-in icons in a sub-tree                             |
| `theming`             | `applyTheme`, `generateThemeStylesheet`, `Theme` type            |
| `test-utils`          | Test wrappers. See [testing.md](testing.md)                      |
| `contexts/form-field` | `useFormFieldContext`                                            |

Newer components (for example `action-card`, `item-card`, `panel-layout`, `navigable-group`, `dialog`) may still be marked beta or lack a docs page. Check the website before you depend on one.

## Components in other packages

| Package                               | Components                                                             |
| ------------------------------------- | ---------------------------------------------------------------------- |
| `@cloudscape-design/board-components` | `board`, `board-item`, `items-palette` (dashboards with drag and drop) |
| `@cloudscape-design/chat-components`  | `chat-bubble`, `avatar`, `loading-bar`, `support-prompt-group`         |
| `@cloudscape-design/code-view`        | `code-view` plus highlight rules in `code-view/highlight/<language>`   |
| `@cloudscape-design/chart-components` | `CartesianChart`, `PieChart` (Highcharts ^12 peer)                     |

## Short examples

```tsx
import Header from '@cloudscape-design/components/header';
import SpaceBetween from '@cloudscape-design/components/space-between';
import Button from '@cloudscape-design/components/button';
import Container from '@cloudscape-design/components/container';
import KeyValuePairs from '@cloudscape-design/components/key-value-pairs';
import StatusIndicator from '@cloudscape-design/components/status-indicator';

<Container
  header={
    <Header
      variant="h2"
      description="Instance configuration"
      actions={
        <SpaceBetween direction="horizontal" size="xs">
          <Button>Edit</Button>
          <Button variant="primary">Start</Button>
        </SpaceBetween>
      }
    >
      Details
    </Header>
  }
>
  <KeyValuePairs
    columns={3}
    items={[
      { label: 'ID', value: 'i-0abc123' },
      { label: 'Status', value: <StatusIndicator type="success">Running</StatusIndicator> },
      { label: 'Region', value: 'us-east-1' },
    ]}
  />
</Container>;
```

Select (note the option object shape):

```tsx
const [selected, setSelected] = useState<SelectProps.Option | null>(null);

<Select
  selectedOption={selected}
  onChange={({ detail }) => setSelected(detail.selectedOption)}
  options={[
    { label: 'Small', value: 's' },
    { label: 'Large', value: 'l', description: '8 vCPU' },
  ]}
  placeholder="Choose a size"
/>;
```

Client-side routing with links (React Router):

```tsx
const navigate = useNavigate();

<SideNavigation
  activeHref={location.pathname}
  items={[{ type: 'link', text: 'Instances', href: '/instances' }]}
  onFollow={(event) => {
    if (!event.detail.external) {
      event.preventDefault();
      navigate(event.detail.href);
    }
  }}
/>;
```

# Usage patterns

Full, working patterns. Adjust data and routing to the app.

## Application shell

```tsx
import { useState } from 'react';
import AppLayout from '@cloudscape-design/components/app-layout';
import TopNavigation from '@cloudscape-design/components/top-navigation';
import SideNavigation from '@cloudscape-design/components/side-navigation';
import BreadcrumbGroup from '@cloudscape-design/components/breadcrumb-group';
import ContentLayout from '@cloudscape-design/components/content-layout';
import Header from '@cloudscape-design/components/header';
import HelpPanel from '@cloudscape-design/components/help-panel';
import Flashbar, { FlashbarProps } from '@cloudscape-design/components/flashbar';

export default function Shell() {
  const [navigationOpen, setNavigationOpen] = useState(true);
  const [notifications, setNotifications] = useState<FlashbarProps.MessageDefinition[]>([]);

  return (
    <>
      <div id="top-nav">
        <TopNavigation
          identity={{ href: '/', title: 'My service' }}
          utilities={[
            { type: 'button', iconName: 'notification', ariaLabel: 'Notifications' },
            {
              type: 'menu-dropdown',
              text: 'Jane Doe',
              iconName: 'user-profile',
              items: [{ id: 'signout', text: 'Sign out' }],
            },
          ]}
        />
      </div>
      <AppLayout
        headerSelector="#top-nav"
        navigationOpen={navigationOpen}
        onNavigationChange={({ detail }) => setNavigationOpen(detail.open)}
        navigation={
          <SideNavigation
            header={{ href: '/', text: 'My service' }}
            activeHref="/instances"
            items={[
              { type: 'link', text: 'Dashboard', href: '/' },
              { type: 'link', text: 'Instances', href: '/instances' },
              { type: 'divider' },
              { type: 'link', text: 'Documentation', href: 'https://example.com', external: true },
            ]}
          />
        }
        breadcrumbs={
          <BreadcrumbGroup
            items={[
              { text: 'My service', href: '/' },
              { text: 'Instances', href: '/instances' },
            ]}
          />
        }
        notifications={<Flashbar items={notifications} stackItems />}
        tools={<HelpPanel header={<h2>Instances</h2>}>Help content.</HelpPanel>}
        content={
          <ContentLayout header={<Header variant="h1">Instances</Header>}>
            {/* page content */}
          </ContentLayout>
        }
      />
    </>
  );
}
```

Notes:

- Use **one** `AppLayout` per page. Put `TopNavigation` outside it and point `headerSelector` at its wrapper so the layout offsets correctly.
- `AppLayout` handles responsive navigation and tools drawers, and sticky headers.
- Push notifications into `Flashbar` items with `dismissible: true` and an `onDismiss` that removes them from state.

## Table with collection hooks

```tsx
import { useState } from 'react';
import { useCollection } from '@cloudscape-design/collection-hooks';
import Table, { TableProps } from '@cloudscape-design/components/table';
import Header from '@cloudscape-design/components/header';
import Pagination from '@cloudscape-design/components/pagination';
import TextFilter from '@cloudscape-design/components/text-filter';
import CollectionPreferences, {
  CollectionPreferencesProps,
} from '@cloudscape-design/components/collection-preferences';
import Button from '@cloudscape-design/components/button';
import Box from '@cloudscape-design/components/box';
import SpaceBetween from '@cloudscape-design/components/space-between';
import StatusIndicator from '@cloudscape-design/components/status-indicator';

interface Instance { id: string; name: string; state: 'running' | 'stopped'; type: string }

const columnDefinitions: TableProps.ColumnDefinition<Instance>[] = [
  { id: 'id', header: 'ID', cell: (i) => i.id, sortingField: 'id', isRowHeader: true },
  { id: 'name', header: 'Name', cell: (i) => i.name, sortingField: 'name' },
  {
    id: 'state',
    header: 'State',
    cell: (i) => (
      <StatusIndicator type={i.state === 'running' ? 'success' : 'stopped'}>{i.state}</StatusIndicator>
    ),
    sortingField: 'state',
  },
  { id: 'type', header: 'Type', cell: (i) => i.type },
];

function EmptyState({ title, action }: { title: string; action?: React.ReactNode }) {
  return (
    <Box textAlign="center" color="inherit">
      <SpaceBetween size="m">
        <b>{title}</b>
        {action}
      </SpaceBetween>
    </Box>
  );
}

export function InstancesTable({ instances, loading }: { instances: Instance[]; loading: boolean }) {
  const [preferences, setPreferences] = useState<CollectionPreferencesProps.Preferences>({
    pageSize: 20,
    contentDisplay: columnDefinitions.map((c) => ({ id: c.id!, visible: true })),
  });

  const { items, actions, filteredItemsCount, collectionProps, filterProps, paginationProps } =
    useCollection(instances, {
      filtering: {
        empty: <EmptyState title="No instances" />,
        noMatch: (
          <EmptyState
            title="No matches"
            action={<Button onClick={() => actions.setFiltering('')}>Clear filter</Button>}
          />
        ),
      },
      pagination: { pageSize: preferences.pageSize },
      sorting: {},
      selection: { trackBy: 'id' },
    });

  return (
    <Table
      {...collectionProps}
      items={items}
      columnDefinitions={columnDefinitions}
      columnDisplay={preferences.contentDisplay}
      loading={loading}
      loadingText="Loading instances"
      selectionType="multi"
      trackBy="id"
      variant="full-page"
      stickyHeader
      header={
        <Header
          variant="awsui-h1-sticky"
          counter={`(${instances.length})`}
          actions={<Button variant="primary">Launch instance</Button>}
        >
          Instances
        </Header>
      }
      filter={
        <TextFilter
          {...filterProps}
          filteringPlaceholder="Find instances"
          countText={`${filteredItemsCount} matches`}
        />
      }
      pagination={<Pagination {...paginationProps} />}
      preferences={
        <CollectionPreferences
          title="Preferences"
          confirmLabel="Confirm"
          cancelLabel="Cancel"
          preferences={preferences}
          onConfirm={({ detail }) => setPreferences(detail)}
          pageSizePreference={{
            title: 'Page size',
            options: [
              { value: 10, label: '10 instances' },
              { value: 20, label: '20 instances' },
            ],
          }}
          contentDisplayPreference={{
            title: 'Column preferences',
            options: columnDefinitions.map(({ id, header }) => ({
              id: id!,
              label: String(header),
              alwaysVisible: id === 'id',
            })),
          }}
        />
      }
    />
  );
}
```

### useCollection reference

`useCollection(allItems, config)` handles **client-side** data only. For server-side data, manage filtering, sorting and paging state yourself and pass the props directly.

Config keys (pass `{}` for defaults):

- `filtering`: `filteringFunction`, `fields`, `defaultFilteringText`, `empty`, `noMatch`
- `propertyFiltering`: `filteringProperties`, `filteringFunction`, `defaultQuery`, `empty`, `noMatch`
- `sorting`: `defaultState`, `multiColumn`, `defaultSortingColumns`
- `pagination`: `pageSize`, `defaultPage`, `allowPageOutOfRange`
- `selection`: `defaultSelectedItems`, `keepSelection`, `trackBy`
- `expandableRows`: `getId`, `getParentId` (return `null` for roots), `defaultExpandedItems`, `dataGrouping`

Returns: `items`, `allPageItems`, `filteredItemsCount`, `firstIndex`, `totalItemsCount`, `actions` (`setFiltering`, `setPropertyFiltering`, `setSorting`, `setMultiSorting`, `setCurrentPage`,
`setSelectedItems`, `setExpandedItems`), and the spread props `collectionProps` (Table/Cards), `filterProps` (TextFilter), `propertyFilterProps` (PropertyFilter), `paginationProps` (Pagination).

PropertyFilter variant:

```tsx
const { items, collectionProps, propertyFilterProps } = useCollection(instances, {
  propertyFiltering: {
    filteringProperties: [
      { key: 'name', propertyLabel: 'Name', groupValuesLabel: 'Names', operators: [':', '!:', '=', '!='] },
      { key: 'state', propertyLabel: 'State', groupValuesLabel: 'States', operators: ['=', '!='] },
    ],
  },
});

<Table {...collectionProps} items={items} columnDefinitions={columnDefinitions}
  filter={<PropertyFilter {...propertyFilterProps} filteringPlaceholder="Filter instances" />} />;
```

## Form with validation

```tsx
import { useState } from 'react';
import Form from '@cloudscape-design/components/form';
import FormField from '@cloudscape-design/components/form-field';
import Input from '@cloudscape-design/components/input';
import Select, { SelectProps } from '@cloudscape-design/components/select';
import Container from '@cloudscape-design/components/container';
import Header from '@cloudscape-design/components/header';
import SpaceBetween from '@cloudscape-design/components/space-between';
import Button from '@cloudscape-design/components/button';

export function CreateForm({ onSubmit, onCancel }: { onSubmit: (v: unknown) => Promise<void>; onCancel: () => void }) {
  const [name, setName] = useState('');
  const [type, setType] = useState<SelectProps.Option | null>(null);
  const [submitted, setSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const nameError = submitted && !name ? 'Enter a name.' : '';
  const typeError = submitted && !type ? 'Choose a type.' : '';

  return (
    <form onSubmit={(e) => e.preventDefault()}>
      <Form
        errorText={error}
        actions={
          <SpaceBetween direction="horizontal" size="xs">
            <Button formAction="none" variant="link" onClick={onCancel}>Cancel</Button>
            <Button
              variant="primary"
              loading={submitting}
              onClick={async () => {
                setSubmitted(true);
                if (!name || !type) return;
                setSubmitting(true);
                try { await onSubmit({ name, type: type.value }); }
                catch (e) { setError(String(e)); }
                finally { setSubmitting(false); }
              }}
            >
              Create
            </Button>
          </SpaceBetween>
        }
      >
        <Container header={<Header variant="h2">Settings</Header>}>
          <SpaceBetween size="l">
            <FormField label="Name" constraintText="Up to 64 characters." errorText={nameError}>
              <Input value={name} onChange={({ detail }) => setName(detail.value)} />
            </FormField>
            <FormField label="Type" errorText={typeError}>
              <Select
                selectedOption={type}
                onChange={({ detail }) => setType(detail.selectedOption)}
                options={[{ label: 't3.micro', value: 't3.micro' }, { label: 'm5.large', value: 'm5.large' }]}
              />
            </FormField>
          </SpaceBetween>
        </Container>
      </Form>
    </form>
  );
}
```

- Wrap `Form` in a native `<form>` with `preventDefault` so Enter submits; set `formAction="none"` on non-submit buttons.
- Show field errors after the first submit attempt, not while the user types.
- For multi-step creation, use `Wizard`.

## Modal confirmation

```tsx
<Modal
  visible={visible}
  onDismiss={() => setVisible(false)}
  header="Delete instance"
  footer={
    <Box float="right">
      <SpaceBetween direction="horizontal" size="xs">
        <Button variant="link" onClick={() => setVisible(false)}>Cancel</Button>
        <Button variant="primary" onClick={confirmDelete}>Delete</Button>
      </SpaceBetween>
    </Box>
  }
>
  Delete <b>{instance.name}</b> permanently? This action cannot be undone.
</Modal>
```

## Internationalization

Many components need strings for screen readers and controls (`i18nStrings`, `ariaLabels`). Instead of passing them everywhere, wrap the app once:

```tsx
import { I18nProvider } from '@cloudscape-design/components/i18n';
import messages from '@cloudscape-design/components/i18n/messages/all.en';

<I18nProvider locale="en" messages={[messages]}>
  <App />
</I18nProvider>;
```

Message bundles exist per locale (`all.en`, `all.en-GB`, `all.de`, `all.ja`, ...). Import only the locales you ship. Props you pass explicitly still override provider strings.

## Dashboards, chat and code (other packages)

```tsx
import Board from '@cloudscape-design/board-components/board';
import BoardItem from '@cloudscape-design/board-components/board-item';
import ChatBubble from '@cloudscape-design/chat-components/chat-bubble';
import Avatar from '@cloudscape-design/chat-components/avatar';
import CodeView from '@cloudscape-design/code-view/code-view';
import typescriptHighlight from '@cloudscape-design/code-view/highlight/typescript';

<CodeView content={'const a = 1;'} highlight={typescriptHighlight} lineNumbers />;
```

`Board` and `BoardItem` need many `i18nStrings`. Copy them from the component's docs page.

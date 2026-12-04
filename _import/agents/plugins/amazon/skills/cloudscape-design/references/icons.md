# Icons

Cloudscape ships a fixed set of 16×16 outline SVG icons. You use them through the `Icon` component, or through the `iconName` prop of components such as `Button`, `ButtonDropdown`, `Link`, `Input` and
`SideNavigation`.

Gallery: <https://cloudscape.design/foundation/visual-foundation/iconography/>
Component API: <https://cloudscape.design/components/icon/>

## Icon component

```tsx
import Icon from '@cloudscape-design/components/icon';

<Icon name="settings" />
<Icon name="status-positive" variant="success" ariaLabel="Healthy" />
<Box variant="h2"><Icon name="gen-ai" size="inherit" /> Assistant</Box>
```

| Prop        | Values                                                                                                                                               |
| ----------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`      | A built-in icon name (list below)                                                                                                                    |
| `size`      | `x-small`, `small`, `normal` (default), `medium`, `big`, `large`, `inherit` (size from the parent line height; put the icon inside the text element) |
| `variant`   | `normal` (inherits current color), `subtle`, `disabled`, `error`, `success`, `warning`, `info`, `link`, `inverted`                                   |
| `ariaLabel` | Alternative text. Provide it when the icon carries meaning without visible text. (`alt` is deprecated.)                                              |
| `svg`       | Custom SVG node. Takes precedence over `url`                                                                                                         |
| `url`       | Custom non-SVG icon URL                                                                                                                              |

Icons in other components:

```tsx
<Button iconName="refresh" ariaLabel="Refresh" />          // icon-only button needs ariaLabel
<Button iconName="external" iconAlign="right" href="https://aws.amazon.com" target="_blank">Docs</Button>
<Button iconSvg={<MySvg />}>Custom</Button>                 // custom icon on a button
<Input type="search" />                                      // built-in search icon
```

## Custom SVG icons

Use the `svg` slot when the icon you need does not exist and it should inherit color and stroke from the component:

```tsx
<Icon
  svg={
    <svg viewBox="0 0 16 16" focusable="false" xmlns="http://www.w3.org/2000/svg">
      <path d="M2 8h12M8 2v12" />
    </svg>
  }
/>
```

Requirements:

- The `svg` element has `viewBox="0 0 16 16"` and `focusable="false"`.
- When `svg` is the root of the slot, Cloudscape sets `stroke="currentColor"`, `fill="none"`, the stroke width and the size. Draw with strokes, not fills.
- To stop that automatic styling, wrap the `svg` in a `span` (and do not use `size="inherit"`).
- Remove `defs`, classes and extra elements exported by design tools.
- The icon gets `aria-hidden="true"`; give the surrounding control an accessible name.

## IconProvider

`IconProvider` replaces built-in icons for every Cloudscape component in its sub-tree:

```tsx
import IconProvider from '@cloudscape-design/components/icon-provider';

<IconProvider icons={{ 'add-plus': <MyPlusSvg />, close: <Icon name="arrow-left" /> }}>
  <App />
</IconProvider>
```

- `icons={null}` resets to the default set inside a nested provider. A single key set to `null` resets that icon.
- `componentIcons` replaces stateful icons: `table.expandToggle`, `table.sortingIndicator`, `'tree-view'.expandToggle`, `'expandable-section'.expandToggle`. Each is a function of state (`{ expanded }`
  or `{ sortingState }`).
- Do not map an icon to itself (`{ close: <Icon name="close" /> }`) or swap two icons. That causes an infinite loop.
- This is a newer API. Confirm it exists in your installed version.

## Built-in icon names

Use these exact strings.

**Arrows and carets:** `angle-down`, `angle-left`, `angle-left-double`, `angle-right`, `angle-right-double`, `angle-up`, `arrow-down`, `arrow-left`, `arrow-right`, `arrow-up`, `caret-down`,
`caret-down-filled`, `caret-left-filled`, `caret-right-filled`, `caret-up`, `caret-up-filled`, `treeview-collapse`, `treeview-expand`

**Actions:** `add-plus`, `subtract-minus`, `close`, `check`, `copy`, `download`, `upload`, `upload-download`, `edit`, `remove`, `refresh`, `redo`, `undo`, `search`, `filter`, `share`, `send`,
`insert-row`, `drag-indicator`, `resize-area`, `ellipsis`, `menu`, `settings`, `sliders`, `expand`, `shrink`, `full-screen`, `exit-full-screen`, `zoom-in`, `zoom-out`, `zoom-to-fit`, `convert-code`,
`delete-marker`

**Status:** `status-positive`, `status-negative`, `status-warning`, `status-info`, `status-pending`, `status-in-progress`, `status-stopped`, `status-not-started`, `stop-circle`

**Links and navigation:** `external`, `internal-link`, `anchor-link`, `globe`, `map`, `location-pin`, `side-bar`, `sign-out`, `history`

**Files and folders:** `file`, `file-open`, `folder`, `folder-open`, `script`

**Views and layout:** `grid-view`, `list-view`, `view-full`, `view-horizontal`, `view-vertical`, `view-vertical-start`, `multiscreen`, `mini-player`, `light-dark`, `bar-chart`

**Communication and people:** `envelope`, `call`, `contact`, `at-symbol`, `announcement`, `notification`, `support`, `ticket`, `transcript`, `user-profile`, `user-profile-active`, `group`,
`group-active`

**Security:** `key`, `lock-private`, `unlocked`, `security`

**Feedback and rating:** `thumbs-up`, `thumbs-up-filled`, `thumbs-down`, `thumbs-down-filled`, `star`, `star-filled`, `star-half`, `heart`, `heart-filled`, `face-happy`, `face-happy-filled`,
`face-neutral`, `face-neutral-filled`, `face-sad`, `face-sad-filled`, `flag`

**Generative AI:** `gen-ai`, `gen-ai-token`, `edit-gen-ai`, `search-gen-ai`, `suggestions`, `suggestions-gen-ai`

**Media:** `play`, `pause`, `backward-10-seconds`, `forward-10-seconds`, `audio-full`, `audio-half`, `audio-off`, `microphone`, `microphone-off`, `video-on`, `video-off`, `video-unavailable`,
`video-camera-on`, `video-camera-off`, `video-camera-unavailable`, `closed-caption`, `closed-caption-unavailable`

**Other:** `bug`, `calendar`, `command-prompt`, `dot`, `eye`, `keyboard`, `slash`, `slash-divider`

This list comes from `src/icon/icons/` in the components repository. New icons are added over time. The TypeScript type `IconProps.Name` is the source of truth for your installed version.

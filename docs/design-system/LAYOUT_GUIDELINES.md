# Layout Guidelines

Written for: the Pulse team. [V] = verified in source. [I] = inferred. Where a value is set by the workspace manifest, the default is given with its source.

## Application shell [V]

`components/layout/WorkspaceAppShell.tsx` builds the shell from three layout variants:

1. **Rail + sidebar** (`rail-sidebar`): a 64–224px icon rail on the far left, then a module sidebar, then the content.
2. **Single sidebar** (`single-sidebar`): one sidebar, no rail, no border on the sidebar.
3. **Top navigation** (`top-nav`): a horizontal nav bar (`bg-sidebar`, 1px bottom border, `px-4 py-2`, `gap-1`, horizontal scroll on overflow), shown only at `md` and up.
4. **Minimal** (`minimal`): no rail and no sidebar. [V] (`WorkspaceAppShell.tsx:69`, `useResolvedNav.ts:32` sets the default `rail-sidebar`)

Common structure:

```
[ GlobalRail | ModuleSidebar ] [ top bar ]
                               [ main content, scrolls ]
```

- The shell is a flex row with `h-full`. The content column is `flex min-w-0 flex-1 flex-col overflow-hidden bg-background`.
- The main content is `flex-1 overflow-y-auto`, so only the content scrolls, not the page.
- Below `md` (768px), the side menus are hidden and a menu button in `MobileNav` opens them in a sheet.

## Global rail [V] (`GlobalRail.tsx`)

| Property | Value | Source |
|---|---|---|
| Expanded width | 224px (14rem) | `defaults.ts:308`; CSS fallback `--rail-w: 14rem` [V] |
| Collapsed width | 64px (4rem) | `defaults.ts:309`; CSS fallback `--rail-w-collapsed: 4rem` [V] |
| Transition | width, 200ms | `transition-[width] duration-200` [V] |
| Border | 1px right, `--sidebar-border` | [V] |
| Background | `--sidebar` | [V] |
| Item | full width, 14px text, weight 500, radius 2px (`rounded-sm`) | [V] |
| Item icon | 16px expanded, 20px collapsed | [V] |
| Collapsed label | 10px, centred, two lines max | [V] (see TYPOGRAPHY.md note) |
| Active item | `bg-sidebar-primary`, `--sidebar-primary-foreground` text | [V] |
| Hover | `bg-sidebar-accent` | [V] |
| Disabled item | `text-sidebar-foreground/40`, `cursor-not-allowed` | [V] |

## Module sidebar [V] (`ModuleSidebar.tsx`)

| Property | Value | Source |
|---|---|---|
| Expanded width | 240px (15rem) fallback; the manifest default is 224px, 240px, or 260px depending on the module | `ModuleSidebar.tsx:90`; `defaults.ts` |
| Collapsed width | 72px (4.5rem) | `ModuleSidebar.tsx:91`; `tokenEngine.ts:205` [V] |
| Container | `rounded-[var(--radius-lg,0.75rem)] border border-border/50 bg-card shadow-sm` for the floating card; the rail-attached variant uses `bg-sidebar` | [V] |
| Module header | 36px square icon tile, `bg-sidebar-primary`, name at 14px weight 600 | [V] |
| Organisation header | 36px square tile, org name at 14px weight 600, a 11px subtitle, a chevron at 16px | [V] |
| Section divider | 1px `border-border/60`, `py-3` | [V] |

### Sidebar navigation grouping [V] (`SidebarGroup.tsx`, `SidebarItem.tsx`)

- Each group is a `<section>` with an `aria-label`. Its header is a button: 11px, uppercase, weight 600, `tracking-wider`, muted text, with a chevron that rotates when collapsed. Groups can be collapsed, and the state is kept.
- Group body: `space-y-0.5` (2px) between items, `px-2` side padding.
- Item: `flex w-full items-center rounded-lg`, 14px text, weight 500.
  - Expanded: `gap-3` (12px), `px-3 py-2` (12px, 8px), icon 16px.
  - Collapsed: centred, `px-2 py-2.5`, tooltip on the right shows the label.
- Count chip (optional): `ml-auto rounded-full px-2 py-0.5 text-xs tabular-nums`, muted.

### Active navigation style [V]

Two variants, chosen per module:

| Style | Active | Inactive |
|---|---|---|
| `accent` (default) | `bg-accent text-accent-foreground` (light blue tint in light mode) | `text-muted-foreground`, hover `bg-accent` |
| `primary` | `bg-sidebar-primary text-sidebar-primary-foreground` plus `shadow-xs` | `text-muted-foreground`, hover `bg-sidebar-accent/60` |

Important: the `accent` style is used by the module sidebar, and the `GlobalRail` uses `bg-sidebar-primary` for active. Those two are different on the same screen. Decide one for Pulse.

## Top bar and page header [V]

- The page header component is `components/shared/page/PageHeader.tsx`.
  - Left: optional icon tile (`IconTile`, `sm` size, hidden under `sm`), then the title (`h1`, 16px, weight 600, `truncate`), then an optional count in muted text.
  - Right: an action area, `flex-wrap gap-2`.
  - The description is visually hidden (`sr-only`) and used for screen readers only.
- **Page header height (`PageHeader`)**: `min-h-11` = **44px** minimum, `mb-4` = **16px** below it, `flex-wrap items-center justify-between gap-x-4 gap-y-2`. [V source] Browser-measured: 44px tall at 1232px width, 16px bottom margin, `h1` 16px / weight 600. [B]
- The title block and the actions are separate flex children. Actions are `flex max-w-full flex-wrap gap-2`. A `moreActions` overflow button is a 44px `outline` icon button labelled "More actions". [V source; B browser for the rendered 44px height]
- **There is no fixed global top bar** in the `rail-sidebar` or `single-sidebar` variants. The page header is the top of each page. [V source] The `top-nav` variant adds a bar: `px-4 py-2`, 1px bottom border, `bg-sidebar`. Its link height was not measured (it needs an authenticated shell). [I]
- The breadcrumb (`components/layout/Breadcrumbs.tsx`):
  - 14px, muted, `gap-1`. Home icon 16px, hidden below `sm`.
  - Current crumb: weight 600, `--foreground`.
  - Crumbs truncate. The trail is `overflow-hidden whitespace-nowrap`.
  - Hover on a crumb: text becomes `--foreground`.

## Content area spacing [V]

| Property | Mobile (<768px) | Desktop (≥768px) | Source |
|---|---|---|---|
| Main padding | `var(--ui-pad-x)`, 16px default | 24px (`md:p-6`) | `WorkspaceAppShell.tsx:141` |
| Main font size | `var(--ui-font-size)`, 14px default | same | [V] |
| Section spacing | `space-y-4` (16px) between blocks | same | [V] (`DataTable.tsx:210`) |
| Card gap | 16px (`gap-4`) | same | [V] (`card.tsx`) |

The density setting changes the horizontal padding: compact 8px, comfortable 12–16px, spacious 16px. The engine also changes the row height. See THEME_IMPLEMENTATION.md.

## Grid layouts [V]

### Page block grid (workspace pages)

- The workspace page is a container: `.workspace-page-surface { container: workspace-page / inline-size; }`.
- Blocks are placed on a 12-column grid. Each block has `grid-column: span var(--block-span-*)`, with separate spans for mobile, tablet, and desktop.
- Container breakpoints (not viewport):
  - **≥640px**: `--block-span-tablet` applies
  - **≥1024px**: `--block-span-desktop` applies
- Source: `index.css:273-281`.

This is the main grid mechanism. Use container queries for component-level responsiveness.

### Form and list grids

- Filters: `flex flex-col gap-4 sm:flex-row` [V] (`DataTable.tsx:213`). Stacks on phones.
- Card rows: `flex-wrap gap-2` [V].

## Responsive breakpoints [V]

Tailwind defaults are used. The breakpoints that matter in the shell:

| Name | Min width | Used for |
|---|---|---|
| `sm` | 640px | Dialog becomes `max-w-lg`; sheet becomes `sm:max-w-sm`; breadcrumb home icon appears; filter row becomes horizontal |
| `md` | 768px | Desktop sidebar and rail appear; main padding becomes 24px; top nav appears; mobile nav hides |
| `lg` | 1024px | Workspace grid's desktop span applies (container query, not viewport) |

There is no custom breakpoint token. [V] Pulse can keep the Tailwind defaults.

## Mobile navigation [V] (`MobileNav.tsx`)

- A menu button, `shrink-0 md:hidden`, opens a sheet.
- Sheet width: `min(22rem, 90vw)`, so 352px on most phones. Scrolls vertically (`overflow-y-auto`).
- Contents: the same sidebar, forced to full width (`[--rail-w:100%] [--sidebar-w:100%]`), with a 40px top padding (`pt-10`) to clear the sheet's close button.
- The sidebar's own borders are removed inside the sheet.

## Responsive behaviour summary

| Width | Rail | Sidebar | Top nav | Main padding | Menus |
|---|---|---|---|---|---|
| <640px | hidden | hidden | hidden | 16px | Sheet via menu button |
| 640–767px | hidden | hidden | hidden | 16px | Sheet via menu button |
| ≥768px | visible | visible | visible (`top-nav` variant only) | 24px | Inline |

[I] The table cells fall back to `overflow-x-auto`, so wide tables scroll. Mobile card rows replace the table in the data grid. [V] (`UniversalDataGrid.tsx:927`)

## Pulse recommendations [R]

- Keep the rail + sidebar pattern for multi-module apps. Keep the single sidebar for simple apps.
- Use one active-nav style. The `accent` style is quieter; the `primary` style is louder. Pick `accent` for a compact look.
- Keep the 12-column container grid for dashboards, so blocks respond to their own width.
- Set the sidebar width to 240px and collapsed width to 64px. Keep the rail at 64px collapsed as well, so the two align.

# Typography

Written for: the Pulse team. [V] = verified in source. [I] = inferred from library defaults or the code, not checked on a rendered page.

## Font families [V]

| Role | Stack | Source |
|---|---|---|
| Sans (all UI) | `"Inter", ui-sans-serif, system-ui, sans-serif, "Apple Color Emoji", "Segoe UI Emoji", "Segoe UI Symbol", "Noto Color Emoji"` | `index.css:8-10` |
| Mono | `"IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace` | `index.css:11-13` |

Loaded from Google Fonts in `apps/web/index.html`:
- Inter weights 400, 500, 600, 700
- IBM Plex Mono weights 400, 500, 600
- `display=swap`

[R] For Pulse, self-host the same two families and weights.

The workspace token engine can override the family per tenant with `system`, `inter`, or `mono`. [V] (`tokenEngine.ts:19-23`) That option exists only in the workspace manifest path, not the default.

## Type scale

The source states the scale in one comment: "Five type sizes: xs 12 · sm 14 · base 16 · xl 20 · display 24 (big numbers only)." [V] (`index.css:14`)

| Token | Size | Line height | Where it is used |
|---|---|---|---|
| xs | 12px (0.75rem) | 16px [I] | Column header in data grid (`th.data-grid-cell` is 0.75rem) [V]; sidebar group labels (`text-[11px]`, see note); badges (`text-xs`) [V] |
| sm | 14px (0.875rem) | 20px [I] | Body default (`body` uses `text-sm`) [V]; buttons (`text-sm`) [V]; tabs (`text-sm`) [V]; dropdown items (`text-sm`) [V] |
| base | 16px (1rem) | 24px [I] | Page titles (`PageHeader` h1 uses `text-base`) [V]; input text on mobile (`text-base`, `md:text-sm`) [V] |
| xl | 20px (1.25rem) | 28px [I] | Defined in the scale; not found on a common component in this pass |
| display | 24px (1.5rem) | 32px (`--text-display--line-height: 2rem`) [V] | Big numbers only [V] |

Note: the sidebar section labels use `text-[11px]` (group label in `SidebarGroup.tsx`) and `text-[10px]` (collapsed rail labels in `GlobalRail.tsx`). [V] Both sit below the 12px floor the comment names. Keep them out of Pulse, or move them to 12px.

## Weights [V]

| Weight | Class | Used for |
|---|---|---|
| 400 | (default) | Body text, placeholders, description text |
| 500 | `font-medium` | Buttons, tabs, nav items, dropdown items, table headers via `DataTable` [V] |
| 600 | `font-semibold` | Page title, card title, dialog title, sheet title, empty-state title, sidebar module name [V] |
| 700 | (loaded, not seen used in the primitives) [I] | Reserved |

## Line height and letter spacing [V]

- Default Tailwind line heights apply unless overridden. [I]
- Sidebar section labels: `uppercase`, `tracking-wider` (0.05em) in `SidebarGroup.tsx`; `tracking-[0.08em]` in `GlobalRail.tsx`. [V] The two are inconsistent. Pick one for Pulse.
- Card titles: `leading-none` (line-height 1). [V] (`card.tsx`)
- Dialog titles: `text-lg leading-none font-semibold`. [V] (`dialog.tsx`)

## Heading hierarchy in practice [V]

| Level | Element and classes | Size | Weight |
|---|---|---|---|
| Page title | `h1`, `text-base font-semibold` (`PageHeader.tsx`) | 16px | 600 |
| Page count | `span`, `text-sm font-normal tabular-nums text-muted-foreground` | 14px | 400 |
| Section (card title) | `CardTitle`, `leading-none font-semibold` | 14px (inherited) | 600 |
| Dialog title | `DialogTitle`, `text-lg leading-none font-semibold` | 18px | 600 |
| Sheet title | `SheetTitle`, `font-semibold text-foreground` | 14px | 600 |
| Empty-state title | `p`, `text-base font-semibold` (`EmptyState.tsx`) | 16px | 600 |
| Breadcrumb current | `span`, `font-semibold text-foreground` | 14px | 600 |
| Sidebar module name | `p`, `text-sm font-semibold` | 14px | 600 |

The `h1` in `PageHeader` is 16px, not a large display size. The ERP's pages are dense; the title is not dominant. [V] Browser-measured: `h1` 16px / weight 600; the count beside it 14px / weight 400, `tabular-nums`. [B]

## Table typography [V]

| Element | Classes | Result |
|---|---|---|
| Table | `text-sm` (`table.tsx`) | 14px |
| Data-grid cell | `.data-grid-cell`, font-size `var(--ui-font-size)` | 14px at comfortable, 13px at compact (runtime values; see THEME_IMPLEMENTATION) |
| Data-grid column header | `th.data-grid-cell`, `font-size: 0.75rem` | 12px |
| Column header (DataTable) | `font-medium` (inherits) [V] | 14px, medium |
| Tabular numerals | `tabular-nums` on counts and money [V] | Aligned digits |

## Density-driven text [V]

The root element sets `--ui-font-size`, and the main content area uses it:

```
<main className="... text-[length:var(--ui-font-size,0.875rem)]">
```

So page content scales with the density preference. The sidebar and chrome do not. [V] (`WorkspaceAppShell.tsx:141`)

## Pulse recommendations [R]

- Keep the 5-size scale. Remove the 10px and 11px labels, or make them 12px.
- Use 14px as body, 16px for page titles, and 600 weight for every heading.
- Use `tabular-nums` on every number column.
- Self-host Inter and IBM Plex Mono and set `font-display: swap`.

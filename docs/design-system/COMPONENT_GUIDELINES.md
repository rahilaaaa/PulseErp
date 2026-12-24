# Component Guidelines

Written for: the Pulse team. Every value below is from the source file named, unless marked [I]. Heights, paddings and radii are Tailwind classes, so they are exact in the source; the px values are the rem values times 16.

Shared rules [V]:
- Every control and card uses `--radius` (10px). Buttons, tabs, and badges are pills (`rounded-full`).
- Focus: a 3px ring at 50% of `--ring`, with the border changing to `--ring`. Applied to button, input, select, checkbox, switch, tabs, and tooltip-adjacent controls.
- Disabled: `opacity-50` with `pointer-events-none`. Inputs also use `cursor-not-allowed`.
- Invalid: `aria-invalid` sets the border to `--destructive` and the ring to `--destructive` at 20% (dark: 40%).
- Icons: `lucide-react`. Inside buttons, icons are 16px (`size-4`) and `shrink-0`. Inline sidebar icons are `h-4 w-4` (16px). [V]

## Buttons [V] (`components/ui/button.tsx`)

| Variant | Background | Text | Hover |
|---|---|---|---|
| default (primary) | `--primary` | `--primary-foreground` | `primary/90` |
| destructive | `--destructive` | white | `destructive/90`. Dark mode uses `destructive/60` |
| outline | `--card` with `border-input` | `--foreground` | `--accent` background |
| secondary | `--secondary` | `--secondary-foreground` | `secondary/80` |
| ghost | transparent | inherits | `--accent` (dark: `accent/50`) |
| link | transparent | `--primary` | underline |

| Size | Height | Horizontal padding | Gap | Text |
|---|---|---|---|---|
| xs | 24px (`h-6`) | 8px | 4px | 12px |
| sm | 32px (`h-8`) | 14px | 6px | 14px |
| default | 44px (`h-11`) | 18px | 8px | 14px |
| lg | 48px (`h-12`) | 24px | 8px | 14px |
| icon sizes | 24 / 32 / 44 / 48px square | — | — | — |

- Weight 500, `whitespace-nowrap`, `transition-all`. [V]
- The default is 44px tall. That is larger than most enterprise ERPs. [I] For dense tables, use `sm` (32px).

## Cards [V] (`components/ui/card.tsx`)

- Background `--card`, text `--card-foreground`, `rounded-lg` (10px), 1px `--border`.
- Shadow: none. Depth comes from the border. [V] `shadow-card` exists as a token but is not used here.
- Vertical padding 16px (`py-4`), `gap-4` (16px) between sections.
- Header: horizontal padding 24px (`px-6`), `gap-1.5` (6px) between title and description.
- Title: `font-semibold`, `leading-none`. Description: `text-sm text-muted-foreground`.
- Action slot: top-right, via `CardAction`.

## Forms and inputs [V]

### Text input (`components/ui/input.tsx`)
- Height 44px (`h-11`). Horizontal padding 14px (`px-3.5`). Radius 10px.
- Background `--card`. Dark mode: `input/30` (`#6f6f6f` at 30%).
- Border 1px `--input`. Text `text-base` on mobile, `md:text-sm` on desktop (14px).
- Placeholder: `--muted-foreground`.
- Focus: border `--ring`, 3px ring at 50%.

### Select trigger (`components/ui/select.tsx`)
- Default height 44px, `size="sm"` 32px. Horizontal padding 14px, vertical 8px. Radius 10px. Background `--card`. Border `--input`.
- Focus: border `--primary`, 1px ring `--primary`. (Slightly different from the input, which uses `--ring`; both are blue in the default accent.)
- Chevron: 16px at 50% opacity.

### Checkbox (`components/ui/checkbox.tsx`)
- 16px square, radius 4px, 1px border `--input`. Checked: fill `--primary`, white check at 14px.

### Switch (`components/ui/switch.tsx`)
- 40 × 24px track (`w-10 h-6`); `sm` is 32 × 18px. Pill. Unchecked track `--input`. Checked `--primary`.

### Label
- Standard label; text colour `--foreground`, size 14px, weight 500 [I]. Label markup in `components/ui/label.tsx`.

## Select and dropdown menus [V]

| Part | Rule |
|---|---|
| Content | `--popover` background, 1px border, radius 10px, padding 4px (`p-1`), shadow `md` |
| Item | `rounded-sm` (5px), 14px text, 6px vertical padding, 8px left |
| Item focus / hover | `--accent` background, `--accent-foreground` text |
| Item disabled | opacity 50% |
| Separator | 1px `--border`, 4px vertical margin |
| Label | 12px, weight 500, muted text |
| Destructive item | `--destructive` text; focus background `destructive/10` |
| Check indicator | 14px, at the right (select) or left (dropdown) |
| Min width | 8rem (128px); the dropdown menu pattern in `DataTable` sets `w-48` (192px) [V] |

Animation: fade and zoom from 95%, slide 8px from the trigger side, duration from Tailwind's `animate-in`. [V]

## Data tables [V] (`components/ui/table.tsx`, `components/ui/data-grid/UniversalDataGrid.tsx`)

Standard table:
- Container: `relative w-full overflow-x-auto`. The `DataTable` wraps it in `rounded-md border`.
- Table text 14px. Header rows have a bottom border. Body rows have no bottom border on the last row.
- Footer background `--muted` at 50%, top border.
- Row hover: `hover:bg-muted/50` and selected rows `bg-muted` [V] (`table.tsx:58`).

Data grid (the main grid used by list pages):
- Row height `var(--ui-row-h)`: 2rem (compact), 2.5rem (**runtime comfortable, browser-verified**), 3.25rem (stylesheet comfortable, overridden). See THEME_IMPLEMENTATION.md.
- Cell padding: `var(--ui-pad-y)` vertical and `var(--ui-pad-x)` horizontal.
- Header cell: 12px, height about 40px per the comment in `index.css:266`.
- Toolbar: search input with a 16px search icon at 12px from the left, input padding-left 40px. Filters are buttons in a row; on mobile they stack (`flex-col sm:flex-row`). [V] (`DataTable.tsx:210-232`)
- Loading: centred `Loader2` spinner, 24px, `animate-spin`, muted. [V]
- Bulk actions: `BulkActionBar`. Row cards on mobile: `rounded-md border bg-card p-3`. [V] (`UniversalDataGrid.tsx:927`)

## Tabs [V] (`components/ui/tabs.tsx`)

- Segmented control, not underline tabs. The list is a pill (`rounded-full`) with `--muted` background, 3px padding, and 44px height (`h-11`).
- Trigger: pill, 14px text, weight 500, 14px horizontal padding, transparent border.
- Active trigger: `--card` background (dark: `input/30`), `--foreground` text, no shadow.
- The list scrolls horizontally on overflow.
- Browser-measured tab list: 44px tall, 3px padding, `--muted` background, pill radius. Active trigger uses `--card`. [B]
- The `SegmentedControl` and `ViewTabs` components in `shared/page/` build on the same look. `ViewTabs` uses `gap-0.5`, `rounded-3xl`, `bg-muted`, `p-[3px]`, and becomes a horizontally scrolling row below `sm`. [V]

## Badges [V] (`components/ui/badge.tsx`)

- Pill: `rounded-full`, horizontal padding 10px, vertical 2px, 12px text, weight 500. Browser-measured height **22px**. [B]
- Variants: default (primary), secondary, destructive, outline (border, `--foreground` text).
- Count chips in the sidebar: `rounded-full px-2 py-0.5 text-xs tabular-nums`, `bg-muted text-muted-foreground`. [V] (`SidebarItem.tsx`)

## Status pills [V] (`components/shared/page/StatusPill.tsx`, `tones.ts`)

- Tinted pill from the `status-*` tokens, with a dot (`status-*-dot`) and a text label. [V] Pill: `rounded-full`, horizontal padding 10px, vertical 3px, 12px text, dot 6px. Browser-measured height **22px**. [B]
- Use one of six tones: new, progress, waiting, overdue, done, neutral.
- Never use colour alone. Always include the label. [V]

## Dialogs [V] (`components/ui/dialog.tsx`)

- Overlay: `bg-black/50`, fade in and out over 200ms.
- Content: `--background` (not `--card`), 1px border, radius `--radius-sm` (5px), padding 20px (`p-5`), gap 12px (`gap-3`).
- Width: `max-w-[calc(100%-2rem)]` on phones, `sm:max-w-lg` (512px) from 640px up.
- Centred. Zoom from 95% and fade over 200ms.
- Title: 18px (`text-lg`), 600 weight, `leading-none` [I for 18px].
- Description: 14px muted.
- Close button: top-right 16px from each edge, 70% opacity, 100% on hover, focus ring 2px with 2px offset.

## Sheets / drawers [V] (`components/ui/sheet.tsx`)

- Overlay identical to dialogs.
- Side panels: `w-3/4` on phones, `sm:max-w-sm` (384px) from 640px up.
- Background `--background`, 1px border on the inner edge, `shadow-lg`.
- Animation: slide in over 500ms, out over 300ms, `ease-in-out`.
- Close: top-right, same as dialog.

## Tooltips [V] (`components/ui/tooltip.tsx`)

- Background `--foreground` (inverse), text `--background`. Light mode: near-black tip with off-white text. Dark mode: off-white tip with near-black text.
- Padding 6px 12px, radius 6px (`rounded-md`), 12px text, `text-balance`.
- Arrow: 10px square, rotated 45°.
- Animation: fade and zoom from 95%, slide 8px.

## Toasts and notifications [V] (`components/ui/sonner.tsx`)

- Library: `sonner` 2.0.5.
- Background `--popover`, text `--popover-foreground`, border `--border`. Set through CSS variables `--normal-bg`, `--normal-text`, `--normal-border`.
- Theme follows `next-themes`.
- Urgent notifications use `--notif-urgent` (badge and urgent card only). [V]

## Alerts [V] (`components/ui/alert.tsx`)

- Radius 10px, 1px border, padding 12px 16px, 14px text. Background `--card`.
- Destructive variant: text `--destructive`, description at 90%.
- Icon 16px, aligned to the first line, with a 12px gap.

## Search [V] (`components/shared/page/SearchInput.tsx`, `DataTable.tsx`)

- Input with a 16px search icon at 12px from the left, text inset to 40px.
- Use the same 44px input height as text inputs. [V]

## Pagination and list footers

Two patterns exist. Both sit below the table with a 16px top margin.

### 1. `ListFooter` (`components/shared/page/ListFooter.tsx`) [V source; B browser]

- A flex row, `flex-wrap items-center justify-between gap-4`, 14px muted text, wraps on narrow screens.
- Left: a `tabular-nums` range label from `listRangeLabel()` in `tones.ts`: `Showing 51–75 of 1,182`. Zero rows shows `Nothing to show`. [V]
- Right (optional children): a flex row, `gap-2`.
- Measured in browser: footer text line height 20px, colour `#525252` (light) / `#c6c6c6` (dark). [B]

### 2. `RecordsPager` (`components/platform/records/list/RecordsPager.tsx`) [V source; B browser]

- `ListFooter` with three children: **Previous** button, a `Page 3 of 48` label (`text-xs tabular-nums`), **Next** button.
- Both buttons: `variant="outline"`, `size="sm"` (32px tall, 14px horizontal padding, 14px text). [V]
- Disabled at the first and last page, and while loading (`opacity-50`). [V]
- Measured in browser: 32px high, outline style. Light: background `#fcfbf8`, border `#8d8d8d`. Dark: background `input/30` (30% of `#6f6f6f`), border `#6f6f6f`. [B]

### 3. Numbered pager in `DataTable` (`components/shared/DataTable.tsx:323-360`) [V source; not browser-verified]

- Shown only when `pages > 1`. Layout: `flex items-center justify-between`.
- Left: `Showing X to Y of Z results` in 14px muted text. The copy differs from `ListFooter` (`to` instead of an en dash, `results` suffix).
- Right, in order: a **Previous** button with a 16px `ChevronLeft` icon, then up to five page-number buttons, then **Next** (not read in the excerpt; verify before copying).
- Page-number buttons: `size="sm"`. The active page uses `variant="default"` (solid primary); the others use `outline`. The visible window is five pages, centred on the current page.
- Gap between items: `gap-2` for the group, `gap-1` between page numbers. [V]

### Pulse recommendation [R]

Use `ListFooter` as the single footer. Keep one label format: `Showing 51–75 of 1,182`. Use the page-number control only for long lists where jumping matters; otherwise Previous / Page N of M / Next is enough.

## Loading skeletons [V] (`components/ui/skeleton.tsx`)

- `animate-pulse`, radius 6px (`rounded-md`), fill `--accent` (light blue in light mode, dark navy in dark mode).
- Sidebar loading blocks use `h-9 animate-pulse rounded-lg bg-muted` instead. [V] (`ModuleSidebar.tsx:217`) The two differ. Choose one for Pulse.

## Empty and error states [V]

- Empty state (`components/shared/page/EmptyState.tsx`) [V source; B browser]:
  - A **dashed** container: `rounded-md border border-dashed border-border`, padding 48px vertical (`py-12`) and 24px horizontal (`px-6`), centred column with 8px gaps.
  - An icon at 24px in `--muted-foreground`, a title at 16px weight 600, a description at 14px in muted text, max width 448px (`max-w-md`), and an optional action 8px below.
  - Browser-verified in dark mode: dashed border visible, title and description centred. [B]
- Error boundary: `components/ErrorBoundary.tsx`. Not read in detail for this pass.
- Not-found page: `components/NotFoundPage.tsx`. Not read in detail for this pass.

## Icons [V]

- Library: `lucide-react` 0.473.0. Configured in `components.json` as `lucide`.
- Sizes used: 16px (`h-4 w-4` / `size-4`) for nav and buttons; 20px (`h-5 w-5`) for collapsed rail icons; 24px (`size-6`) for empty-state icons; 12px (`size-3`) inside `xs` buttons and badges.
- Icon colour inherits the text colour. Muted icons use `text-muted-foreground`.
- Icons are `aria-hidden="true"` when decorative. [V] (`ModuleSidebar.tsx:114`)

## Motion summary [V]

| Element | Duration | Easing | Effect |
|---|---|---|---|
| Buttons, nav, tabs | Tailwind default (150ms) [I] | default | `transition-all` / `transition-colors` |
| Dialog | 200ms | default | fade and zoom |
| Sheet | 500ms in, 300ms out | `ease-in-out` | slide |
| Sidebar and rail width | 200ms | default | `transition-[width]` |
| Tooltip and dropdown | `animate-in` default [I] | default | fade, zoom, slide 8px |
| Spinner | 1s, linear | linear | `animate-spin` |
| Skeleton | 2s, cubic | cubic | `animate-pulse` |

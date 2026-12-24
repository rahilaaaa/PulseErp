# Proposed design architecture

[Roadmap](IMPLEMENTATION_PLAN.md) · [Decisions](DECISIONS.md) · [Component migrations](PAGE_AND_COMPONENT_INVENTORY.md)

[R] All Pulse behavior here is proposed. [V] means verified by the supplied reference extraction. [I] means inferred. [B-ref] describes that team's limited browser evidence. See [overview and limits](../DESIGN_SYSTEM.md), [color tables](../COLOR_TOKENS.md), [type](../TYPOGRAPHY.md), [controls](../COMPONENT_GUIDELINES.md), [layout](../LAYOUT_GUIDELINES.md), [runtime](../THEME_IMPLEMENTATION.md) and [portable CSS](../theme-tokens.css). Preserve all seven as evidence. Do not import the extraction directly into production.

## Ownership and cascade

1. Keep the current plain CSS and React stack. In `frontend/src/app/styles`, make theme.css the canonical mode and scale definitions and index.css the reset, body, native defaults, focus and reduced-motion rules. Use one explicit global import order in main.tsx. Move the selector lists out of theme.css incrementally. Keep App.css for shell and remaining legacy consumers until migrated.
2. Use `shared/components` for reusable presentational controls and their adjacent CSS. Keep one modest common control stylesheet for native variants. Use consistent class prefixes such as the existing erp- prefix. Scope business layouts to feature roots. Avoid equally specific overrides via global element rules, broad !important patches and mixed layered/unlayered precedence. Compare computed styles in both development and built output.
3. Put mode state and the theme toggle in the app layer. Expose display choices to layouts through composition. A feature needing a shared control receives plain props or an app-rendered slot. Shared must have no feature or app imports. Preserve existing contexts, keys, URL state and effects. No new store, API, manifest, library, data grid engine or route.
4. During conversion, alias existing --color-background, surface, text, text-secondary, border and platform --pa-* to corresponding semantic roles. **Do not globally remap pale --color-primary to saturated blue.** It currently pairs with dark text. Map legacy pale fills to selection tokens first. Adopt primary and on-primary as a pair per control. Audit each fallback and retire an alias only after its last consumer. Keep legacy mode as the only publicly exposed appearance until unmigrated surfaces pass the dark check. Test both early via the root attribute.

## Theme contract

[R] One `data-theme` value on html, light or dark. Apply a validated browser-local `pulse.ui.theme` value before initial paint in frontend/index.html using a small bootstrap consistent with the existing script policy. Default missing, invalid or inaccessible storage to dark [V reference default]. The initial React state reads the applied attribute. Changes update that attribute and best-effort storage without reload or provider remount. Ignore malformed storage events. With blocked storage, keep the selected mode in memory. Store no identity, company, grant or business data. Appearance is device-local across sign-out and workspace switching. No server preference or OS override.

[R] Set native color-scheme with that same selector. Do not combine .dark, data-theme and the extraction's html:not(.dark) preset selectors. Match scrollbars, autosuggest, checkbox and date UI to the selected mode. Suppress color transitions while changing mode. Provide a labelled keyboard toggle in tenant and platform chrome and in the common guest or setup area, including the chooser. Do not show duplicate toggles under nested layouts. Keep final activation and the new-user dark default together after route conversion.

### Semantic pairs

Values below use light then dark. [V] unless qualified. Keep foreground and surface paired. Use the full [reference table](../COLOR_TOKENS.md) for the six tone triplets, urgent treatment and shadow values.

| Role | Light | Dark | Use |
|---|---|---|---|
| background / foreground | #f7f5f0 / #161616 | #161616 / #f4f4f4 | Page and dialog |
| card or popover / text | #fcfbf8 / #161616 | #262626 / #f4f4f4 | Sections, inputs and menus |
| muted / muted-foreground | #efece5 / #525252 | #262626 / #c6c6c6 | Secondary areas and hints |
| secondary / foreground | #e6e2d9 / #161616 | #393939 / #f4f4f4 | Secondary buttons |
| primary / primary-foreground | #0f62fe / #ffffff | #4589ff / #161616 | Main action, active navigation, chart 1 |
| accent / foreground [B-ref] | #e2ecff / #052259 | #223350 / #c7dcff | Runtime blue selection colors, used directly |
| sidebar / foreground | #161616 / #f4f4f4 | #000000 / #f4f4f4 | Navigation in both modes |
| border / input | #e3dfd6 / #8d8d8d | #393939 / #6f6f6f | Decorative divider versus essential field edge |
| destructive / on-destructive [R pairing] | #da1e28 / #ffffff | #ff8389 / #161616 | Errors and destructive actions |
| chart 2 through 5 | #007d79, #8a3ffc, #ff832b, #198038 | #08bdba, #a56eff, #ffb784, #42be65 | Data only. Supply labels, patterns or contrasting outline where needed |

- [R] Keep blue fixed. Light orange against canvas measures 2.26∶1. Exclude it from interactive, focus and unoutlined essential graphics. Use urgent colors only for meaningful urgency. Distinguish unread counts with readable text. Map existing domain labels locally to new, progress, waiting, overdue, done and neutral. Examples include pending review → waiting, completed → done, failed or blocked → overdue/error treatment, unknown → neutral with original label. Never infer permission, urgency or status from color.
- [R] Style default, hover, pressed, selected, focus-visible, disabled, read-only, busy and invalid explicitly. Use accent pairs for quiet hover, secondary for quiet press and a visible inset edge for pressed primary. Keep primary foreground contrast during hover. Do not fade all anchors. Links in text have an underline. Selected state includes a mark, weight or current-state attribute. Disabled semantics and explanatory text must survive reduced opacity.
- [R] Use a solid 3px focus outline with 2px offset, normally primary, with a contrasting separation edge when a control or neighboring surface is similar. Verify effective colors. The reference translucent ring alone is insufficient evidence. Retain visible focus in forced colors. Target WCAG 2.2 AA, 4.5∶1 normal text and 3∶1 for large text, essential graphics, boundaries and focus against adjacent surfaces. Check dark links on cards and focus on active navigation.

### Sizing and motion

| System | Proposed rules [R] and provenance |
|---|---|
| Type | Inter 400/500/600/700 with system fallback, IBM Plex Mono 400/500/600 for technical strings [V families]. Prefer licensed local WOFF2 with swap and notices. No remote font call. Keep root at browser default and use rem. At 16px root use 12/16 metadata, 14/20 body, 16/24 title and mobile inputs, 20/28 prominent auth heading, 24/32 large metrics only. First four line heights [I reference, R adoption]. Heading weight 600, controls 500, body 400. Dialog title 16/600 to keep the scale. |
| Text | Sentence case except established names and uniform uppercase navigation labels at 12/600 with .05em tracking. No meaningful label below 12px. Tabular digits for counts, dates and amounts. Preserve domain formatters, currency, time zone, units, capitalization and user text. Wrap long file names, identifiers and validation messages. |
| Space | 4, 8, 12, 16, 20, 24, 32, 48px scale. 8px action gaps, 16px between sections, 16px mobile and 24px desktop shell inset. Cards 16px vertical and up to 24px horizontal. One owner of each gap. |
| Shape and elevation | 10px controls and cards [V], full pill for buttons, tabs, badges and statuses. Use 5px for small menu rows. Border-only cards, raised shadow for overlays, 50% black scrim. No stacked elevation. |
| Density | One CSS definition per density via data-density, comfortable by default. Compact row 32px with 8px horizontal and 4px vertical padding, 13px text. Comfortable row 40px with 12px horizontal and up to 10px vertical, 14px text [V runtime]. Spacious row 48px, 16px horizontal and 12px vertical, 14px text [R padding]. Rows grow for content. Include dividers and reduce vertical padding around actions to hit measured targets. No JS token writes or automatic compact mode. Expose no new settings screen. |
| Motion | [I] 150ms for color, [V] 200ms for shell and dialog as upper target. Limit transitions to relevant properties. Reduced motion removes slide, zoom, pulse, spin and smooth scrolling, preserving textual progress and existing completion timing. |

## Shell and responsive layout

[R] Use the single-sidebar variant. Pulse already groups modules and personal links. A second persistent rail would duplicate destinations and consume table width. Use a CSS grid with one sidebar track and a minmax(0, 1fr) work track. A compact utility row retains actions that Pulse needs. The content pane owns vertical scroll, with independent long navigation scroll. Preserve scroll restoration, deep-link highlighting and focus visibility. Keep guest, chooser and setup pages outside this frame.

~~~text
Pulse / workspace     | Company chooser link               Theme   Bell   Account
Main and personal     | Breadcrumbs if useful
Module disclosures    | Page title   Count                         Actions
  Permitted links     | 16px
Other enabled modules | Filters / optional tabs
                      | Full-width table, grid or detail with secondary section
Profile               | Footer / existing pagination
~~~

- Main, personal, management, hidden and generic plugin placement remain driven by current filtered results. No placeholder for forbidden groups. Preserve SidebarGroup disclosure and active descendant behavior. Use 14/500 links, 16px icons, #262626 hover and a single primary/on-primary active treatment with a current indicator. Group expansion is distinct from current page. When a task has no visible parent, never invent one.
- Desktop expanded width 240px, collapsed 64px [R]. Icon-only links need unambiguous SVG or initials, accessible names and keyboard tooltips. Expanding a collapsed group reveals labelled children. Keep collapse local, default expanded on large screens and compact on tablet if helpful. No CSS hiding of unauthorized mounted controls. Platform reuses presentation with its own identity, links, feed, user and sign-out. Keep its distinction visually explicit.
- In tenant utility space use the existing /companies flow for switching where multiple eligible memberships exist. Do not create another selector, change auto-selection or call a new endpoint. Keep ProfileDropdown, logout confirmation and NotificationBell accessible. Single membership shows identity. Platform never gets the tenant chooser.
- Below 768px use a menu trigger with expanded state and a modal drawer up to min(22rem, 90vw). Reuse the same filtered links and disclosure state. Handle Escape, background inertness, route change, resize, scroll and focus return. Allow sheets to scroll vertically. Keep utility controls visible when company names wrap.
- Breadcrumbs use authorized existing destinations, current page text and semantic nav above the title row. Keep existing link decisions. PageHeader title row at least 44px high, 16px below, h1 16px/600, optional muted 14px count and wrapping actions. Preserve operational descriptions visibly. Avoid double spacing with grid gap. Only one content gutter per page. Never wrap the outlet or whole module in a decorative card.
- Below 640px stack filters and form columns, allow tab strips to scroll, use full-width dialog within 16px edges and 16px input text. At 640px widen dialogs up to 512px or existing justified complex form width. At 768px switch navigation and shell inset. Use available content width at 640 and 1024px for dashboard grids, detail side panels and table tools. Prefer simple auto-fit grids or container queries. At 320px and zoom, only labelled two-dimensional data regions may scroll horizontally. Keep action labels and columns available.

## Reusable control specifications

Apply the [per-control migration and checks](PAGE_AND_COMPONENT_INVENTORY.md) to the following shared contracts.

- Default buttons and fields 44px, dense table actions 32px, icon targets 44px on touch, minimum 24px with sufficient spacing. Icons 16px in controls, 20px collapsed, 24px empty. Use existing SVG conventions. Fields have a 1px input border, 14px horizontal padding, visible labels and programmatically associated hint/error. Search icon at 12px with 40px inset. Checkbox glyph 16px inside a generous label. Do not normalize date strings.
- Tables use real headers and cells, 12px/500 column labels, numeric alignment, muted hover and explicit selection. Add one named keyboard scroll region. Toolbars wrap without moving controls outside their form. Footer has a 16px gap and tabular range only where known. Preserve server pagination, page links and cursors. No new table library or bulk actions.
- Tabs use a muted 44px pill track, 3px inset and raised-color active surface without shadow. Status pills target 22px minimum, 12/500 with 6px dot plus text. Empty section uses one dashed border, 24px icon, 16/600 heading, short explanation and only existing eligible actions. Inline errors use alert semantics. Loading uses one muted 10px-radius skeleton and accessible text. Keep previous records hidden during ownership changes.
- Modal frames have 20px padding, 12px gaps, labelled title, constrained viewport height, reachable footer, safe initial focus and restored focus. Use the native dialog pattern where compatible. Menus use popover, 10px corners, 4px inset and highlighted focused item. Ensure overlays avoid clipping and external provider windows stay usable. Avoid tooltips as sole validation or scan feedback. No new toast channel.

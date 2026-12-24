# ERP Design System: Overview

Written for: the Pulse team, who want to reuse the ERP's visual language. Read-only extraction; nothing in the ERP was changed.

## How to read the labels

| Label | Meaning |
|---|---|
| **[V]** | Verified: copied from source. The file and line are given. |
| **[R]** | Recommendation: a choice for Pulse, not something the ERP does. |
| **[I]** | Inferred: follows from the code, or is a library default, but was not checked against a rendered page. |

## Source map

| Concern | File |
|---|---|
| Design tokens (light, dark, status, shadows, radius, fonts) | `apps/web/src/index.css` |
| Theme mode (light/dark) | `apps/web/src/components/theme-provider.tsx`, `apps/web/src/routes/__root.tsx` |
| Density and accent preferences | `apps/web/src/lib/preferences/uiPreferences.ts`, `apps/web/src/lib/workspace/tokenEngine.ts` |
| Dynamic token engine (accent, radius, font, rail widths) | `apps/web/src/lib/workspace/tokenEngine.ts` |
| Sidebar tone variants | `apps/web/src/lib/workspace/sidebarToneClasses.ts` |
| Status tone map | `apps/web/src/components/shared/page/tones.ts` |
| Shadcn-style primitives (button, input, card, dialog, etc.) | `apps/web/src/components/ui/*.tsx` |
| Shell and navigation | `apps/web/src/components/layout/` (`WorkspaceAppShell.tsx`, `ModuleSidebar.tsx`, `GlobalRail.tsx`, `SidebarItem.tsx`, `SidebarGroup.tsx`, `MobileNav.tsx`, `Breadcrumbs.tsx`) |
| Page header, empty state, status pill, search | `apps/web/src/components/shared/page/` (`PageHeader.tsx`, `EmptyState.tsx`, `StatusPill.tsx`, `SearchInput.tsx`) |
| Data grid and tables | `apps/web/src/components/ui/data-grid/UniversalDataGrid.tsx`, `apps/web/src/components/ui/table.tsx`, `apps/web/src/components/shared/DataTable.tsx` |
| Font loading | `apps/web/index.html` |
| Shadcn config | `apps/web/components.json` (style `new-york`, base color `neutral`, CSS variables on, icons `lucide`) |
| Shared shell defaults | `packages/shared/src/workspace/defaults.ts` |

Stack [V] from `apps/web/package.json`: Tailwind CSS 4.0.15 (CSS-first `@theme`), Radix UI (`radix-ui` 1.4.2), `class-variance-authority` 0.7.1, `next-themes` 0.4.6, `sonner` 2.0.5, `lucide-react` 0.473.0, `tw-animate-css` 1.2.5, React 19.1, Vite 6.2.

## Design principles, as the code expresses them

1. **Carbon-inspired neutral palette with a single blue accent.** The `index.css` comment reads "Carbon-inspired colours (IBM Blue + gray scale)". [V]
2. **One radius for everything.** Controls and cards share 10px. Pills (buttons, tabs, badges) use full rounding. [V] (`index.css:28-29`, `:153-160`)
3. **Warm off-white surfaces, not pure white**, to reduce glare over a working day. [V] (`index.css:32`: `#f7f5f0`)
4. **Five type sizes**: 12, 14, 16, 20, and 24 for big numbers only. [V] (`index.css:14`)
5. **Tone is never shown by colour alone.** Status pills carry a text label. [V] (`tones.ts` header comment)
6. **Density is a user setting** (compact, comfortable, spacious), not a responsive rule. [V]

## Summary of the visual identity

| Attribute | Light | Dark |
|---|---|---|
| Page background | `#f7f5f0` warm off-white | `#161616` near-black |
| Cards and popovers | `#fcfbf8` | `#262626` |
| Primary (blue) | `#0f62fe` | `#4589ff` |
| Sidebar | `#161616` (always dark-on-light) | `#000000` |
| Border | `#e3dfd6` | `#393939` |
| Radius | 10px everywhere | 10px everywhere |
| Body font | Inter 14px | Inter 14px |

The sidebar stays dark in light mode. That is a deliberate contrast choice in the ERP, not a bug. [V] (`index.css:60`)

## Things the ERP does that Pulse should decide on

- **Remote fonts.** `index.html` loads Inter and IBM Plex Mono from Google Fonts. [V] [R] Self-host them in Pulse for privacy and offline use.
- **Runtime overrides.** The token engine writes CSS variables inline on `<html>`. Those values override `index.css`. See THEME_IMPLEMENTATION.md, section "Where the runtime overrides the stylesheet." [V]
- **Stray file.** `apps/web/Untitled` is a 59-byte file at the web app root with no apparent purpose. Not part of the design system; left alone. [V]

## Verification status

Two kinds of checks were done. They are kept separate on purpose.

**Source verification [V]** means the value was read from a file in the repo: CSS, TSX, or TS. Every [V] tag names a file or line.

**Browser verification [B]** means the value was read from a rendered page. The method:

- Installed Google Chrome, driven by `playwright-core` from a scratch folder outside the repo. (The bundled Playwright Chromium was incomplete, so it was not used.)
- The web app ran in a scratch copy of `apps/web`. The copy has one import path corrected, so the route tree loads. The copy also uses the app-level `tailwindcss` 4.1.14 and `zod` 4.5.4. The repo itself was not changed.
- The API server was **not** running. The database was not touched. The app's login route and a harness route (`/inbound/harness`, a public path that needs no sign-in) were rendered.
- Harness route contents: `PageHeader` with a count and actions, tabs, six status pills, badges, buttons in all variants, a search input, a card, `ListFooter`, `RecordsPager`, and `EmptyState`.
- Light and dark were both checked. Density and accent were set through the stored user preference, then read back.

What browser verification **did not** cover:

- The authenticated shell (sidebars, rail, top nav, breadcrumbs, mobile sheet).
- Real data tables and the `DataTable` numbered pager.
- Dialogs, sheets, dropdowns, tooltips, toasts, and the select.
- Responsive behaviour below 1280px, and the mobile layout.

Those items remain [V source] or [I] in the other files.

## Deliverables in this folder

- `DESIGN_SYSTEM.md`: this overview
- `COLOR_TOKENS.md`: full colour tables, with contrast ratios
- `TYPOGRAPHY.md`: type scale and table typography
- `COMPONENT_GUIDELINES.md`: specs for each component
- `LAYOUT_GUIDELINES.md`: shell, sidebar, header, grid, breakpoints
- `THEME_IMPLEMENTATION.md`: how the theme is wired, plus gaps
- `theme-tokens.css`: framework-independent CSS tokens for dark and light

# Theme Implementation

Written for: the Pulse team. [V] = verified in source. Every file path is from the repo root `d:\Programs\hrms_plan\erp`.

## 1. Stack [V]

- **Tailwind CSS 4.0.15** with the CSS-first approach. There is no `tailwind.config.*` file; the theme is defined in CSS with `@theme` and `@theme inline`. (`apps/web/src/index.css`)
- **Dark mode** is a class strategy: `@custom-variant dark (&:where(.dark, .dark *));` on the `.dark` class. (`index.css:5`)
- **shadcn-style primitives** in `apps/web/src/components/ui/`. `components.json` sets style `new-york`, base colour `neutral`, CSS variables on, icons `lucide`. (`apps/web/components.json`)
- **Radix UI** (`radix-ui` 1.4.2) for behaviour: dialog, dropdown, select, tabs, tooltip, popover, checkbox, switch.
- **`class-variance-authority` 0.7.1** for button and badge variants.
- **`tw-animate-css` 1.2.5** supplies the `animate-in` / `animate-out` utilities. (`index.css:2`)
- **`cn()` helper** (`apps/web/src/lib/utils.ts`) merges Tailwind classes.

## 2. Files that define the theme [V]

| File | Role |
|---|---|
| `apps/web/src/index.css` | Every token: colours, radius, fonts, status tones, shadows, density defaults, container rules |
| `apps/web/src/components/theme-provider.tsx` | Wraps `next-themes` and the UI preference context |
| `apps/web/src/routes/__root.tsx` | Mounts `ThemeProvider` with `attribute="class"`, `defaultTheme="dark"`, `storageKey="vite-ui-theme"`, `disableTransitionOnChange` |
| `apps/web/src/lib/preferences/uiPreferences.ts` | Density and accent preferences; stored per organisation |
| `apps/web/src/lib/preferences/tenantScopedStorage.ts` | Storage keyed by organisation (read by `uiPreferences.ts`) |
| `apps/web/src/lib/workspace/tokenEngine.ts` | Computes runtime tokens from manifest and user prefs; writes inline CSS variables |
| `apps/web/src/lib/workspace/sidebarToneClasses.ts` | Maps the manifest's sidebar tone to classes |
| `apps/web/src/components/ui/sonner.tsx` | Toast theming |
| `packages/shared/src/workspace/defaults.ts` | Default manifest: rail, sidebar, density, accent, sidebar tone |
| `apps/web/index.html` | Font loading (Google Fonts); the service-worker cleanup script for localhost |

## 3. Dark and light switching [V]

### Mechanism

1. `next-themes` adds or removes the `dark` class on `<html>`.
2. `index.css` `.dark { ... }` redefines every variable. Components use the variables through Tailwind colour utilities (for example `bg-card`), so they switch automatically.
3. `disableTransitionOnChange` stops colour transitions from running during the switch, so there is no flash.

### Default

`defaultTheme="dark"` in `__root.tsx`. The app starts dark, not "system". [V] That is a product choice.

### Persistence

- `next-themes` stores the choice in `localStorage` under the key `vite-ui-theme`. [V]
- UI density and accent are stored separately under `erp-ui-preferences`, keyed per organisation through `current_organization_id` in `localStorage`. [V] (`uiPreferences.ts:14-17`)

### Reading the mode

`readThemeMode()` in `tokenEngine.ts` checks for the `dark` class on `<html>`. It returns `"light"` if the document is missing. [V]

### Known gap: OS preference

`index.css` has `@media (prefers-color-scheme: dark) { color-scheme: dark; }` on `html, body`. This sets the native scrollbar and form controls to dark when the OS is dark, even if the app is set to light. [V] That is a mismatch to fix in Pulse: set `color-scheme` from the class, not from the media query.

## 4. The runtime token engine [V]

`tokenEngine.ts` computes a set of CSS variables and writes them inline on `<html>` through `applyTokens()`.

### What it writes

| Variable(s) | Source of value | Notes |
|---|---|---|
| `--ui-row-h`, `--ui-pad-y`, `--ui-pad-x`, `--ui-font-size` | Density: user override, then manifest, then user pref | Compact, comfortable, spacious |
| `--primary`, `--primary-foreground`, `--accent`, `--accent-foreground`, `--ring`, `--sidebar-primary`, `--sidebar-ring`, `--chart-1` | Workspace primary (`primaryLight`/`primaryDark`) if set, else the accent preset | Uses `derivePalette()` from `packages/shared` first |
| `--radius`, `--radius-sm`, `--radius-md`, `--radius-lg`, `--radius-xl` | Manifest `radius` in px ÷ 16 | Only when the manifest sets a radius |
| `font-size`, `font-family`, `--font-scale` | Manifest `fontScale`, `fontFamily` | `system`, `inter`, or `mono` |
| `--rail-w`, `--rail-w-collapsed`, `--sidebar-w` | Manifest shell dimensions | In px |
| `--sidebar-w-collapsed` | Fixed at `4.5rem` | [V] |

### Priority

For primary colour: manifest primary (dark or light) → accent preset chosen by the user (or the manifest's `accent`). [V] (`tokenEngine.ts:170-176`)

For density: `userDensityOverride` → manifest `density` → user preference. [V] (`tokenEngine.ts:157-158`)

### Re-applied when

`applyUiPreferences` runs on mount, on every preference change, and whenever `resolvedTheme` changes. [V] (`theme-provider.tsx:26-28`)

## 5. Where the runtime overrides the stylesheet [V source; B browser for comfortable and compact]

This is the most important finding for Pulse.

| Token | `index.css` value | Runtime value (applied inline) | Effect |
|---|---|---|---|
| `--ui-row-h` (comfortable) | `3.25rem` (52px) | `2.5rem` (40px) | Data-grid rows are 40px, not 52px |
| `--ui-pad-y` (comfortable) | `0.375rem` | `0.625rem` | Cell padding is taller |
| `--ui-pad-x` (comfortable) | `1rem` | `0.75rem` | Cell padding is narrower |
| `--ui-font-size` (comfortable) | `0.875rem` | `0.875rem` | Same |
| `--ui-row-h` (compact) | `2rem` | `2rem` | Same |
| `--ui-pad-x` (compact) | `0.5rem` | `0.5rem` | Same |
| `--ui-font-size` (compact) | `0.8125rem` | `0.8125rem` | Same |
| `--ui-row-h` (spacious) | not defined in CSS | `3rem` | Only in runtime |

Consequences:
- The `[data-density="compact"]` and `[data-density="comfortable"]` rules in `index.css` never win once the engine runs, because inline styles beat selectors. [V]
- The `spacious` density exists only in the engine, not the stylesheet. [V]
- The data grid's header cell is 40px tall per the comment at `index.css:266`. Not measured in the browser (the grid needs an authenticated page). [I]
- **Browser check (comfortable, default preferences):** `--ui-row-h` = `2.5rem`, `--ui-pad-x` = `0.75rem`, `--ui-font-size` = `0.875rem`, and the inline value on `<html>` matches. The stylesheet values (`3.25rem`, `1rem`) are not used. [B]
- **Browser check (compact):** `--ui-row-h` = `2rem`, `--ui-pad-x` = `0.5rem`, `--ui-font-size` = `0.8125rem`. [B]

**Recommendation [R]:** For Pulse, define density in one place. Either only in CSS (with `data-density` on `<html>`), or only in the engine. Do not write both.

## 6. Accent system [V]

- Five accents: blue (default), teal, violet, orange, green.
- Each has a light and dark primary, plus a foreground colour for each mode. (`tokenEngine.ts:12-41`)
- The accent is stored per organisation and changes `--primary`, `--ring`, `--sidebar-primary`, and `--chart-1`.
- **The accent also changes `--accent` and `--accent-foreground`**, via `derivePalette()` in `packages/shared/src/workspace/palette.ts`. The accent tint is the primary mixed toward white (light, 88%) or toward `#161616` (dark, 75%). [V source] Browser-confirmed: with teal selected, `--accent` reads `#e0efef` (light) and `#13403f` (dark), not the stylesheet's `#e8f0ff` / `#001d6c`. [B]
- `primary-foreground` is picked by contrast: white or `#161616`, whichever is higher. Blue, teal, violet, and green get white in light mode; orange gets `#161616`. In dark mode every accent gets `#161616`. [V source; B for blue, teal, orange]
- `getContrastWarning()` in the same file checks button text only (4.5:1). It does not check UI-component contrast. Orange in light mode (2.26:1 against the page) passes its check and still fails for controls. [V computed]
- The UI preference context exposes `setAccent` and `setDensity`. (`theme-provider.tsx`)

## 7. Status tone and shared components [V]

- Status colours are defined as `--status-*` tokens in both modes and mapped to Tailwind colours in `@theme inline` (`--color-status-*`). So `bg-status-new` works. [V] (`index.css:195-212`)
- `tones.ts` lists literal class names, because Tailwind only generates classes it can see in source. [V] (`tones.ts:1-9`) Keep that rule in Pulse.

## 8. Accessibility and contrast [V]

- Focus: every interactive primitive uses `focus-visible:ring-[3px] focus-visible:ring-ring/50`. [V]
- Invalid: `aria-invalid` sets destructive border and ring. [V]
- Disabled: `disabled:opacity-50` with `pointer-events-none`. [V]
- Icon-only buttons use `sr-only` labels (for example the dialog close button). [V]
- Decorative icons have `aria-hidden="true"`. [V]
- Status colour is never the only cue; each tone has a label. [V]
- Contrast of text and key controls is at or above 4.5:1 (see COLOR_TOKENS.md). The input border is 3.0–3.2:1, which meets the 3:1 for UI components.
- Reduced motion: a search of `apps/web/src` for `prefers-reduced-motion`, `motion-reduce` and `motion-safe` returned nothing. [V] Add it in Pulse.

## 9. Gaps and risks to resolve before copying [V]

1. **Runtime overrides stylesheet density** (section 5).
2. **Sidebar label sizes below the 12px scale floor.** `10px` and `11px` labels (see TYPOGRAPHY.md).
3. **Two sidebar section-label styles** with different tracking.
4. **Two skeleton styles** (`bg-accent` vs `bg-muted`).
5. **Two active-nav styles** used on the same screen (module sidebar `accent`, rail `primary`).
6. **`color-scheme` follows the OS**, not the app's theme (section 3).
7. **Accent tints are derived, not stored.** `derivePalette()` computes them (COLOR_TOKENS.md, "Derived palette"). Copy the formula or the computed table; do not copy the stylesheet `--accent`. [V source; B browser]
8. **Stray file** `apps/web/Untitled` (59 bytes), no role in the design system. Not touched.
9. **Font loading** from Google Fonts at runtime. Self-host in Pulse.
10. **The working tree does not build right now.** Several finance pages import `@/components/layout/PageHeader`, which does not exist. The real component is `@/components/shared/page/PageHeader`. Affected: `components/finance/*.tsx` (about 20 files) and `routes/finance/financial-reports.tsx`. The generated route tree includes that route, so the whole app fails to mount in the dev server. [V: Vite log, `apps/web/src`] Not fixed here, because the task was read-only. Fix it on the branch that owns the finance work.
11. **`derivePalette` allows low-contrast orange in light mode** (section 6).
12. **Browser verification needed a scratch copy.** The repo's `apps/web/node_modules` holds Tailwind 4 and zod 4, but the root `node_modules` holds Tailwind 3 and zod 3, which Vite resolves first from the scratch location. Any tool that renders the app must use the app-level packages. Nothing in the repo was changed for this.

## 10. What to copy into Pulse [R]

1. `theme-tokens.css` (this folder): tokens for both modes, accent presets, density presets.
2. The `@custom-variant dark` approach, so `.dark` controls everything.
3. The `next-themes` pattern with `attribute="class"` and a stored default.
4. The Tailwind `@theme inline` block, mapping variables to colour utilities, from `index.css:153-213`.
5. Button, input, card, dialog, and select recipes from COMPONENT_GUIDELINES.md.

Do not copy: the `uiPreferences` tenant scoping, the workspace manifest engine, or any business module.

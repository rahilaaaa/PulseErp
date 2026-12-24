# Pulse frontend guide

Use this guide for Pulse application code. The seven [reference documents](DESIGN_SYSTEM.md) describe the source design. See [implementation evidence](planning/IMPLEMENTATION_REPORT.md) for local checks and outstanding acceptance work. Future AGENTS.md and CLAUDE.md files can link here for frontend guidance.

## Appearance

- [theme.css](../../frontend/src/app/styles/theme.css) owns colors, spacing, radius, typography and row density. Add semantic roles in both modes. Use matching surface and foreground values, with a text or shape cue for status. Keep raw color values in the theme file.
- [index.html](../../frontend/index.html) applies the initial mode before React. [ThemeSwitch](../../frontend/src/app/ThemeSwitch.tsx) writes `pulse.ui.theme` to browser storage and listens for changes from other tabs. Dark is the fallback. Storage failure still allows an in-memory choice. The preference is shared across accounts on the same browser origin.
- [index.css](../../frontend/src/app/styles/index.css) loads Inter variable and IBM Plex Mono regular with system fallbacks. Bundled Latin WOFF2 assets and their license texts are in [public/fonts](../../frontend/public/fonts/). Sources are the Fontsource v5 packages `@fontsource-variable/inter` and `@fontsource/ibm-plex-mono`. Keep the license files with the assets. Use the mono stack for technical values and tabular numerals for metrics.
- CSS layer order is reset, features, controls, layout. Put local rules inside `@layer features`. Shared controls and page geometry belong in [controls.css](../../frontend/src/shared/components/controls.css) and [pages.css](../../frontend/src/app/styles/pages.css). Preserve the global focus, forced colors and reduced motion rules. Use native inputs and rem sizes. Multi-line data may increase row height. The optional root `data-density` attribute accepts compact or spacious with comfortable sizing by default.

## Layout and interaction

- [WorkspaceShell](../../frontend/src/app/layouts/WorkspaceShell.tsx) owns the sidebar, mobile drawer, main landmark, content padding, skip target and utilities. The tenant and platform layouts own their navigation, user identity and notification providers. Keep the tenant key and use the existing access descriptors. Layout state and theme changes must preserve feature state.
- Fill the available content width and use the workspace container for responsive columns. Use [PageHeader](../../frontend/src/shared/components/PageHeader.tsx) for new workspace headings. Keep one page title, optional breadcrumb, supporting text and wrapping actions. Embedded sections use lower heading levels.
- Use `erp-button` with `erp-primary` or `erp-danger` as needed. Keep native disabled and busy states. Label controls, associate field errors, give icon buttons accessible names, and keep command groups keyboard operable. Use pressed state for view toggles.
- Put wide tables and calendars inside named focusable scroll regions. Keep header semantics and provide text for badges. Check long names and localized values at narrow widths.
- Reuse [FormDialog](../../frontend/src/shared/components/FormDialog.tsx) or [ConfirmDialog](../../frontend/src/shared/components/ConfirmDialog.tsx) with [ModalFrame](../../frontend/src/shared/components/ModalFrame.tsx). Preserve focus return and pending locks. The module subscription portal keeps the checkout provider outside the inert application tree. Check that provider handoff in a test environment before release.

## Verification

From `frontend`, run `npm.cmd run build`, `npm.cmd run lint` and `node --test tests/*.test.cjs`. The [acceptance matrix](planning/TESTING_AND_ACCEPTANCE_PLAN.md) covers responsive layouts, roles, both schemes, interactions and provider workflows. Use synthetic data. Record observed evidence separately from open checks.

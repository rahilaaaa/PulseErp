# Colour Tokens

Written for: the Pulse team. Values are verified from `apps/web/src/index.css` unless marked otherwise. All colours are HEX, the form used in source.

## Core surfaces and text

| Token (CSS variable) | Light | Dark | Use |
|---|---|---|---|
| `--background` | `#f7f5f0` | `#161616` | Page background [V] |
| `--foreground` | `#161616` | `#f4f4f4` | Primary text [V] |
| `--card` | `#fcfbf8` | `#262626` | Cards, inputs (light), alerts [V] |
| `--card-foreground` | `#161616` | `#f4f4f4` | Text on card [V] |
| `--popover` | `#fcfbf8` | `#262626` | Dropdowns, select, popover, toast background [V] |
| `--popover-foreground` | `#161616` | `#f4f4f4` | [V] |
| `--muted` | `#efece5` | `#262626` | Tabs list, table row hover (at 50%), sidebar loading blocks, count chips [V] |
| `--muted-foreground` | `#525252` | `#c6c6c6` | Secondary text, placeholders, labels [V] |
| `--secondary` | `#e6e2d9` | `#393939` | Secondary button [V] |
| `--secondary-foreground` | `#161616` | `#f4f4f4` | [V] |

## Brand and interaction

| Token | Light | Dark | Use |
|---|---|---|---|
| `--primary` | `#0f62fe` | `#4589ff` | Primary button, active states, links [V] |
| `--primary-foreground` | `#ffffff` | `#161616` | Text on primary [V] |
| `--accent` | `#e8f0ff` | `#001d6c` | Stylesheet default, before the engine runs. **At runtime the blue preset replaces it** with `#e2ecff` (light) / `#223350` (dark). Hover and selected background, skeleton fill. [V source; B browser] |
| `--accent-foreground` | `#002d9c` | `#d0e2ff` | Stylesheet default. Runtime blue: `#052259` (light) / `#c7dcff` (dark). [V source; B browser] |
| `--ring` | `#0f62fe` | `#4589ff` | Focus ring [V] |
| `--border` | `#e3dfd6` | `#393939` | Borders and dividers [V] |
| `--input` | `#8d8d8d` | `#6f6f6f` | Input and checkbox border [V] |
| `--destructive` | `#da1e28` | `#ff8389` | Destructive button, error text [V] |

Note: the `ring-ring/50` focus ring is the ring colour at 50% opacity. [V] (`button.tsx`, `input.tsx`)

## Interaction states (as implemented)

These states are set by Tailwind classes in the primitives. They are not separate tokens. [V]

| State | Rule in code | Effective colour (light) |
|---|---|---|
| Primary hover | `hover:bg-primary/90` | `#0f62fe` at 90% |
| Secondary hover | `hover:bg-secondary/80` | `#e6e2d9` at 80% |
| Ghost / outline hover | `hover:bg-accent` | `#e2ecff` (runtime blue; `#e8f0ff` is the stylesheet default) |
| Menu item focus | `focus:bg-accent` | `#e2ecff` (runtime blue) |
| Select / dropdown open | `data-[state=open]:bg-accent` | `#e2ecff` (runtime blue) |
| Disabled | `disabled:opacity-50` | Any colour at 50% |
| Invalid | `aria-invalid:border-destructive` | `#da1e28` |
| Sidebar item hover | `hover:bg-sidebar-accent` | `#262626` (light sidebar is dark) |
| Sidebar item active | `bg-sidebar-primary` | `#0f62fe` |
| Tab active | `data-[state=active]:bg-card` | `#fcfbf8` |

## Sidebar and header

| Token | Light | Dark | Use |
|---|---|---|---|
| `--sidebar` | `#161616` | `#000000` | Sidebar and top nav background [V] |
| `--sidebar-foreground` | `#f4f4f4` | `#f4f4f4` | [V] |
| `--sidebar-primary` | `#0f62fe` | `#4589ff` | Active nav item, app tile [V] |
| `--sidebar-primary-foreground` | `#ffffff` | `#161616` | [V] |
| `--sidebar-accent` | `#262626` | `#262626` | Hover on nav items [V] |
| `--sidebar-accent-foreground` | `#f4f4f4` | `#f4f4f4` | [V] |
| `--sidebar-border` | `#393939` | `#393939` | Sidebar dividers [V] |
| `--sidebar-ring` | `#0f62fe` | `#4589ff` | Focus ring in sidebar [V] |

Sidebar group labels use `text-sidebar-foreground/55` in `GlobalRail.tsx`. [V] That is 55% opacity of `#f4f4f4` on `#161616`, which is inferred to be about 7:1. Not measured.

## Status tones (pills, dots, numbers)

Each tone has a pill (background and text) and a dot. [V] (`index.css:68-86`, `tones.ts`)

| Tone | Pill bg (light) | Pill text (light) | Dot (light) | Pill bg (dark) | Pill text (dark) | Dot (dark) |
|---|---|---|---|---|---|---|
| new | `#e5efff` | `#0043ce` | `#0f62fe` | `#001d6c` | `#a6c8ff` | `#4589ff` |
| progress | `#d9f5f3` | `#005d5d` | `#009d9a` | `#004144` | `#9ef0f0` | `#08bdba` |
| waiting | `#fcf1d6` | `#7a4f00` | `#b28600` | `#483700` | `#fddc69` | `#f1c21b` |
| overdue | `#fde8e9` | `#a2191f` | `#da1e28` | `#520408` | `#ffb3b8` | `#ff8389` |
| done | `#defbe6` | `#0e6027` | `#24a148` | `#044317` | `#a7f0ba` | `#42be65` |
| neutral | `#ebe7df` | `#525252` | `#8d8d8d` | `#393939` | `#c6c6c6` | `#8d8d8d` |

Rule [V]: a tone is always shown with a text label, never colour alone.

Browser check [B]: the six harness pills rendered with exactly these background and text values in both modes (for example light `new` = `rgb(229, 239, 255)` / `rgb(0, 67, 206)`; dark `overdue` = `rgb(82, 4, 8)` / `rgb(255, 179, 184)`).

## Notification urgency

| Token | Light | Dark |
|---|---|---|
| `--notif-urgent` | `#da1e28` | `#ff8389` |
| `--notif-urgent-foreground` | `#ffffff` | `#161616` |
| `--notif-urgent-muted` | `#fff1f1` | `#3a1214` |

Used for the P0 notification badge and urgent cards only. [V] (`index.css:48-50`)

## Charts

| Token | Light | Dark |
|---|---|---|
| `--chart-1` | `#0f62fe` | `#4589ff` |
| `--chart-2` | `#007d79` | `#08bdba` |
| `--chart-3` | `#8a3ffc` | `#a56eff` |
| `--chart-4` | `#ff832b` | `#ffb784` |
| `--chart-5` | `#198038` | `#42be65` |

[V] (`index.css:55-59`, `:120-124`)

## Accent presets (user-selectable)

The user picks one of five accents. The engine writes the chosen colour into `--primary`, `--ring`, `--sidebar-primary` and `--chart-1`. [V] (`tokenEngine.ts:12-41`, `:118-150`)

| Accent | Light primary | Dark primary | Light text on primary | Dark text on primary |
|---|---|---|---|---|
| blue (default) | `#0f62fe` | `#4589ff` | `#ffffff` | `#161616` |
| teal | `#007d79` | `#08bdba` | `#ffffff` | `#161616` |
| violet | `#8a3ffc` | `#a56eff` | `#ffffff` | `#161616` |
| orange | `#ff832b` | `#ffb784` | `#161616` | `#161616` |
| green | `#198038` | `#42be65` | `#ffffff` | `#161616` |

### Derived palette (what the page actually uses)

The engine calls `derivePalette()` in `packages/shared/src/workspace/palette.ts` for every preset. [V] It sets:

- `ring`, `sidebar-primary`, `sidebar-ring`, `chart-1` = the primary colour, unchanged.
- `primary-foreground` = whichever of white or `#161616` gives the higher contrast on the primary. [V]
- `accent` = the primary mixed with white at 88% (light) or with `#161616` at 75% (dark). [V]
- `accent-foreground` = the primary mixed with black at 65% (light) or with white at 70% (dark). [V]

The stylesheet values `#e8f0ff` and `#002d9c` are never seen once a preset is applied, except before the engine runs. [V]

**Browser-verified** (Chrome, computed style read from `<html>` after applying each preset; see "Verification status" in DESIGN_SYSTEM.md):

| Accent | Mode | primary | primary-fg | accent | accent-fg |
|---|---|---|---|---|---|
| blue | light | `#0f62fe` | `#ffffff` | `#e2ecff` | `#052259` |
| blue | dark | `#4589ff` | `#161616` | `#223350` | `#c7dcff` |
| teal | light | `#007d79` | `#ffffff` | `#e0efef` | `#002c2a` |
| teal | dark | `#08bdba` | `#161616` | `#13403f` | `#b5ebea` |
| orange | light | `#ff832b` | `#161616` | `#fff0e6` | `#592e0f` |
| orange | dark | `#ffb784` | `#161616` | `#503e32` | `#ffe9da` |

**Calculated from the same formula, not browser-checked** [I]:

| Accent | Mode | primary | primary-fg | accent | accent-fg |
|---|---|---|---|---|---|
| violet | light | `#8a3ffc` | `#ffffff` | `#f1e8ff` | `#301658` |
| violet | dark | `#a56eff` | `#161616` | `#3a2c50` | `#e4d4ff` |
| green | light | `#198038` | `#ffffff` | `#e3f0e7` | `#092d14` |
| green | dark | `#42be65` | `#161616` | `#21402a` | `#c6ecd1` |

**Contrast caveat** [V computed]: the orange light primary `#ff832b` on the light background `#f7f5f0` is **2.26:1**. That fails the 3:1 bar for UI controls and focus rings. `getContrastWarning()` in `palette.ts` checks only button text (4.5:1), so it does not catch this. Pulse should not offer orange as a light-mode accent without a check.

## Shadows and elevation

| Token | Light | Dark |
|---|---|---|
| `--shadow-card` | `0 1px 2px rgb(22 22 22 / 0.05), 0 0 0 1px rgb(22 22 22 / 0.02)` | `0 1px 2px rgb(0 0 0 / 0.4)` |
| `--shadow-raised` | `0 8px 24px rgb(22 22 22 / 0.1)` | `0 8px 24px rgb(0 0 0 / 0.5)` |

Cards use `shadow-none` and rely on the border. [V] (`card.tsx`) `shadow-card` is defined but not referenced by the card primitive. [I] It is for custom surfaces.

## Overlay

Dialogs and sheets use `bg-black/50` for the scrim. [V] (`dialog.tsx:39`, `sheet.tsx:39`)

## Contrast (computed from the hex values above, WCAG 2.x relative luminance)

| Pair | Ratio | WCAG AA (normal text, 4.5:1) |
|---|---|---|
| Light: `--foreground` on `--background` | 16.61:1 | Pass |
| Light: `--muted-foreground` on `--background` | 7.17:1 | Pass |
| Light: `--muted-foreground` on `--muted` | 6.62:1 | Pass |
| Light: `--primary-foreground` on `--primary` | 5.00:1 | Pass |
| Light: `--primary` on `--background` | 4.59:1 | Pass (link text) |
| Light: `--accent-foreground` on `--accent` (stylesheet default) | 9.88:1 | Pass |
| Light runtime blue: `#052259` on `#e2ecff` | 12.81:1 | Pass (computed) |
| Light runtime orange primary on background `#f7f5f0` | 2.26:1 | **Fails 3:1 for UI** |
| Light: `--destructive` on `--card` | 4.83:1 | Pass |
| Light: `--input` on `--card` (control border) | 3.21:1 | Pass (3:1 for UI components) |
| Light: `--border` on `--card` (decorative divider) | 1.29:1 | Not required; decorative only |
| Light: sidebar text on sidebar | 16.45:1 | Pass |
| Light status: each pill text on its pill | 6.34:1 to 7.00:1 | Pass |
| Dark: `--foreground` on `--background` | 16.45:1 | Pass |
| Dark: `--muted-foreground` on `--background` | 10.59:1 | Pass |
| Dark: `--primary` on `--background` | 5.41:1 | Pass |
| Dark: `--primary-foreground` on `--primary` | 5.41:1 | Pass |
| Dark: `--destructive` on `--background` | 7.63:1 | Pass |
| Dark: `--input` on `--card` (control border) | 3.01:1 | Pass, just |
| Dark: `--border` on `--card` (decorative divider) | 1.31:1 | Decorative only |
| Dark status: each pill text on its pill | 6.76:1 to 8.98:1 | Pass |

Contrast of white text on the blue primary is 5.00:1 in light mode. The primary button passes AA. [V computed]

## Portable tokens

All of these are in `theme-tokens.css`.

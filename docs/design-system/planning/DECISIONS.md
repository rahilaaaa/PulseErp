# Design decision log

[Plan](IMPLEMENTATION_PLAN.md) · [Architecture](PROPOSED_DESIGN_ARCHITECTURE.md) · [Gates](RISK_AND_APPROVAL_GATES.md)

Recorded 2026-12-22. The user approved the overall plan. [P] is Pulse source evidence, [V] is reference source as reported in the extraction, [B-ref] is its browser evidence, [I] is inferred and [R] is recommended here. See the [frontend guide](../FRONTEND_GUIDE.md) for the implementation and the [report](IMPLEMENTATION_REPORT.md) for deviations and verification.

| ID | Decision [R] | Basis and trade-off |
|---|---|---|
| D01 | Keep React, native HTML and plain CSS. Extend shared controls and keep feature behavior local | [P] Existing CSS variables, dialogs, router and SVG paths support the target. Tailwind, Radix, Lucide, Sonner and next-themes are reference implementation choices. Adding them would expand migration and runtime scope |
| D02 | Use one root mode attribute, dark default for unset preference, validated device-local light or dark override and synchronized color-scheme | [V] Dark reference default. [P] Pulse currently light only. A browser-local preference avoids tenant data and API changes. Different users of one browser share appearance. Delay broad activation until all pages are ready |
| D03 | Encode blue runtime accent pairs directly, keep orange out of interaction states and verify ring and border contrast separately | [B-ref] Runtime tints differ from base CSS. Light orange is 2.26∶1 on canvas. No variant engine or tenant customization needed |
| D04 | Use one CSS density table. Comfortable 40px, compact 32px, spacious 48px, growing for content | [V] Runtime beats extracted 52px CSS. [B-ref] Comfortable variable confirmed. Real table geometry remains unverified. Expose density as a design configuration without adding a preference screen |
| D05 | Use local licensed Inter, mono for technical strings and system fallbacks. Adopt 12px readable floor and 16px/600 page title | [V] Source has smaller labels and an 18px dialog exception. [I] Most line heights are inferred. Use a single scale for Pulse. Asset provenance remains to be checked |
| D06 | Use one collapsible dark sidebar with compact utility row and modal mobile navigation | [P] Pulse already separates personal entries, module groups and account links. The reference includes single-sidebar as a variant. A second rail would duplicate hierarchy. Maintain platform identity and separate providers |
| D07 | Standardize nav labels, hover and primary active state across both shells | [V] Reference rail and module active states differ. [R] Select stronger primary on the dark sidebar with current-page semantics and a shape cue. Use tinted selection in content |
| D08 | One gutter, one page title, optional breadcrumb above it, meaningful instructions remain visible | [P] PM and billing stack padding. [V] Header dimensions and action wrapping fit Pulse's shared component. Retain the approved embedded HRMS exception |
| D09 | One skeleton and shared status, empty and error patterns. Keep existing inline messages and notification channels | [V] Reference has differing loading fills. [P] Pulse has status text, real-time items and existing retry paths. Avoid a parallel toast stream. Include global reduced-motion support |
| D10 | Preserve all current routes, constrained actions, integration callbacks, policy decisions and private evidence flow | [P] Access depends on company, module, permission and record state. Presentation consumes existing decisions. Never port unrelated reference business features or an external finance import defect |
| D11 | Migrate shared contracts first, then complete routes in vertical slices. Final rollout includes removal of unused compatibility rules | [P] Global overrides and local styles coexist. Early mode exposure could mix palettes. Verification and rollback remain local until final activation |

## Assumptions and open evidence

- The requested redesign covers the React product and Pulse-owned surrounding UI for external services. Email templates, third-party checkout and Google widget internals remain under their existing owners.
- The user approved the plan including dark as the initial appearance. No backend or permission change is included.
- [Implemented] D04 and D05 use a CSS density attribute, Inter variable and IBM Plex Mono regular with local licenses. Browser measurements and provenance are linked in the report and guide.
- [Implemented] D08 and D09 use shared visual rules for existing page structures, native modal dialogs and pressed buttons for view toggles. The subscription overlay uses a portal for checkout handoff.
- [Open] The before and after authenticated captures used synthetic responses. Verify live test-service behavior with isolated accounts before sign-off. See [testing](TESTING_AND_ACCEPTANCE_PLAN.md).

For future changes append date, affected decision, evidence, alternative, impact and approval if required. Keep visual specifications in the architecture document to avoid competing values.

# ADR 0001: React and plain CSS frontend foundation

## Context

The user requested a copy-paste-friendly VS Code setup for ClinicalAPP using React and CSS, with the supplied healthcare screens and rules PDF as references. The frontend currently covers the design system and all 14 requested screens. Backend and AWS deployment work are explicitly deferred.

## Decision

Use React 19 with Vite 8 and plain CSS. Keep color, typography, radius, shadow, and layout tokens in one stylesheet. Build shared controls and a design-system reference view, then compose the role-specific screens from those controls. Use fictional mock data only and no backend calls until the user requests backend integration.

## Alternatives considered

- Tailwind CSS: the latest direct request specified CSS, and plain CSS avoids carrying forward the older Gemini conversation's Tailwind suggestion.
- A UI component library or icon package: not needed for the first screen and would add dependencies before the user approves them.
- Add a component framework, router, or icon dependency: unnecessary for this static frontend preview and would add dependencies before approval.

## Consequences

- Global design changes can be made through shared CSS tokens and common components.
- Screen navigation uses lightweight query routes so the user can preview each page directly.
- Form submissions, queue changes, and preferences are local UI previews and do not persist.
- AWS configuration, backend integration, and one-click deployment remain future work and must fit the user's existing services.

# ClinicalAPP frontend project memory

## Product

ClinicalAPP is a clinic appointment booking, queue management, and clinical note workflow interface for patients and clinic staff. Use fictional sample data in the frontend.

## Stack

- Frontend: React 19 + Vite 8 + plain CSS.
- Backend: existing AWS-hosted backend; do not implement or change it in this UI-only phase.
- Hosting: AWS, using the user's existing services once identified.
- Icons: local inline SVG components; do not add an icon dependency without asking.

## Rules

- Keep the visual design aligned with `src/styles/tokens.css` and the supplied ClinicalAPP screenshots.
- Build one screen increment at a time and reuse `src/components/ui/` and `src/components/layout/`.
- Do not add backend behavior or call APIs until requested. Use only clearly fictional mock data in UI previews.
- Never put credentials or private keys in browser code. Only `VITE_` public configuration belongs in frontend environment files.
- Ask before adding dependencies beyond the React/Vite app foundation.
- For each screen, include loading, empty, error, and success states when the screen becomes data-driven; keep forms labeled and keyboard accessible.
- Keep mobile layouts usable at 375px and verify production builds before delivery.
- Record significant architecture choices under `docs/decisions/`.

## Commands

- Install: `npm install`
- Development: `npm run dev`
- Production build: `npm run build`
- Tests: `npm test`

TypeScript is not used in this plain JavaScript increment, so a TypeScript check does not apply. Ask before adding a linter or type-checking dependency.

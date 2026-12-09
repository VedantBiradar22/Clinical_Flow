# ClinicalAPP frontend

React + plain CSS frontend for the ClinicalAPP screen set. It includes the shared design system and all 14 requested screens. It uses fictional sample data and does not call a backend.

## Requirements

- Node.js 20.19+ or 22.12+ (the current Vite release requires one of these versions).
- npm.

## Run in VS Code

1. Open this folder in VS Code.
2. Open Terminal → New Terminal.
3. Run `npm install` once.
4. Run `npm run dev` and open the local URL shown in the terminal.
5. Run `npm run build` before publishing.

To view the component catalog, open the local site with `?design-system` at the end of its URL, for example `http://localhost:5173/?design-system`.

## Folder guide

- `src/styles/tokens.css`: ClinicalAPP colors, radius, shadows, and shared sizing tokens.
- `src/components/ui/`: reusable buttons, fields, selects, cards, badges, tables, and modal.
- `src/components/layout/`: public header and footer.
- `src/features/`: landing, authentication, patient booking and dashboard, receptionist queue, doctor consultation, admin dashboard, and profile/settings screens.
- `src/features/design-system/`: reusable component and token reference page.
- `src/app/`: application entry and screen selection.

## Preview screens

Start the app with `npm run dev`. The query string selects a screen:

- `?screen=landing` — marketing landing page (default)
- `?screen=login` and `?screen=register` — authentication previews
- `?screen=patient-dashboard`, `?screen=booking`, and `?screen=confirmation` — patient flow
- `?screen=receptionist-dashboard` and `?screen=queue` — clinic operations and queue
- `?screen=doctor-dashboard`, `?screen=patient-record`, and `?screen=clinical-notes` — doctor workspace
- `?screen=admin-dashboard` — administrator dashboard
- `?screen=profile-settings` — profile and account settings
- `?design-system` — component and token catalog

Forms, filters, and status controls are frontend previews. They do not create users, appointments, clinical records, or backend data. Appointment booking advances through six local steps; clinical note content is fictional and AI summaries are not connected to an AI service.

## AWS and secrets

This project is not connected to AWS yet. Build output is written to `dist/`. When wiring it to the existing deployment, use the current AWS hosting setup and add only a public API base URL to `.env.local`. Never put AWS access keys, database credentials, or private secrets in browser environment variables. `.env.example` documents the only frontend variable reserved for the later API connection.

Backend integration, real authentication, and the AWS deployment pipeline remain separate work; they require the existing API and hosting details so future updates can deploy through the correct workflow.

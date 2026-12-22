# ClinicFlow

ClinicFlow manages clinic appointments, queues and clinician-reviewed notes for patients, doctors, receptionists, clinic administrators and platform administrators.

## Architecture

- React and Vite frontend in `frontend/src`, organized by feature.
- FastAPI backend in `backend/src/app`, with API routes, services, models and shared security in separate folders.
- SQLAlchemy and Alembic manage PostgreSQL on Neon. SQLite is for isolated local tests.
- Render hosts the API and Cloudflare Pages hosts the frontend.

## Changes

- Work on a separate branch and test with an isolated database before release.
- Keep authorization and clinic scope on the server. Never trust a clinic ID supplied by a browser.
- Keep secrets in environment variables and out of logs, commits and frontend bundles.
- Add tests for permission boundaries, validation and the main workflow when changing an endpoint.
- Use Alembic for schema changes. Check the upgrade and recovery plan before release.
- Keep UI components reusable and record significant decisions in `docs/decisions/`.
- Use fictional data for tests. Review data-sharing terms before enabling external AI with patient data.

## Verification

Run `python -m pytest -q` from `backend` with test environment variables and an isolated database. Run `npm test` and `npm run build` from `frontend`. See `docs/SECURITY_AND_RELEASE.md` for release checks.

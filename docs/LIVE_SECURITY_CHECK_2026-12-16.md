# Live security verification — 16 December 2026

## Scope

Read-only checks of the existing Render API, public frontend and Neon production metadata. No patient rows, secrets or clinical text were read. No production settings, database grants, schema or application deployments were changed. The security-hardening branch remains local.

## Results

| Check | Result |
| --- | --- |
| Neon role metadata | `clinicflow_app` has no superuser, bypass-RLS, create-role or create-database flags, no direct role memberships, no public schema CREATE privilege and no public table ownership. Render's actual connection identity was not independently established. |
| Tenant RLS | All eight listed tenant tables have RLS enabled and forced. Policy behavior with cross-clinic records was verified on disposable local PostgreSQL, not against production rows. |
| Audit privileges | **Needs correction.** The role has UPDATE and DELETE privileges on both `audit_events` and `platform_audit_events`. Review and apply the prepared grants during the controlled release. |
| Migration | Production reports `c31b70a44d61`. The new `request_limits` table and `users.token_version` are absent. The new API requires migration `e81d7b4c902a` before deployment. |
| Public API | Health returned 200. Selected protected endpoints returned 401 without a token. Documentation endpoints returned 404. |
| CORS | The configured frontend origin received an allowed preflight response. An unapproved origin received 400 without an allow-origin header. |
| HTTPS and headers | Public HTTPS responded. The sampled live API response lacked HSTS and nosniff, and the frontend response lacked CSP and HSTS. Verify the new headers after release. |
| Providers | Render lists Gemini and Brevo key variables. Their values and validity were not checked. No live AI request, email or SMS was sent. Turnstile variables were not present in the inspected environment list. |
| Independent review | Local code review and automated scanners were completed. An independent security assessment remains outstanding. |

## Local verification

Backend 68 tests passed. Frontend 4 tests passed and the production build passed. Python advisory check reported zero advisories across 31 packages. npm audit reported zero vulnerabilities. The disposable PostgreSQL security exercise previously passed on PostgreSQL 17. Bandit reported one low-severity finding for the intentionally public demo password.

## Release actions

1. Verify a separate Neon restore and test the exact release against an isolated database.
2. Use the migration role to apply Alembic migrations, then review and apply `backend/scripts/runtime_role_grants.sql` as the owner. Verify the actual runtime role using `backend/scripts/check_runtime_role.sql`. Confirm audit UPDATE and DELETE are denied.
3. Verify provider credentials in an isolated test environment using `scripts/verify_live_provider.py`. AI probes may incur a small charge. Use fictional notes. Test delivery only with authorized recipients.
4. Obtain an independent assessment and review the findings before release.
5. Deploy the reviewed commit, then verify headers, login, booking, clinical notes and rollback readiness.

Production remains unchanged by these checks.

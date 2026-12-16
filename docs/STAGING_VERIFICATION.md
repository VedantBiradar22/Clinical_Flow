# Staging verification

Use a separate Render service, an empty Neon project or a branch of a staging
project, and a separate Cloudflare Pages project. Keep production settings and
deployments unchanged. Do not clone production patient data. Use fictional
records and separate provider credentials.

## Prepare

1. Create staging origins with a `staging`, `stage`, `test` or `preview`
   hostname label. The verification tools reject the known production hosts.
2. Configure the staging API with its own PostgreSQL URL, secrets and exact
   frontend origin. Use `APP_ENV=production` for production security settings.
   Run migrations using the staging migration role, then review and apply
   `backend/scripts/runtime_role_grants.sql` as the staging owner. Verify the
   runtime role with `backend/scripts/check_runtime_role.sql`.
3. Set the staging frontend build environment to
   `VITE_API_BASE_URL=https://clinicflow-api-staging.onrender.com/api/v1`.
   Run `npm run build:staging` from `frontend` and publish only
   `dist-staging` to the staging Pages project. The generated security
   policy permits the staging API. The normal production build is unchanged.
4. Use the isolated demo data workflow only after confirming the database
   target. Verify provider keys with `verify_live_provider.py` in a separate
   test configuration. AI probes may incur charges. Test delivery only to
   authorized test recipients.

## Read-only checks

From `backend`, run the following with the actual staging origins.

```powershell
python scripts/verify_staging.py --api-origin https://clinicflow-api-staging.onrender.com --frontend-origin https://clinicflow-staging.pages.dev --confirm-staging
```

This checks health, unauthenticated access, CORS and security headers. It makes
no login, booking, email or AI requests. A nonzero exit indicates a failed
check. It does not establish database isolation or authenticated workflow
correctness. Run the PostgreSQL security exercise and the browser workflow
tests separately, then verify role workflows on staging with fictional users.

Record the commit, migration revision, role checks and results before release.
Keep the production deployment unchanged until the release review is complete.

## Render staging blueprint

The separate `render-staging.yaml` defines only `clinicflow-api-staging`.
In Render create a **new** Blueprint from the development branch
`codex/security-hardening` and select `render-staging.yaml` as its file path.
Do not sync the existing production Blueprint with this file. Render generates
new JWT and OTP secrets. Supply the restricted staging Neon role URL and
no Brevo credentials while EMAIL_DELIVERY_ENABLED is false. Keep the migration owner URL
out of the running service. The blueprint disables clinical AI and SMS until
separate provider credentials are configured.

Before starting the API, run Alembic against the staging database using
`MIGRATION_DATABASE_URL` in a trusted local process, then apply
`scripts/runtime_role_grants.sql` as the staging owner. Create the restricted
`clinicflow_app` login separately and check its memberships and privileges
with `scripts/check_runtime_role.sql`. Never use the production database URL.
The running API must use the restricted login and TLS. Do not commit URLs or
passwords.

## Cloudflare staging Pages

Create a separate Pages project named `clinicflow-staging` connected to the
same repository. Set its production branch to `codex/security-hardening`, root
directory to `frontend`, build command to `npm run build:staging`, and output
directory to `dist-staging`. Set `VITE_API_BASE_URL` to the actual staging
Render origin followed by `/api/v1`. Match the exact resulting Pages origin
in the staging Render CORS and frontend URL settings before testing. Leave the
existing production Pages project unchanged.

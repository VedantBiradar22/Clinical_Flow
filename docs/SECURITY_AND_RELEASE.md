# Security and release

## Environments

Work on a feature branch with a separate database and test credentials. Production is the Render API, Neon database and Cloudflare Pages site. Do not point local seeds or tests at production. Use fictional patient records in tests.

See [Staging verification](STAGING_VERIFICATION.md) for the isolated frontend
build and read-only staging checks.

## Configuration

- Set `APP_ENV=production`, an explicit comma-separated `CORS_ORIGINS` list and an HTTPS `FRONTEND_BASE_URL` included in that list. Remove `CORS_ORIGIN_REGEX` from Render production settings. Preview sites need a separate API and database.
- Use PostgreSQL with an explicit `sslmode=require`, `verify-ca` or `verify-full` in the production database URL. Grant the runtime role SELECT, INSERT, UPDATE and DELETE on `request_limits`.
- Keep JWT, OTP, database, email and AI keys in server environment secrets. Rotate any exposed keys. Use a dedicated runtime database role without superuser or BYPASSRLS privileges and a separate migration role.
- The API limits request bodies and rate-limits authentication and AI requests using PostgreSQL or SQLite counters. Counters use HMAC identifiers. Daily AI request caps default to 500 per clinic and 2,000 globally, configurable with `CLINICAL_AI_DAILY_CLINIC_LIMIT` and `CLINICAL_AI_DAILY_GLOBAL_LIMIT`. These are request caps, not monetary spending limits. Check the client IP and trusted proxy configuration in the hosting environment. An untrusted proxy can cause shared limits, and blindly trusting forwarded headers permits spoofing.
- To enable Cloudflare Turnstile for registration, resend, sign-in codes and password reset requests, configure `TURNSTILE_ENABLED=true`, `TURNSTILE_SITE_KEY` and `TURNSTILE_SECRET_KEY` on the API. Register the frontend hostname with Turnstile. The secret stays on the API. Verify the challenge in staging with real keys before enabling it for users. The default is disabled.
- Frontend security headers are in `frontend/public/_headers`. Update its `connect-src` if the API hostname changes. Cloudflare Pages applies these headers to static responses.
- Review provider agreements, retention and consent before sending clinical notes to Gemini or Groq. Clinical AI is opt-in and outputs require clinician review. Do not use real patient data in test prompts.

## Release order

1. Test the exact release branch against a separate PostgreSQL database with the intended runtime role. Check cross-clinic access, role permissions and login, booking, clinical notes and staff invitations.
2. Verify database backup and restore to a separate branch, record rollback steps and confirm secrets and provider access. Record the current deployed commit.
3. Run Alembic upgrade to head with the migration role on the intended database under a controlled release. The new API needs revision `e81d7b4c902a` before serving requests.
4. Deploy the API and frontend from the reviewed commit. Verify health, CORS, login, booking, note approval, Turnstile if enabled, and that logs contain no clinical text or secrets.
5. Monitor error rates and rate-limit responses. Roll back application code if needed. Review migration compatibility before any database downgrade.

## Operations still requiring verification

- Verify Neon restore and PostgreSQL row-level policies using the actual runtime role. SQLite tests cannot prove PostgreSQL policy enforcement.
- Configure uptime/error alerts, email DNS authentication and provider spending controls. Verify Render proxy trust and production headers.
- Review privacy notice, retention, patient export/deletion, access recovery and privileged-account MFA with the clinic owner. These require product and operational decisions.
- No file uploads, object storage or incoming webhooks are currently integrated. Apply type/size validation, private storage and signature verification before introducing them.
- An independent security assessment and production-like load testing remain outstanding. A passing local test suite is not a security certification.

## Database role verification

The CI job `postgres-security` provisions a disposable PostgreSQL server and tests the grants in `backend/scripts/runtime_role_grants.sql`. It checks forced row isolation, restricted schema and audit access, login and cross-clinic API denial. The test script refuses non-local targets and nonempty databases.

For staging, create `clinicflow_app` as a separate login with no privileged memberships or ownership. Keep its password in the secret manager. After migrations, review and run `runtime_role_grants.sql` as the owner. Existing grants and inherited permissions require separate inspection. Connect as the runtime role and run the read-only `check_runtime_role.sql`. Expect all role flags false, no privileged memberships, `can_create_in_public` false, all eight listed tables present with both RLS flags true, and audit update/delete false on both audit tables. Verify platform administrator mutation privileges are also false. Provision platform administrators through a separately authorized owner connection using create_platform_admin.py. Check table owners and inherited permissions before release. Read-only Neon metadata was inspected on 16 December 2026. The production role has audit UPDATE and DELETE grants. The grant remediation and new migration have not been applied. See LIVE_SECURITY_CHECK_2026-12-16.md.

## Provider verification

With separate staging credentials in a development or test configuration, run `python scripts/verify_live_provider.py --provider gemini --live` from `backend`. Select `groq`, `brevo` or `twilio` as appropriate. AI probes generate a fictional draft and may incur a small provider charge. Brevo and Twilio probes read account or service metadata without sending messages. Test actual email/SMS delivery with an authorized test recipient and Turnstile with a staging browser challenge separately. Never paste keys into chat or commit them.

## Demo data safety

The Neon demo seeder now requires `APP_ENV=test` and `DEMO_SEED_TARGET_SHA256` matching the SHA-256 of `direct-hostname/database`. Use it only on a disposable, independently verified Neon branch. The shared demo password is intentionally public and must never be used for production accounts.

## Adding a feature

1. Put UI screens in the matching `frontend/src/features` folder and reuse shared components and design tokens.
2. Add API calls in `frontend/src/lib/apiClient.js` and routes under `backend/src/app/api/v1/endpoints`.
3. Put reusable business logic in `backend/src/app/services` and schema changes in an Alembic migration.
4. Enforce authentication, role and clinic ownership on the server. Test allowed and denied cases, then run the backend and frontend checks.
5. Record significant decisions in `docs/decisions` and update the readiness checklist.

## Performance verification

See PERFORMANCE_3G.md for the Fast 3G CI check, simulated API scope and the remaining Slow 3G limitation. Verify real staging response times before release.

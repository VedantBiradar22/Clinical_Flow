# Security and release

## Environments

Work on a feature branch with a separate database and test credentials. Production is the Render API, Neon database and Cloudflare Pages site. Do not point local seeds or tests at production. Use fictional patient records in tests.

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
3. Run Alembic upgrade to head with the migration role on the intended database under a controlled release. The new API needs revision `d47c81e29a10` before it serves authentication or AI requests.
4. Deploy the API and frontend from the reviewed commit. Verify health, CORS, login, booking, note approval, Turnstile if enabled, and that logs contain no clinical text or secrets.
5. Monitor error rates and rate-limit responses. Roll back application code if needed. Review migration compatibility before any database downgrade.

## Operations still requiring verification

- Verify Neon restore and PostgreSQL row-level policies using the actual runtime role. SQLite tests cannot prove PostgreSQL policy enforcement.
- Configure uptime/error alerts, email DNS authentication and provider spending controls. Verify Render proxy trust and production headers.
- Review privacy notice, retention, patient export/deletion, access recovery and privileged-account MFA with the clinic owner. These require product and operational decisions.
- No file uploads, object storage or incoming webhooks are currently integrated. Apply type/size validation, private storage and signature verification before introducing them.
- An independent security assessment and production-like load testing remain outstanding. A passing local test suite is not a security certification.

## Adding a feature

1. Put UI screens in the matching `frontend/src/features` folder and reuse shared components and design tokens.
2. Add API calls in `frontend/src/lib/apiClient.js` and routes under `backend/src/app/api/v1/endpoints`.
3. Put reusable business logic in `backend/src/app/services` and schema changes in an Alembic migration.
4. Enforce authentication, role and clinic ownership on the server. Test allowed and denied cases, then run the backend and frontend checks.
5. Record significant decisions in `docs/decisions` and update the readiness checklist.

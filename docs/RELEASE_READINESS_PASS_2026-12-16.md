# Release readiness pass — 16 December 2026

## Local evidence

- Reviewed the three supplied guides against the existing readiness tracker. The tracker records the 19 security items, 103 production checks, launch guide and SaaS layers.
- PostgreSQL 17.12 tests exercised the restricted runtime role, tenant isolation, audit permissions and HTTP authorization. Six simultaneous requests for one appointment produced one booking and five conflicts.
- Email login, password reset and registration codes now lock their challenge during verification. Concurrent tests confirmed one successful redemption and that invalid attempts exhaust the code.
- PostgreSQL tests also confirmed that six simultaneous code requests trigger one mocked delivery per purpose. SMS password reset requests now share the resend cooldown.
- A local pg_dump/pg_restore drill restored 14 tables with matching contents and row-security flags. Ownership and grants were excluded and require separate verification.
- Backend regression tests passed. Python and npm dependency advisory checks reported no findings at the time of the check.
- The browser smoke test uses a fictional local database and a stubbed AI provider. Fast 3G passes locally with simulated API responses. Slow 3G remains above two seconds.
- A fresh Slow 3G trace measured 3.16–4.39 seconds across 11 key screens at 400 kbps and 400 ms latency. The compressed startup JavaScript was about 72 KB. The two-second target remains open for this profile.

## Before release

1. Verify a Neon restore on a separate branch and exercise the exact release with the intended runtime role. Review and apply migrations and restricted grants in the controlled release process.
2. Verify Gemini, Brevo and any enabled SMS or CAPTCHA provider using separate staging credentials and fictional data. Configure spending limits, monitoring and alert delivery.
3. Arrange an independent security assessment. Review clinic privacy, retention and privileged account recovery with the clinic owner.
4. Verify real staging latency, headers, mobile workflows and recovery. The local performance measurements exclude hosting and live API latency.
5. Deploy the reviewed commit only after the release checks. Verify health and critical workflows, and retain the rollback reference.

## After release

Verify the public sitemap and search visibility in Search Console, review mobile usability and monitor errors. Add analytics only after reviewing privacy and consent. Keep private application routes out of the sitemap.

No production configuration, data or deployments were changed in this pass.

## Repeat the local recovery drill

On a fresh disposable PostgreSQL server, run `backend/scripts/verify_postgres_security.py` with `CLINICFLOW_PG_TEST_ADMIN_URL` pointing to the local `clinicflow_security_test` database. Then run `backend/scripts/verify_local_restore.py` with the same variable and matching PostgreSQL client tools on PATH or in `PG_BIN_DIR`. The drill creates `clinicflow_restore_test` and refuses an existing target. It uses fictional test data and leaves the restored database for inspection. Do not use production credentials.

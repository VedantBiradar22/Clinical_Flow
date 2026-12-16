# Security verification — 16 December 2026

## Prepared changes

- The runtime grant script now applies changes in a transaction and rejects inherited or ownership privileges that permit audit mutation or platform administrator writes.
- Runtime access to platform administrator identities is read-only. Provisioning requires a separately authorized owner connection.
- The read-only role check covers both audit tables and platform administrator mutation privileges.
- API production headers are tested on successful and rejected requests. Frontend security headers remain in the Pages configuration. Live headers require verification after release.

## Verification

- 69 backend tests and 4 frontend tests passed. The frontend production build passed.
- Disposable PostgreSQL 17 verified forced tenant isolation, cross-clinic API denial, audit UPDATE/DELETE denial and platform administrator INSERT/UPDATE/DELETE denial.
- Bandit 1.9.4 reported one low-severity B105 finding for the intentionally public demo password and no medium or high findings.
- The Fast 3G browser benchmark passed all 33 samples across 11 key screens. Slow 3G missed two seconds on the nine sampled screens. See PERFORMANCE_3G.md for scope and timings.

## Remaining before release

- Production Neon audit grants still need correction. Apply the migration and reviewed grants during the controlled release, then verify with the actual runtime connection. The runtime connection identity has not been independently established.
- Gemini and Brevo probes stopped before making requests because no staging keys are configured locally. Configure separate staging secrets securely and run the documented probes. No provider credentials or patient data were transmitted.
- Independent security assessment remains outstanding. Local source review, automated scanning and test results provide evidence but cannot replace an independent review.
- Verify headers and real API response times on staging and after deployment. No production settings or deployments were changed.

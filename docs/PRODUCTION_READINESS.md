# Production readiness tracker

This tracker adapts the supplied guides to ClinicFlow. Status describes repository evidence and remaining work, not a production certification.

## Security review

1. **Row-level security** · Partial. Disposable PostgreSQL tests verify forced policies and a restricted role. Neon metadata confirms forced RLS on all eight tables. Verify runtime identity and policy behavior in staging.
2. **Authentication on API routes** · Partial. Protected routes use server dependencies. Public health, clinic directory and onboarding are intentional exceptions. Continue route review.
3. **Never trust the frontend** · Implemented. The signed token and server role determine clinic scope.
4. **Rate limiting** · Implemented. Shared counters limit auth and AI requests. Verify proxy identity in staging.
5. **Input validation** · Partial. Pydantic field constraints and request size limits are present. Review new inputs and output encoding.
6. **Parameterized queries** · Implemented. Application SQL uses SQLAlchemy expressions and bound values.
7. **CORS** · Implemented. Production requires exact HTTPS origins and rejects regex configuration.
8. **HTTPS** · External. Verify Render, Pages and Neon TLS in the deployed environment.
9. **IDOR protection** · Partial. Tenant and role tests exist. Verify PostgreSQL policies and all object access paths in staging.
10. **Production debug mode** · Implemented. Production disables API documentation and debug is not enabled.
11. **CAPTCHA** · Partial. Optional Turnstile integration verifies tokens server-side. Configure and test real keys before enabling.
12. **Admin action logging** · Partial. Audit events exist. Live role metadata shows UPDATE and DELETE grants on audit tables. Apply the prepared restricted grants during release and verify retention.
13. **Private storage** · Not applicable. No object storage integration is present. Keep any future buckets private.
14. **Hide admin pages** · Partial. API authorization protects admin data. Browser routes are public code and must never be the security boundary.
15. **Vulnerable packages** · Implemented. npm audit and installed Python dependency advisory checks passed locally. Repeat in CI.
16. **File upload types** · Not applicable. No upload endpoint exists. Validate types, size and content if added.
17. **Independent security review** · Review. Local code review fixed missing token revocation on password changes and resets, and removed exception traces from OTP logging. Bandit reported one low-severity finding for the intentionally public demo password. An independent assessment remains outstanding.
18. **Security headers** · Partial. API middleware and Cloudflare Pages headers are tested locally. Verify deployed headers after release.
19. **Webhook signatures** · Not applicable. No incoming webhooks exist. Verify signatures and replays before adding one.

## 103 production checks

| Check | Status | Evidence or next action |
| --- | --- | --- |
| 1. Indexes | Partial | Tenant and foreign-key indexes exist. Review plans against realistic PostgreSQL data. |
| 2. N+1 Queries | Partial | Some endpoints use joins. Profile dashboard queries under load. |
| 3. Connection Pooling | Partial | SQLAlchemy pools connections. Tune against the Neon connection limit. |
| 4. Migrations | Implemented | Alembic revisions track schema changes. |
| 5. Migration Rollbacks | Partial | New counter revision has a downgrade tested on SQLite. Rehearse PostgreSQL recovery. |
| 6. Backups | External | Configure and verify Neon backup retention and separate copies. |
| 7. Testing a Restore | External | Restore to a separate Neon branch and verify records. |
| 8. Transactions | Implemented | SQLAlchemy transactions wrap multi-step writes. Test critical failure paths. |
| 9. Race Conditions | Partial | PostgreSQL tests verify concurrent booking, email-code redemption and simultaneous code delivery. Review other concurrent mutations as features change. |
| 10. Row Locking | Partial | Email-code verification and queue transitions use row locks. OTP delivery uses transaction-level advisory locks. |
| 11. Unique Constraints | Implemented | Model and migration constraints exist. Review booking uniqueness under concurrency. |
| 12. Foreign Keys | Implemented | Foreign keys link clinic-owned records. |
| 13. Soft Deletes | Review | Define retention and deletion policy before adding soft deletes. |
| 14. Pagination | Partial | Several directories paginate. Review all list endpoints. |
| 15. Timezones | Implemented | Appointment instants use UTC and clinics have named time zones. |
| 16. Caching | Review | Measure before adding caching. Avoid shared caches for patient data. |
| 17. Cache Invalidation | Review | Define invalidation if caching is introduced. |
| 18. Load Testing | Partial | Fast 3G key-screen checks pass locally with simulated APIs. Slow 3G misses the target. Run realistic staging load tests. |
| 19. Cold Starts | External | Measure Render cold starts and user-facing timeout behavior. |
| 20. Timeouts | Partial | External AI and Turnstile requests have timeouts. Review email and SMS calls. |
| 21. Retries with Backoff | Review | Add bounded retries only for safe, idempotent operations. |
| 22. Idempotency | Partial | Duplicate booking checks exist. Test simultaneous requests. |
| 23. Queues | Review | Introduce a queue if asynchronous workloads require it. |
| 24. Background Jobs | Review | Evaluate background email delivery and durable processing. |
| 25. Dead Letter Queues | Review | Needed if durable background jobs are added. |
| 26. Cron Jobs | Review | Define retention and maintenance scheduling. |
| 27. Webhooks | Not applicable | No inbound webhook endpoint is integrated. |
| 28. Webhook Retries | Not applicable | Add replay protection and idempotency before receiving webhooks. |
| 29. Debouncing | Review | Check search requests and add debounce where useful. |
| 30. Autoscaling | External | Choose capacity and scaling based on measured demand. |
| 31. CDN | External | Cloudflare Pages serves frontend assets. Verify deployed caching. |
| 32. Image Optimization | Review | Measure asset sizes and optimize larger images. |
| 33. Bundle Size | Partial | Screens use lazy imports and the build reports chunk sizes. |
| 34. Error Tracking | External | Select privacy-safe error tracking and configure alerts. |
| 35. Structured Logs | Implemented | HTTP logs record route templates, status and request IDs. |
| 36. Uptime Monitoring | External | Configure uptime monitoring against the health endpoint. |
| 37. Alerts | External | Configure and test alert delivery. |
| 38. Health Checks | Implemented | The API exposes a health endpoint. |
| 39. Error Boundaries | Implemented | The frontend now has a top-level error boundary. |
| 40. Friendly Error Pages | Partial | The frontend and API return generic errors. Verify hosting error pages. |
| 41. Status Page | Review | Decide whether a public status page is needed. |
| 42. Rollbacks | External | Record a deployed commit and rehearse rollback. |
| 43. Feature Flags | Implemented | Clinical AI and Turnstile have configuration switches. |
| 44. Kill Switches | Implemented | Clinical AI can be disabled via environment configuration. |
| 45. Circuit Breakers | Review | Provider failures are bounded by timeouts. Evaluate circuit breaking. |
| 46. Fallbacks | Partial | Provider failure is surfaced to the user. No automatic clinical model fallback. |
| 47. Postmortems | Review | Record incidents and corrective actions after outages. |
| 48. Input Validation | Implemented | Pydantic schemas validate request fields and reject extra fields on many routes. |
| 49. SQL Injection | Implemented | SQLAlchemy expressions and bound parameters are used for application queries. |
| 50. XSS | Partial | React escaping and a Pages content security policy reduce exposure. Review unsafe links. |
| 51. CSRF | Partial | Bearer tokens are sent in authorization headers. Reassess CSRF if cookies are introduced. |
| 52. CORS | Implemented | Production allows explicit HTTPS origins and rejects regex configuration. |
| 53. SSRF | Partial | External endpoints are fixed provider URLs. Review new URL inputs. |
| 54. Password Hashing | Implemented | Password hashing uses pwdlib with its recommended configuration. |
| 55. Session Expiry | Implemented | Access tokens expire and password changes or resets invalidate older user tokens. |
| 56. Token Rotation | Review | Document key rotation and session invalidation. |
| 57. OAuth Scopes | Not applicable | No OAuth integration is present. |
| 58. 2FA | Partial | Email code login is available. Enforce privileged MFA if required. |
| 59. Webhook Signatures | Not applicable | No inbound webhooks are integrated. Verify signatures before adding them. |
| 60. Upload Limits | Partial | API limits body size. No file uploads are integrated. |
| 61. Dependency Updates | Implemented | CI can check npm and installed Python dependencies for advisories. |
| 62. Least Privilege | External | Verify database roles, provider keys and hosting access. |
| 63. Git Branches | Implemented | Separate feature branch and GitHub checks are in use. |
| 64. Code Review | Partial | Pull requests and checks exist. Independent review is still needed. |
| 65. Tests | Implemented | Backend and frontend automated tests run in CI. |
| 66. CI/CD | Partial | CI checks exist. Production deployment remains a controlled step. |
| 67. Staging | External | Set up a separate staging API and database. |
| 68. Dev vs Prod | Implemented | Production configuration validates database, secrets and origins. |
| 69. Preview Deploys | Partial | Frontend previews exist. Do not connect previews to production data. |
| 70. Seed Data | Implemented | The seed script restricts fictional data to a local SQLite file. |
| 71. Versioning | Implemented | API routes use a v1 prefix and project versions are declared. |
| 72. Changelogs | Review | Record release notes for each deployment. |
| 73. Infrastructure as Code | Partial | Render has a blueprint. Review Neon and Pages configuration separately. |
| 74. DNS | External | Verify DNS ownership and records for any custom domain. |
| 75. SSL Renewal | External | Verify HTTPS and certificate renewal with the hosting providers. |
| 76. Email SPF + DKIM | External | Configure and verify Brevo SPF, DKIM and DMARC. |
| 77. Stripe Webhooks | Not applicable | No billing integration is present. |
| 78. Failed Payments | Not applicable | No billing integration is present. |
| 79. Refunds | Not applicable | No billing integration is present. |
| 80. Proration | Not applicable | No billing integration is present. |
| 81. Sales Tax and VAT | Not applicable | No billing integration is present. |
| 82. Invoices | Not applicable | No billing integration is present. |
| 83. Usage Limits | Partial | Authentication and AI request limits exist. Subscription quotas are not implemented. |
| 84. Account Deletion | Review | Define lawful retention and implement patient deletion workflows. |
| 85. Data Export | Review | Define and implement an authorized patient data export. |
| 86. Privacy Policy | Partial | Review the published privacy and terms text with the clinic owner. |
| 87. Cookie Consent | External | Assess consent requirements before adding analytics or nonessential cookies. |
| 88. Analytics | External | Avoid patient data in analytics. Decide whether analytics are needed. |
| 89. Accessibility | Partial | Forms include labels. Test keyboard, contrast and screen readers. |
| 90. SEO Basics | Partial | Public metadata, sitemap and robots rules are present. Verify indexing after launch. |
| 91. Prompt Injection | Partial | Clinical prompts treat note text as untrusted. Review adversarial test cases. |
| 92. Token Costs | Review | Add provider usage reporting without clinical text. |
| 93. Spend Caps | External | Configure provider spending controls and verify enforcement. |
| 94. Context Limits | Partial | Clinical note fields have length limits. Review total provider context limits. |
| 95. Model Fallbacks | Review | Provider selection is explicit. Any fallback needs a privacy review. |
| 96. Streaming | Not applicable | Clinical summaries currently return complete drafts. |
| 97. Provider Rate Limits | Partial | Provider errors and local request limits are handled. Test provider throttling. |
| 98. Evals | Partial | Clinical AI unit tests exist. Maintain fictional evaluation examples. |
| 99. Hallucination Checks | Partial | Structured heading checks and clinician approval exist. Validate factual fidelity. |
| 100. Embeddings | Not applicable | No embedding workflow is integrated. |
| 101. Vector Search | Not applicable | No vector search is integrated. |
| 102. Caching AI Answers | Review | Avoid caching clinical notes across users. Assess privacy before any cache. |
| 103. Disaster Recovery Drills | External | Practice restoring the database, application and configuration separately. |

## Launch guide

1. Search Console · External. Verify the public domain after release.
2. Sitemap · Prepared at `/sitemap.xml`. Submit after deployment.
3. Indexing · External. Inspect the public homepage after release.
4. Analytics · Decision needed. Review privacy and consent before adding tracking.
5. Search terms · Review public landing copy with clinic owners.
6. Titles and descriptions · Homepage metadata prepared. Review public content.
7. Mobile · Run real-device booking and accessibility checks in staging.
8. Speed · Measure mobile and desktop after deployment.
9. Links · Share the public homepage and maintain accurate business listings.
10. Maintenance · Run CI, review reports and verify booking and email delivery after releases.

## SaaS playbook layers

1. System design · Existing roles and workflows. Record new requirements before implementation.
2. System architecture · Feature folders, API routes, services and models. See the feature guide in SECURITY_AND_RELEASE.md.
3. Databases and storage · Alembic and tenant policies exist. Verify PostgreSQL recovery.
4. Authentication and permissions · Server checks and audit trails exist. Review privileged MFA.
5. APIs and backend logic · Typed requests, shared safeguards and versioned routes.
6. Frontend · Reusable components, lazy screens and design tokens. Verify mobile usability.
7. CI/CD and version control · GitHub checks and Render blueprint. Keep release approval manual.
8. Testing · Run unit, workflow and isolation checks. Add PostgreSQL and browser staging tests.
9. Hosting and cloud · Render, Neon and Pages. Verify configuration and billing.
10. Security · See the 19 checks above.
11. Rate limiting · Shared counters and optional Turnstile. Verify trusted ingress.
12. Caching and CDN · Pages serves static assets. Avoid caching clinical responses.
13. Error tracking and logs · Redacted HTTP logs and error boundary. Configure privacy-safe tracking.
14. Monitoring and alerts · Health endpoint exists. Configure and test external alerts.
15. Scaling · Measure database and provider load before changing capacity.

## Status key

Implemented means repository changes or existing code cover the stated scope. Partial means more verification or implementation is needed. External requires hosting or account configuration. Review requires a decision or additional work. Not applicable means the integration is absent.

See RELEASE_READINESS_PASS_2026-12-16.md for the latest verification and release blockers.
